"""Verify the sole binary patch made by Tauri 2 when bundling NSIS."""
from pathlib import Path
import sys


def matches(build: bytes, installed: bytes) -> bool:
    marker = b"__TAURI_BUNDLE_TYPE_VAR_UNK"
    return (build.count(marker) == 1 and
            build.replace(marker, b"__TAURI_BUNDLE_TYPE_VAR_NSS", 1) == installed)


if __name__ == "__main__":
    if not matches(Path(sys.argv[1]).read_bytes(), Path(sys.argv[2]).read_bytes()):
        raise SystemExit("Unexpected NSIS binary")
