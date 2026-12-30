"""Build the desktop NumPy overlay and validate the isolated PyInstaller payload."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile

SOURCE = "https://files.pythonhosted.org/packages/65/6e/09db70a523a96d25e115e71cc56a6f9031e7b8cd166c1ac8438307c14058/numpy-1.26.4.tar.gz"
DIGEST = "2a02aba9ed12e4ac4eb3ea9421c420301a0c6460d9830d74a9df87efa4912010"
ARGS = ("-Dblas=none", "-Dlapack=none", "-Dallow-noblas=true")
CACHE = Path(".cache")
SERVER = Path("frontend/src-tauri/server")
MS = ("api-ms-win-", "ucrtbase", "msvcp", "vcruntime", "vcomp", "concrt", "vccorlib")
FORBIDDEN = ("openblas", "quadmath", "libgfortran", "libgcc_s")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare():
    source = CACHE / "numpy-1.26.4.tar.gz"
    if not source.exists():
        urllib.request.urlretrieve(SOURCE, source)
    if digest(source) != DIGEST:
        raise ValueError("Unexpected NumPy source archive")
    work = Path(tempfile.mkdtemp(dir=CACHE, prefix="numpy-build-"))
    pip = [sys.executable, "-m", "pip"]
    subprocess.run([*pip, "wheel", str(source), "--no-deps", "--no-cache-dir",
                    "--config-settings=setup-args=--vsenv",
                    *["--config-settings=setup-args=" + a for a in ARGS],
                    "--config-settings=compile-args=-j3", "--wheel-dir", str(work)],
                   env=dict(os.environ, CC="cl", CXX="cl"), check=True)
    wheel, = work.glob("numpy-*.whl")
    stage(wheel, source)


def stage(wheel, source):
    if digest(source) != DIGEST:
        raise ValueError("Unexpected NumPy source archive")
    with zipfile.ZipFile(wheel) as archive:
        if any(n.lower().endswith(".dll") for n in archive.namelist()):
            raise ValueError("Unexpected DLL in local NumPy wheel")
    target = Path(tempfile.mkdtemp(dir=CACHE, prefix="numpy-runtime-"))
    subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps", "--no-index",
                    "--target", str(target), str(wheel)], check=True)
    with tarfile.open(source) as archive:
        for folder, name in (("linalg/lapack_lite", "lapack"), ("core/include/numpy/libdivide", "libdivide")):
            data = archive.extractfile(f"numpy-1.26.4/numpy/{folder}/LICENSE.txt").read()
            (target / f"{name}.txt").write_bytes(data)
    info = dict(source=SOURCE, source_sha256=DIGEST, options=ARGS, wheel_sha256=digest(wheel))
    (target / "build.json").write_text(json.dumps(info))
    (CACHE / "numpy-overlay.txt").write_text(target.name, encoding="ascii")


def overlay():
    path = CACHE / (CACHE / "numpy-overlay.txt").read_text(encoding="ascii")
    if path.resolve().parent != CACHE.resolve() or not path.name.startswith("numpy-runtime-"):
        raise ValueError("Invalid overlay")
    return path


def verify_numpy():
    info = json.loads((overlay() / "build.json").read_text())
    if (info["source_sha256"], info["source"], info["options"]) != (DIGEST, SOURCE, list(ARGS)):
        raise ValueError("Stale NumPy overlay")
    import numpy as np
    if np.__version__ != "1.26.4" or Path(np.__file__).resolve().parents[1] != overlay().resolve():
        raise ValueError("Wrong NumPy build")
    if any(np.__config__.CONFIG["Compilers"][lang]["name"] != "msvc" for lang in ("c", "c++")):
        raise ValueError("Desktop NumPy requires MSVC")
    deps = np.__config__.CONFIG["Build Dependencies"]
    if (deps["blas"].get("found") or deps["blas"]["name"] != "none"
            or deps["lapack"].get("detection method") != "internal"):
        raise ValueError("External BLAS or LAPACK detected")
    np.testing.assert_allclose(np.linalg.solve([[2., 0.], [0., 4.]], [6., 8.]), [3., 2.])
    print("PASS local NumPy without external BLAS/LAPACK")


def validate(paths):
    for p in paths:
        name = p.name.lower()
        if (name.endswith(".dll") and name.startswith(MS)) or any(s in name for s in FORBIDDEN):
            raise ValueError(f"Excluded runtime in package: {name}")


def clean():
    # Only remove generated DLL copies from this build's _internal directory.
    root = SERVER / "_internal"
    if root.resolve() != Path.cwd() / root or not (SERVER / "server.exe").is_file():
        raise ValueError("Unexpected staging path")
    for p in root.glob("*.dll"):
        if p.name.lower().startswith(MS):
            p.unlink()
    validate(SERVER.rglob("*"))
    # Check every shipped NumPy extension against our own build.
    extensions = list((root / "numpy").rglob("*.pyd"))
    if not extensions:
        raise ValueError("NumPy extensions missing")
    for p in extensions:
        if digest(p) != digest(overlay() / p.relative_to(root)):
            raise ValueError("NumPy extension mismatch")
    print(f"PASS {len(extensions)} NumPy extensions, no forbidden runtimes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "check", "clean"])
    {"prepare": prepare, "check": verify_numpy, "clean": clean}[parser.parse_args().action]()
