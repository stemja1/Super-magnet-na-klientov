"""Fetch the official Qwen3 8B GGUF in resumable blocks, then verify it."""
from pathlib import Path
import hashlib
import shutil
import time
from urllib.request import Request, urlopen

NAME = "Qwen3-8B-Q4_K_M.gguf"
SIZE = 5027783488
REV = "7c41481f57cb95916b40956ab2f0b139b296d974"
URL = f"https://huggingface.co/Qwen/Qwen3-8B-GGUF/resolve/{REV}/{NAME}"
DIGEST = "d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785"
BLOCK = 32 * 1024**2


def verify(path):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != DIGEST:
            raise ValueError(f"SHA-256 mismatch. Move {path} aside before retrying.")


def download(folder):
    folder.mkdir(exist_ok=True, parents=True)
    target = folder / NAME
    if target.exists():
        verify(target)
        return target
    partial = target.with_suffix(".part")
    offset = partial.stat().st_size if partial.exists() else 0
    if shutil.disk_usage(folder).free < SIZE - offset + 256 * 1024**2:
        raise OSError("Insufficient space for GGUF and 256 MiB reserve")
    with partial.open("ab") as output:
        while offset < SIZE:
            end = min(offset + BLOCK, SIZE) - 1
            request = Request(URL, headers={"Range": f"bytes={offset}-{end}"})
            for attempt in range(3):
                try:
                    with urlopen(request, timeout=120) as response:
                        if response.headers.get("Content-Range") != f"bytes {offset}-{end}/{SIZE}":
                            raise OSError("Server returned the wrong range")
                        data = response.read(end - offset + 1)
                        if len(data) != end - offset + 1:
                            raise OSError("Short download")
                    break
                except OSError:
                    if attempt == 2:
                        raise
                    time.sleep(2 ** attempt)
            output.write(data)
            offset += len(data)
            print(f"{offset / SIZE:.1%}", flush=True)
    verify(partial)
    partial.replace(target)
    return target


if __name__ == "__main__":
    print(download(Path(__file__).resolve().parent / "gguf"))
