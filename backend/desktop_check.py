"""Read-only local desktop setup probe. No model loads or settings changes."""
import argparse
import json
import os
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
CIM = """
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$cpu = Get-CimInstance Win32_Processor | Select-Object -First 1
$os = Get-CimInstance Win32_OperatingSystem
@{
  os = $os.Caption
  cpu = $cpu.Name.Trim()
  cores = $cpu.NumberOfCores
  ram_mib = [int]($os.TotalVisibleMemorySize / 1024)
  graphics = @(Get-CimInstance Win32_VideoController | Select-Object Name, DriverVersion)
} | ConvertTo-Json -Compress
"""


def run(args):
    return subprocess.check_output(args, timeout=20, encoding="utf-8-sig",
                                   errors="replace", stderr=subprocess.DEVNULL)


def inspect_machine(directory, read=run):
    system = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32"
    warnings = []
    try:
        hardware = json.loads(read([str(system / "WindowsPowerShell/v1.0/powershell.exe"),
                                    "-NoProfile", "-NonInteractive", "-Command", CIM]))
        if not isinstance(hardware, dict):
            raise ValueError
    except (OSError, ValueError, subprocess.SubprocessError):
        warnings.append("Systémové údaje Windows sa nepodarilo načítať.")
        hardware = {}

    devices = []
    try:
        for line in read([str(system / "vulkaninfo.exe"), "--summary"]).splitlines():
            field, _, value = line.partition("=")
            if field.strip() == "deviceName" and value.strip():
                devices.append(value.strip())
    except (OSError, subprocess.SubprocessError):
        warnings.append("Vulkan sa nepodarilo overiť.")

    models = []
    try:
        for path in sorted(directory.glob("*.gguf"), key=lambda p: p.name.casefold()):
            if path.is_symlink() or not path.is_file():
                continue
            try:
                with path.open("rb") as stream:
                    header = stream.read(4) == b"GGUF"
                models.append(dict(name=path.name, bytes=path.stat().st_size, header=header))
            except OSError:
                warnings.append("Niektoré súbory modelov sa nedajú čítať.")
    except OSError:
        warnings.append("Priečinok modelov je nedostupný.")
    if not any(model["header"] for model in models):
        warnings.append("V models/gguf chýba súbor s hlavičkou GGUF.")

    target = devices == ["AMD Radeon RX 7700 XT"] and hardware.get("ram_mib", 0) >= 15000
    cores = hardware.get("cores") or 1
    suggested = dict(LLM_CONTEXT=4096, LLM_GPU_LAYERS=-1 if target else 0,
                     LLM_THREADS=max(1, min(6, cores)))
    return dict(hardware=hardware, vulkan=devices, models=models, suggested=suggested, warnings=warnings)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Lokálna kontrola pred nastavením aplikácie")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = inspect_machine(ROOT / "models/gguf")
    if args.json:
        print(json.dumps(result))
    else:
        info = result["hardware"]
        print(info.get("os", "Neznámy systém"), info.get("cpu", ""), info.get("ram_mib", "?"), "MiB RAM")
        for card in info.get("graphics", []):
            print(card["Name"], "· ovládač", card["DriverVersion"])
        print("Vulkan ·", ", ".join(result["vulkan"]) or "nezistený")
        for model in result["models"]:
            print(model["name"], model["bytes"], "B", "· GGUF" if model["header"] else "· chybná hlavička")
        for warning in result["warnings"]:
            print(warning)
        print("Návrh na testovanie bez zmeny nastavení")
        for name, value in result["suggested"].items():
            print(f"{name}={value}")
