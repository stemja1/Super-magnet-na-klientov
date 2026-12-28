"""Build the Vulkan binding in a separate venv and run an isolated benchmark."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import venv

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".venv-vulkan"
MODEL = ROOT / "models" / "gguf" / "Qwen3-8B-Q4_K_M.gguf"


def prerequisites():
    missing = [exe for exe in ("cmake", "glslc", "vulkaninfo") if not shutil.which(exe)]
    if not any(shutil.which(exe) for exe in ("cl", "c++", "clang++", "g++")):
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
    args = parser.parse_args()
    prerequisites()
    if args.check:
        return
    if not ENV.exists():
        venv.create(ENV, with_pip=True)
    python = ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.is_file():
        raise SystemExit(f"Invalid venv: {ENV}")
    pip = [str(python), "-m", "pip", "install"]
    subprocess.run([*pip, "-r", ROOT / "backend/requirements.txt"], check=True)
    build_env = dict(os.environ, CMAKE_ARGS="-DGGML_VULKAN=ON", CMAKE_BUILD_PARALLEL_LEVEL="2")
    subprocess.run([*pip, "--no-cache-dir", "--no-binary=llama-cpp-python",
                    *(["--force-reinstall", "--no-deps"] if args.rebuild and (ENV / ".binding-installed").exists() else []),
                    "llama-cpp-python==0.3.38"], check=True, env=build_env)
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
