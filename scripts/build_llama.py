"""Build the desktop Python binding and llama.cpp from pinned sources using the LunarG Vulkan SDK."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

CACHE = Path(".cache")
SOURCE = "https://files.pythonhosted.org/packages/6c/50/e3eba8a25c3927659da15d80bdc3f5ce8692f4f7cda16eeabde5185e1164/llama_cpp_python-0.3.38.tar.gz"
SOURCE_SHA = "0570c9736b5e2a239b651da18687238eeba7fc2369dcdfd8cbb009dc1321e23f"
BINDING = "12b4de4141a7419080b451b8254a21abc99fb97f"
LLAMA = "f5e6915c28f10330885fcb9243a93ae98d3115ab"
SDK_VERSION = "1.4.370.0"
SDK_SHA = "05b984f7279c82b5e4cee9db326ade1f759230fa07a37f5f1f486f158f3a4102"
TREE_SHA = "ccc57bddc2273ab6616e78d45dfddcb2a9e7ea1da88cf1ee9446f5dec7268d8a"
SDK_FILES = {
    "Bin/glslc.exe": "5ba65ff8a910da968464e4f74c67915f026a6fe0762a3ae830cead010404e48f",
    "Lib/vulkan-1.lib": "f2900d111fa33504321426298c445d20aa2661ec61190789cc4d0913b3d1ba12",
    "Include/spirv/unified1/spirv.hpp": "14bfa316cf8f66c860dd63bbd3b373121e50c24caab6e6769e43a65fbdb2a961",
    "Include/vulkan/vulkan_core.h": "6d7900c802f65dbee8d4e0819b2a75ea4220206573256e302017247941ff4b41",
}
FLAGS = "-DGGML_NATIVE=OFF -DGGML_VULKAN=ON -DGGML_CCACHE=OFF"
MEMBERS = {f"llama_cpp/lib/{name}.{ext}" for ext in ("dll", "lib")
           for name in ("llama", "mtmd", "ggml", "ggml-base", "ggml-cpu", "ggml-vulkan")}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fetch(url, filename, expected):
    target = CACHE / filename
    if not target.exists():
        with urllib.request.urlopen(url, timeout=180) as response:
            data = response.read()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Download mismatch: {filename}")
        target.write_bytes(data)
    if digest(target) != expected:
        raise ValueError(f"Invalid archive: {filename}")
    return target


def source():
    path = fetch(SOURCE, "llama.tar.gz", SOURCE_SHA)
    with tarfile.open(path) as tar:
        prefix = "llama_cpp_python-0.3.38/vendor/llama.cpp/"
        # Reference tree computed independently from the upstream GitHub commit archive.
        entries = []
        for item in tar:
            if item.isfile() and item.name.startswith(prefix) and item.name != prefix + ".git":
                entries.append((item.name[len(prefix):], hashlib.sha256(tar.extractfile(item).read()).hexdigest()))
        manifest = "".join(f"{h}  {name}\n" for name, h in sorted(entries))
        if hashlib.sha256(manifest.encode()).hexdigest() != TREE_SHA:
            raise ValueError("Unexpected llama.cpp source tree")
        for folder, commit in (("", BINDING), ("modules/vendor/llama.cpp/", LLAMA)):
            head = tar.extractfile(f"llama_cpp_python-0.3.38/.git/{folder}HEAD")
            if head.read().decode().strip() != commit:
                raise ValueError("Unexpected source revision")
        for name in ("LICENSE", "licenses/LICENSE-jsonhpp", "vendor/cpp-httplib/LICENSE",
                     "vendor/hash/rotate-bits/LICENSE.md", "vendor/hash/sha256/LICENSE",
                     "vendor/hash/xxhash/LICENSE"):
            member = tar.extractfile(f"llama_cpp_python-0.3.38/vendor/llama.cpp/{name}")
            notice = "llama.cpp.txt" if name == "LICENSE" else "llama-vendor.txt"
            if member.read().decode().strip() not in (Path("licenses") / notice).read_text(encoding="utf-8"):
                raise ValueError(f"License mismatch: {name}")
    return path


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def sdk_root():
    local = CACHE / "sdk" / SDK_VERSION
    default = local if local.is_dir() else Path("C:/VulkanSDK") / SDK_VERSION
    sdk = Path(os.environ.get("VULKAN_SDK") or default)
    if sdk.name != SDK_VERSION:
        raise ValueError(f"Expected Vulkan SDK directory {SDK_VERSION}, got {sdk.name}")
    for name in ("Bin/glslc.exe", "Include/vulkan/vulkan.h", "Lib/vulkan-1.lib",
                 "Include/spirv/unified1/spirv.hpp"):
        if not (sdk / name).is_file():
            raise FileNotFoundError(f"Vulkan SDK {SDK_VERSION} required: {name}")
    header = (sdk / "Include/vulkan/vulkan_core.h").read_text(encoding="utf-8")
    if "#define VK_HEADER_VERSION 370" not in header.splitlines():
        raise ValueError("Unexpected Vulkan header version")
    for name, expected in SDK_FILES.items():
        if digest(sdk / name) != expected:
            raise ValueError(f"Vulkan SDK mismatch: {name}")
    return sdk.resolve()


def build():
    src = source()
    work = Path(tempfile.mkdtemp(prefix="llama-", dir=CACHE)).resolve()
    sdk = sdk_root()
    glslc = sdk / "Bin/glslc.exe"
    run(glslc, "--version")
    env = dict(os.environ, VULKAN_SDK=str(sdk), CMAKE_GENERATOR="Visual Studio 17 2022", CMAKE_BUILD_PARALLEL_LEVEL="3",
               CMAKE_ARGS=FLAGS, PATH=str(glslc.parent) + os.pathsep + os.environ["PATH"])
    options = dict(Vulkan_INCLUDE_DIR=sdk / "Include",
                   Vulkan_LIBRARY=sdk / "Lib/vulkan-1.lib",
                   Vulkan_GLSLC_EXECUTABLE=glslc, CMAKE_PREFIX_PATH=sdk)
    run(sys.executable, "-m", "pip", "wheel", src, "-v", "--no-deps", "--no-cache-dir",
        "--wheel-dir", work, *[f"--config-settings=cmake.define.{k}={v.resolve().as_posix()}"
                               for k, v in options.items()], env=env)
    wheel, = work.glob("llama_cpp_python-*.whl")
    stage(wheel)


def stage(wheel):
    with zipfile.ZipFile(wheel) as z:
        if not MEMBERS.issubset(z.namelist()):
            raise ValueError("Missing CPU or Vulkan libraries")
    target = wheel.parent / "runtime"
    run(sys.executable, "-m", "pip", "install", "--no-index", "--no-deps", "--target", target, wheel)
    record = metadata(wheel)
    (wheel.parent / "build.json").write_text(json.dumps(record))
    (CACHE / "llama-root.txt").write_text(wheel.parent.name, encoding="ascii")


def root():
    folder = CACHE / (CACHE / "llama-root.txt").read_text(encoding="ascii")
    if folder.resolve().parent != CACHE.resolve() or not folder.name.startswith("llama-"):
        raise ValueError("Invalid llama build directory")
    return folder


def metadata(wheel):
    return dict(source=SOURCE, source_sha256=SOURCE_SHA, binding=BINDING, llama=LLAMA,
                sdk=SDK_VERSION, installer_sha256=SDK_SHA, flags=FLAGS, wheel_sha256=digest(wheel))


def compare_members(wheel, base):
    with zipfile.ZipFile(wheel) as z:
        for name in sorted(MEMBERS):
            if name not in z.namelist() or (base / name).read_bytes() != z.read(name):
                raise ValueError(f"Local llama build mismatch: {name}")


def verify(base):
    sdk_root()
    folder = root()
    wheel, = folder.glob("llama_cpp_python-*.whl")
    if json.loads((folder / "build.json").read_bytes()) != metadata(wheel):
        raise ValueError("Unexpected llama build record")
    source()
    compare_members(wheel, base)
    print("PASS 12 local llama.cpp files including Vulkan and CPU")


def deduplicate(base):
    # PyInstaller can collect linked DLLs twice when the wheel is on PYTHONPATH.
    for member in sorted(MEMBERS):
        if not member.endswith(".dll"):
            continue
        duplicate = base / Path(member).name
        if duplicate.exists():
            if duplicate.is_symlink() or digest(duplicate) != digest(base / member):
                raise ValueError(f"Conflicting llama DLL: {duplicate.name}")
            duplicate.unlink()


def clean():
    base = Path("frontend/src-tauri/server/_internal")
    if base.resolve() != Path.cwd() / base or not (base.parent / "server.exe").is_file():
        raise ValueError("Unexpected generated server directory")
    verify(base)
    deduplicate(base)


def check():
    runtime = root() / "runtime"
    verify(runtime)
    import llama_cpp
    if Path(llama_cpp.__file__).resolve().parents[1] != runtime.resolve():
        raise ValueError("Wrong llama_cpp import")
    if not llama_cpp.llama_supports_gpu_offload():
        print("No GPU reported on this machine. GPU execution must be verified separately.")


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        check()
    elif sys.argv[1:] == ["--clean"]:
        clean()
    elif not sys.argv[1:]:
        build()
    else:
        raise SystemExit("Expected --check or --clean, or no arguments to build")
