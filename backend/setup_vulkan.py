"""Build the Vulkan binding in a separate venv and run an isolated benchmark."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import venv
import sys

WHEEL = ("https://github.com/abetlen/llama-cpp-python/releases/download/v0.3.38-vulkan/"
         "llama_cpp_python-0.3.38-py3-none-win_amd64.whl"
         "#sha256=8ff57108f7d4f5fe52b5c258a845a351db497f220f8257eee75c6191f408a065")

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".venv-vulkan"
MODEL = ROOT / "models" / "gguf" / "Qwen3-8B-Q4_K_M.gguf"


def prerequisites(prebuilt=False):
    if prebuilt and (sys.platform != "win32" or sys.maxsize <= 2**32):
        raise SystemExit("Prebuilt Vulkan requires Windows x64")
    missing = [exe for exe in (("vulkaninfo",) if prebuilt else ("cmake", "glslc", "vulkaninfo")) if not shutil.which(exe)]
    if not prebuilt and not any(shutil.which(exe) for exe in ("cl", "c++", "clang++", "g++")):
        missing.append("C++ compiler")
    if missing:
        raise SystemExit("Missing tools: " + ", ".join(missing))
    info = subprocess.check_output(["vulkaninfo", "--summary"], text=True, errors="replace", timeout=30)
    devices = [line.strip() for line in info.splitlines() if "deviceName" in line]
    print(*devices, sep="\n", flush=True)
    if not any("7700 XT" in line.upper() for line in devices):
        raise SystemExit("RX 7700 XT not found by Vulkan. Check the AMD driver.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Only check the toolchain and driver")
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--prebuilt", action="store_true", help="Use pinned Windows x64 Vulkan wheel")
    args = parser.parse_args()
    prerequisites(args.prebuilt)
    if args.check:
        return
    if not ENV.exists():
        venv.create(ENV, with_pip=True)
    python = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        raise SystemExit(f"Invalid venv: {ENV}")
    pip = [str(python), "-m", "pip", "install"]
    subprocess.run([*pip, "-r", ROOT / "backend/requirements.txt"], check=True)
    if args.prebuilt:
        subprocess.run([*pip, "--no-deps", "--force-reinstall", WHEEL], check=True)
        subprocess.run([*pip, "llama-cpp-python==0.3.38"], check=True)
    else:
        build_env = dict(os.environ, CMAKE_ARGS="-DGGML_VULKAN=ON", CMAKE_BUILD_PARALLEL_LEVEL="2")
        subprocess.run([*pip, "--no-cache-dir", "--no-binary=llama-cpp-python",
                        *(["--force-reinstall", "--no-deps"] if (args.rebuild and (ENV / ".binding-installed").exists())
                           or (ENV / ".prebuilt").exists() else []),
                        "llama-cpp-python==0.3.38"], check=True, env=build_env)
    marker = ENV / ".prebuilt"
    if args.prebuilt:
        marker.touch()
    else:
        marker.unlink(missing_ok=True)
    (ENV / ".binding-installed").touch()
    subprocess.run([python, ROOT / "models/download_qwen8.py"], check=True)
    result = subprocess.run([python, ROOT / "backend/benchmark_ai.py", "--device", "vulkan",
                             "--threads", "6", "--model", MODEL], stdout=subprocess.PIPE)
    if result.stdout:
        report = ROOT / "vulkan-report.json"
        report.write_bytes(result.stdout)
        print(report)
    result.check_returncode()
    device = json.loads(result.stdout).get("vulkan_device") or ""
    if "7700 XT" not in device.upper():
        raise SystemExit("Vulkan used another adapter. Check GGML_VK_VISIBLE_DEVICES.")


if __name__ == "__main__":
    main()
