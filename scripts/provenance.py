"""Verify the assembled Windows payload and prepare unmodified MPL sources."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tarfile
import tempfile
import tomllib
import urllib.request
import zipfile

ROOT = Path("frontend/src-tauri")
CACHE = Path(".cache")
LOCK = Path(__file__).with_name("binary-sources.json")
LOADER = CACHE / "build-loader/loader/Release/vulkan-1.dll"


NUMPY_EXTENSIONS = [
    "numpy/core/_multiarray_tests.cp312-win_amd64.pyd",
    "numpy/core/_multiarray_umath.cp312-win_amd64.pyd",
    "numpy/fft/_pocketfft_internal.cp312-win_amd64.pyd",
    "numpy/linalg/_umath_linalg.cp312-win_amd64.pyd",
    "numpy/random/_bounded_integers.cp312-win_amd64.pyd",
    "numpy/random/_common.cp312-win_amd64.pyd",
    "numpy/random/_generator.cp312-win_amd64.pyd",
    "numpy/random/_mt19937.cp312-win_amd64.pyd",
    "numpy/random/_pcg64.cp312-win_amd64.pyd",
    "numpy/random/_philox.cp312-win_amd64.pyd",
    "numpy/random/_sfc64.cp312-win_amd64.pyd",
    "numpy/random/bit_generator.cp312-win_amd64.pyd",
    "numpy/random/mtrand.cp312-win_amd64.pyd"
]


def compare(path, data):
    if path.read_bytes() != data:
        raise ValueError(f"Binary mismatch: {path.name}")


def checked(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Archive mismatch: {path.name}")


def coverage(actual, expected):
    if actual != expected:
        raise ValueError(f"Unexpected or missing binaries: {sorted(actual ^ expected)}")


def archive(folder, name, row):
    path = folder / name
    if not path.exists():
        data = urllib.request.urlopen(row["url"], timeout=90).read()
        if hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise ValueError(f"Download mismatch: {name}")
        path.write_bytes(data)
    checked(path, row["sha256"])
    return path


def prepare_nsis():
    name = "nsis-3.13.zip"
    folder = CACHE / "proof-wheels"
    folder.mkdir(exist_ok=True)
    path = archive(folder, name, json.loads(LOCK.read_bytes())[name])
    root = Path(tempfile.mkdtemp(prefix="tools-", dir=CACHE))
    with zipfile.ZipFile(path) as z:
        z.extractall(root)
    (CACHE / "nsis-root.txt").write_text(root.name, encoding="ascii")


def verify():
    nsis = CACHE / (CACHE / "nsis-root.txt").read_text(encoding="ascii")
    if nsis.resolve().parent != CACHE.resolve() or not nsis.name.startswith("tools-"):
        raise ValueError("Invalid NSIS toolchain path")
    import build_llama as llama
    sources = json.loads(LOCK.read_bytes())
    folder = CACHE / "proof-wheels"
    folder.mkdir(exist_ok=True)
    base = ROOT / "server/_internal"
    tools = Path(os.environ["LOCALAPPDATA"]) / "tauri"
    crates = tomllib.loads((ROOT / "Cargo.lock").read_text())["package"]
    hashes = {f"{c['name']}-{c['version']}.crate": c.get("checksum") for c in crates}
    llama.verify(base)
    expected = set(llama.MEMBERS)
    mpl = []
    for name, row in sources.items():
        path = archive(folder, name, row)
        if name.endswith(".crate"):
            checked(path, hashes[name])
            mpl.append(path)
            continue
        if name.endswith(".tar.gz"):
            with tarfile.open(path) as tar:
                compare(base / "certifi/cacert.pem", tar.extractfile(name[:-7] + "/certifi/cacert.pem").read())
            mpl.append(path)
            continue
        with zipfile.ZipFile(path) as z:
            for member in row.get("members", []):
                compare(base / member, z.read(member))
                expected.add(member)
            if name.startswith("certifi-"):
                compare(base / "certifi/cacert.pem", z.read("certifi/cacert.pem"))
            if name.startswith("pyinstaller-"):
                boot = "PyInstaller/bootloader/Windows-64bit-intel/run.exe"
                compare(CACHE / "packager" / boot, z.read(boot))
            if name.startswith("nsis-"):
                for entry in z.namelist():
                    if entry.endswith((".dll", ".exe", ".bin", ".nsh")):
                        compare(nsis / entry, z.read(entry))
                if z.read("nsis-3.13/COPYING").split() != Path("licenses/NSIS.txt").read_bytes().split():
                    raise ValueError("NSIS notice mismatch")
            if name == "nsis_tauri_utils.zip":
                dll = "Plugins/x86-unicode/nsis_tauri_utils.dll"
                compare(tools / "NSIS-plugins/nsis_tauri_utils-0.6.1" / dll, z.read(dll))
                if z.read("LICENSE_MIT").split() != Path("licenses/nsis-tauri-utils.txt").read_bytes().split():
                    raise ValueError("Tauri plugin notice mismatch")
    overlay = CACHE / (CACHE / "numpy-overlay.txt").read_text().strip()
    for key in NUMPY_EXTENSIONS:
        compare(base / key, (overlay / key).read_bytes())
        expected.add(key)
    for key in ("vulkan-1.dll", "llama_cpp/lib/vulkan-1.dll"):
        compare(base / key, LOADER.read_bytes())
        expected.add(key)
    actual = {p.relative_to(base).as_posix() for p in base.rglob("*")
              if p.suffix.lower() in (".dll", ".pyd", ".lib", ".exe")}
    coverage(actual, expected)
    inventory = json.loads((CACHE / "windows-licenses.json").read_bytes())
    required = {f"{n}-{v}" + (".crate" if scope == "cargo-win" else ".tar.gz")
                for scope, n, v, lic, _ in inventory["packages"] if lic == "MPL-2.0"}
    coverage({p.name for p in mpl}, required)
    script = (ROOT / "target/release/nsis/x64/installer.nsi").read_text(encoding="utf-8-sig")
    for option, value in (("INSTALLWEBVIEW2MODE", "downloadBootstrapper"),
                          ("WEBVIEW2BOOTSTRAPPERPATH", ""), ("WEBVIEW2INSTALLERPATH", "")):
        if f'!define {option} "{value}"' not in script.splitlines():
            raise ValueError(f"Review WebView2 distribution: {option}")
    with zipfile.ZipFile(CACHE / "MPL-sources.zip", "w") as out:
        for path in mpl:
            out.writestr(zipfile.ZipInfo(path.name), path.read_bytes())
        out.writestr(zipfile.ZipInfo("SHA256SUMS"), "".join(f"{sources[p.name]['sha256']}  {p.name}\n" for p in mpl))
    print(f"PASS {len(actual)} native files, {len(sources)} archives, {len(mpl)} MPL sources")


if __name__ == "__main__":
    if sys.argv[1:] == ["--prepare-nsis"]:
        prepare_nsis()
    else:
        verify()
