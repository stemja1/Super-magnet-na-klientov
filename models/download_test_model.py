"""Download the pinned Qwen3 CPU smoke-test model on explicit request."""
import hashlib
from pathlib import Path
import shutil
import tempfile
from urllib.request import urlopen

NAME = "Qwen3-0.6B-Q8_0.gguf"
REVISION = "23749fefcc72300e3a2ad315e1317431b06b590a"
DIGEST = "9465e63a22add5354d9bb4b99e90117043c7124007664907259bd16d043bb031"


def verify(path):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != DIGEST:
            raise ValueError(f"Unexpected SHA-256 for {path}")


def main():
    folder = Path(__file__).resolve().parent / "gguf"
    folder.mkdir(exist_ok=True)
    target = folder / NAME
    if target.exists():
        verify(target)
    else:
        with tempfile.TemporaryDirectory(dir=folder) as temp:
            path = Path(temp) / NAME
            url = f"https://huggingface.co/Qwen/Qwen3-0.6B-GGUF/resolve/{REVISION}/{NAME}"
            with urlopen(url, timeout=180) as src, path.open("wb") as dst:
                shutil.copyfileobj(src, dst)
            verify(path)
            path.replace(target)
    print(target)


if __name__ == "__main__":
    main()
