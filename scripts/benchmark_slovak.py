"""Offline Slovak ASR benchmark. Input pairs are basename.wav and basename.txt."""
import argparse
import os
from pathlib import Path
import re
import sys
import tempfile
import time
import unicodedata


def words(text):
    return re.findall(r"\w+", unicodedata.normalize("NFC", text).casefold())


def edits(reference, hypothesis):
    previous = list(range(len(hypothesis) + 1))
    for i, expected in enumerate(reference, 1):
        row = [i]
        for j, actual in enumerate(hypothesis, 1):
            row.append(min(previous[j] + 1, row[-1] + 1,
                           previous[j - 1] + (expected != actual)))
        previous = row
    return previous[-1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--cli", type=Path, required=True)
    args = parser.parse_args()
    clips = sorted(args.folder.glob("*.wav"))
    if not clips:
        parser.error("No WAV files")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    with tempfile.TemporaryDirectory() as temp:
        os.environ.update(WHISPER_CLI=str(args.cli.resolve(strict=True)),
                          WHISPER_MODEL=str(args.model.resolve(strict=True)),
                          LLM_DISABLED="1", EMBEDDINGS_DISABLED="1",
                          EMBEDDINGS_PATH=str(Path(temp) / "index.npz"))
        from app.services.transcription import TranscriptionService

        service = TranscriptionService()
        total = errors = 0
        for index, clip in enumerate(clips, 1):
            ref = words(clip.with_suffix(".txt").read_text(encoding="utf-8-sig"))
            if not ref:
                parser.error(f"Empty reference for clip {index}")
            start = time.monotonic()
            result = service.transcribe(str(clip.resolve()))
            if result["mode"] != "live":
                raise RuntimeError("Expected live transcription")
            count = edits(ref, words(result["text"]))
            total += len(ref)
            errors += count
            print(f"{index}: {count}/{len(ref)} ({time.monotonic()-start:.1f}s)", flush=True)
        print(f"WER {errors}/{total} = {100 * errors / total:.1f}%")


if __name__ == "__main__":
    main()
