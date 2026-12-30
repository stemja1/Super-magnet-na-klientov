"""Check the exact GitHub artifact ZIP without extracting or executing files."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile


def digest(stream):
    h = hashlib.sha256()
    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
        h.update(chunk)
    return h.hexdigest()


def verify(path, archive_hash, installer_hash):
    config = Path(__file__).resolve().parents[1] / "frontend/src-tauri/tauri.conf.json"
    app = json.loads(config.read_bytes())
    name = f"{app['productName']}_{app['version']}_x64-setup.exe"
    with open(path, "rb") as stream:
        if digest(stream) != archive_hash.lower():
            raise ValueError("ZIP digest mismatch")
        with zipfile.ZipFile(stream) as archive:
            if archive.namelist() != [name]:
                raise ValueError("Expected only the versioned NSIS installer")
            entry = archive.infolist()[0]
            if not 0 < entry.file_size <= 2**31 or (entry.external_attr >> 28) not in (0, 8):
                raise ValueError("Invalid installer entry")
            with archive.open(entry) as exe:
                if digest(exe) != installer_hash.lower():
                    raise ValueError("Installer digest mismatch")


if __name__ == "__main__":
    verify(*sys.argv[1:])
    print("Verified archive and tested installer SHA-256")
