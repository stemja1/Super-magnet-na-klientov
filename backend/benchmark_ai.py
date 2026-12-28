"""Run isolated local inference and report end-to-end throughput and adapter VRAM."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

EMAIL = ("Napíš krátky e-mail po slovensky. Uveď predmet a použi iba dodané fakty.\n"
         "Firma Lipka požiadala o cenovú ponuku na web. Navrhni telefonát vo štvrtok. "
         "Neuvádzaj cenu ani konkrétny čas.")
CALL = "Klient má záujem o web. Zajtra mu pošleme cenovú ponuku."


def measure():
    from app.services.llm_orchestrator import orchestrator
    from app.services.leads import evaluate_lead
    from app.models.lead import Lead
    from app.llm_orchestrator.prompts import CALL_SUMMARIZATION_TEMPLATE
    from app.config import settings

    if orchestrator.backend != "llama_cpp":
        raise RuntimeError("No GGUF loaded. Check LLM_MODEL_PATH and llama-cpp-python.")
    report = {"model": Path(orchestrator.model_path).name, "threads": settings.LLM_THREADS,
              "context": settings.LLM_CONTEXT, "requested_layers": settings.LLM_GPU_LAYERS,
              "gpu_capable": orchestrator.gpu_capable, "tasks": {}, "scores": []}
    # Observe the first sampled token without switching to a different prompt or API.
    model = orchestrator.model
    generate = model.generate

    def timed(*args, **kwargs):
        for token in generate(*args, **kwargs):
            if not timings:
                timings.append(time.perf_counter())
            yield token

    model.generate = timed
    timings = []
    for task, prompt, words in [
        ("email", EMAIL, ["predmet", "lipka", "štvrt"]),
        ("summary", CALL_SUMMARIZATION_TEMPLATE.format(transcript=CALL), ["web", "zajtra", "ponuk"]),
    ]:
        timings.clear()
        start = time.perf_counter()
        result = orchestrator.generate(prompt, max_tokens=144, temperature=0)
        latency = time.perf_counter() - start
        if result["cached"] or not result["text"]:
            raise RuntimeError("Expected a fresh response")
        text = result["text"]
        report["tasks"][task] = {
            "first_token_seconds": round(timings[0] - start, 4),
            "seconds": round(latency, 3), "tokens": result["tokens_used"],
            "tokens_per_second": round(result["tokens_used"] / latency, 2),
            "missing_terms": [word for word in words if word not in text.casefold()],
            "truncated": result["finish_reason"] == "length", "text": text,
        }
    for notes in ["Nemáme záujem.", "", "Zákazník požiadal o cenovú ponuku."]:
        result = evaluate_lead(Lead(company_name="Lipka", notes=notes))
        report["scores"].append({"notes": notes, **result})
    if sys.platform == "win32":
        import ctypes
        class Memory(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_uint32), ("faults", ctypes.c_uint32),
                        ("peak", ctypes.c_size_t), ("rest", ctypes.c_size_t * 7)]
        mem = Memory()
        size = ctypes.sizeof(mem)
        if ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1), ctypes.byref(mem), size):
            report["peak_working_set_mib"] = round(mem.peak / 2**20, 1)
    print(json.dumps(report, ensure_ascii=True))


def vram():
    """Adapter-wide dedicated bytes. No fabricated zero on unsupported platforms."""
    try:
        if sys.platform == "win32":
            command = ("$ErrorActionPreference='Stop'; "
                       "Get-CimInstance Win32_PerfFormattedData_GPUPerformanceCounters_GPUAdapterMemory "
                       "| ForEach-Object { $_.DedicatedUsage }")
            out = subprocess.check_output(["powershell.exe", "-NoProfile", "-Command", command],
                                          text=True, timeout=5, stderr=subprocess.DEVNULL)
            values = [int(x) for x in out.split()]
        else:
            values = [int(p.read_text()) for p in Path("/sys/class/drm").glob("card[0-9]*/device/mem_info_vram_used")]
        return round(sum(values) / 2**20, 1) if values else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def acceleration(log, requested=None):
    layers = re.search(r"offloaded (\d+)/(\d+) layers to GPU", log)
    device = re.search(r"using device ((Vulkan\d+)\b[^\r\n]*)", log)
    buffer = (re.search(r"\b" + device[2] + r"\s+model buffer size\s*=\s*([\d.]+) MiB", log)
              if device else None)
    actual = int(layers[1]) if layers else None
    total = int(layers[2]) if layers else None
    expected = total if requested == -1 else requested
    matched = expected is None or actual == expected
    return {"gpu_layers": actual, "total_layers": total,
            "vulkan_device": device[1] if device else None,
            "vulkan_model_mib": float(buffer[1]) if buffer else None,
            "vulkan_verified": bool(actual and actual <= total and matched and buffer and float(buffer[1]) > 0)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--device", choices=["cpu", "vulkan"], required=True)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--layers", type=int, default=-1)
    parser.add_argument("--context", type=int, choices=[4096, 8192], default=4096)
    args = parser.parse_args()
    if not args.model.is_file():
        parser.error("Provide a GGUF file")
    baseline = vram()
    samples = []
    with tempfile.TemporaryDirectory() as temp:
        env = dict(os.environ, LLM_MODEL_PATH=str(args.model.resolve()), LLM_DISABLED="0",
                   LLM_CONTEXT=str(args.context), LLM_THREADS=str(args.threads), LLM_VERBOSE="1", EMBEDDINGS_DISABLED="1",
                   LLM_GPU_LAYERS=str(args.layers if args.device == "vulkan" else 0),
                   JWT_KEY_FILE=str(Path(temp) / "key"))
        with tempfile.TemporaryFile() as logs, tempfile.TemporaryFile() as result:
            with subprocess.Popen([sys.executable, "-c", "from benchmark_ai import measure; measure()"],
                                  env=env, cwd=Path(__file__).parent, stdout=result, stderr=logs) as child:
                while child.poll() is None:
                    value = vram()
                    if value is not None:
                        samples.append(value)
                    time.sleep(0.5)
            logs.seek(0)
            log = logs.read().decode(errors="replace")
            if child.returncode:
                raise SystemExit(log[-2000:] or f"Benchmark failed ({child.returncode})")
            result.seek(0)
            report = json.load(result)
    report["offload_log"] = [line for line in log.splitlines() if any(
        term in line for term in ("using device Vulkan", "offloaded ", "model buffer size"))]
    report.update(acceleration(log, report["requested_layers"]), baseline_vram_mib=baseline, peak_vram_mib=max(samples, default=None))
    print(json.dumps(report, ensure_ascii=True, indent=2))
    if args.device == "cpu" and report["gpu_layers"]:
        raise SystemExit("Unexpected GPU offload during CPU benchmark")
    if args.device == "vulkan" and not report["vulkan_verified"]:
        raise SystemExit("Vulkan offload unverified. Check driver, Vulkan build and layer count.")


if __name__ == "__main__":
    main()
