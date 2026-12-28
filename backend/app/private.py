"""Private, atomic local storage. Keys are independent of JWT rotation."""
import os
import secrets
from pathlib import Path
from tempfile import NamedTemporaryFile


def write_private(path, data, *, replace=True):
    path = Path(path)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp.close()
            if replace:
                os.replace(tmp.name, path)
            else:
                os.link(tmp.name, path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def key(path, generate=secrets.token_bytes):
    path = Path(path)
    if not path.exists():
        try:
            write_private(path, generate(), replace=False)
        except FileExistsError:
            pass
    value = path.read_bytes()
    if len(value) < 32:
        raise ValueError("Invalid local key")
    return value
