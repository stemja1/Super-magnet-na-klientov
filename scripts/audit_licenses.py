"""Collect notices from the exact Windows build. Run from repository root."""
import argparse
import hashlib
from importlib import metadata
import json
from pathlib import Path
import re
import subprocess
import sys

import redistribution as dist
import build_llama as llama

FRONT = Path("frontend")
TAURI = FRONT / "src-tauri"
SERVER = TAURI / "server"
EXTRA = Path("licenses")
VERSION = json.loads((TAURI / "tauri.conf.json").read_bytes())["version"]


def cargo(windows):
    cmd = ["cargo", "metadata", "--locked", "--format-version", "1",
           "--manifest-path", str(TAURI / "Cargo.toml"), "--features", "custom-protocol"]
    if windows:
        cmd += ["--filter-platform", "x86_64-pc-windows-msvc"]
    return json.loads(subprocess.check_output(cmd))


def texts(folder):
    return sorted(p for p in folder.iterdir() if p.is_file() and
                  re.match(r"(?i)licen[sc]e|copying|unlicense|notice|copyright", p.name))


def collect(full):
    records, notices = [], []
    dist.validate(SERVER.rglob("*"))
    if dist.overlay().resolve() not in {Path(p).resolve() for p in sys.path}:
        sys.path.insert(0, str(dist.overlay().resolve()))
    dist.verify_numpy()
    runtime = (llama.root() / "runtime").resolve()
    if runtime not in {Path(p).resolve() for p in sys.path}:
        sys.path.insert(0, str(runtime))
    def add(scope, name, version, license_id, files=(), source=""):
        if not license_id:
            raise ValueError(f"No license declaration for {name} {version}")
        records.append([scope, name, version, license_id, source])
        if files is None:
            return
        if not files:
            raise ValueError(f"No license text for {name} {version}")
        notices.append(f"\n===== {name} {version} ({license_id}) =====\n{source}")
        for path in files:
            data = path.read_text(encoding="utf-8-sig", errors="replace").strip()
            if not data:
                raise ValueError(f"Empty notice for {name}")
            notices.append(data)

    add("project", "Super magnet na klientov", VERSION, "MIT", [Path("LICENSE")])
    lock = json.loads((FRONT / "package-lock.json").read_bytes())
    for key, info in lock["packages"].items():
        if not key:
            continue
        name = key.split("node_modules/")[-1]
        dev = info.get("dev", False)
        if not dev and json.loads((FRONT / key / "package.json").read_bytes())["version"] != info["version"]:
            raise ValueError(f"npm version mismatch: {key}")
        add("npm-dev" if dev else "npm", name, info["version"], info.get("license"),
            None if dev else texts(FRONT / key), info.get("resolved", ""))

    graph = cargo(True)
    active = {n["id"] for n in graph["resolve"]["nodes"]}
    crates = (cargo(False) if full else graph)["packages"]
    mpl = next(p for i in crates if i["license"] == "MPL-2.0"
               for p in texts(Path(i["manifest_path"]).parent) if "Mozilla Public License" in p.read_text(errors="ignore"))
    for item in crates:
        name, version = item["name"], item["version"]
        if name == "super-magnet":
            continue
        win = item["id"] in active
        files = texts(Path(item["manifest_path"]).parent) if win else None
        if win and not files:
            if name == "selectors" and item["license"] == "MPL-2.0":
                files = [mpl]
            elif name.startswith("webview2-com"):
                files = [EXTRA / "webview2-rs.txt"]
            elif name == "alloc-stdlib":
                files = [EXTRA / "alloc-stdlib.txt"]
        add("cargo-win" if win else "cargo-other", name, version, item["license"], files,
            f"https://crates.io/api/v1/crates/{name}/{version}/download")

    add("runtime", "CPython", sys.version.split()[0], "PSF-2.0 + bundled notices",
        [Path(sys.base_prefix) / "LICENSE.txt"])
    overrides = {"colorama": "BSD-3-Clause", "jinja2": "BSD-3-Clause",
                 "numpy": "BSD-3-Clause + bundled libraries (see LICENSE.txt)"}
    for d in sorted(metadata.distributions(), key=lambda d: d.name.lower()):
        name = d.name.lower()
        if name == "numpy" and Path(d.locate_file("")).resolve() != dist.overlay().resolve():
            continue
        if name.replace("_", "-") == "llama-cpp-python" and Path(d.locate_file("")).resolve() != runtime:
            continue
        lic = overrides.get(name) or d.metadata.get("License-Expression") or d.metadata.get("License")
        files = [Path(d.locate_file(f)) for f in d.files or []
                 if ".dist-info/" in str(f) and re.match("(?i)licen[sc]e|copying|notice", f.name)]
        if name == "numpy":
            files.extend([dist.overlay() / "lapack.txt", dist.overlay() / "libdivide.txt"])
            files.extend(sorted((dist.overlay() / "numpy").rglob("LICENSE*")))
        url = f"https://pypi.org/project/{d.name}/{d.version}/"
        if name.replace("_", "-") == "llama-cpp-python":
            url = llama.SOURCE
        add("python-env", d.name, d.version, lic, files, url)
    tools = Path(".cache/packager")
    for folder in (tools, tools / "setuptools/_vendor"):
        for info in sorted(folder.glob("*.dist-info")):
            d = metadata.Distribution.at(info)
            known = {"pyinstaller": "GPL-2.0-or-later with bootloader exception",
                     "pyinstaller-hooks-contrib": "see PyInstaller Community Hooks LICENSE",
                     "backports.tarfile": "MIT", "jaraco.text": "MIT"}
            lic = known.get(d.name.lower()) or d.metadata.get("License-Expression") or d.metadata.get("License")
            files = sorted(p for p in info.rglob("*") if p.is_file() and
                           re.match(r"(?i)licen[sc]e|copying|notice", p.name))
            add("packager" if folder == tools else "packager-vendor", d.name, d.version,
                lic, files, f"https://pypi.org/project/{d.name}/{d.version}/")
    if not any(row[1].lower() == "pyinstaller" for row in records):
        raise ValueError("PyInstaller license missing")
    add("packager", "NSIS", "3.13", "see COPYING", [EXTRA / "NSIS.txt"])
    add("packager", "nsis-tauri-utils", "0.6.1", "MIT", [EXTRA / "nsis-tauri-utils.txt"],
        "https://github.com/tauri-apps/nsis-tauri-utils/releases/tag/nsis_tauri_utils-v0.6.1")
    notices.append("MPL 2.0 source code / Zdrojové súbory MPL 2.0: MPL-sources.zip "
                   "(distributed alongside the installer / pri inštalátore). "
                   "Original archives and SHA-256:")
    archives = json.loads(Path("scripts/binary-sources.json").read_bytes())
    for filename, source in archives.items():
        if filename.endswith((".crate", ".tar.gz")):
            notices.append(f"{filename} {source['sha256']} {source['url']}")
    add("native", "llama.cpp vendor notices", "f5e6915c", "MIT, BSD-2-Clause, public domain",
        [EXTRA / "llama-vendor.txt"], "https://github.com/ggml-org/llama.cpp/tree/f5e6915c28f10330885fcb9243a93ae98d3115ab")
    add("native", "Vulkan SDK headers (Vulkan and SPIR-V)", llama.SDK_VERSION, "see upstream notices",
        [EXTRA / "sdk-headers.txt"], "https://vulkan.lunarg.com/license/")
    for name in ["llama.cpp", "OpenSSL"]:
        add("native", name, "see source", "MIT" if name == "llama.cpp" else "Apache-2.0", [EXTRA / (name + ".txt")])
    for name, path in [("Loader", "loader/LICENSE.txt"), ("Headers", "headers/LICENSE.md")]:
        upstream = Path(".cache") / path
        add("native", "Vulkan-" + name, "1.4.321", "see upstream notices",
            [upstream, *sorted((upstream.parent / "LICENSES").glob("*.txt"))])
    optional = {"faiss-cpu": "MIT", "sentence-transformers": "Apache-2.0",
                "redis": "MIT", "celery": "BSD-3-Clause"}
    for line in Path("backend/requirements-llm.txt").read_text().splitlines():
        if "==" in line:
            name, version = line.split("==")
            if name != "llama-cpp-python":
                add("optional", name, version, optional[name], None, f"https://pypi.org/project/{name}/{version}/")
    return sorted(records), "\n\n".join(notices) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--full", action="store_true", help="Include other Cargo platforms in docs")
    args = parser.parse_args()
    rows, body = collect(args.full)
    output = SERVER / "THIRD-PARTY-NOTICES.txt"
    output.write_text(body, encoding="utf-8", newline="\n")
    manifest = {"version": VERSION, "columns": ["scope", "package", "version", "license", "source"],
                "packages": rows, "llama_build": json.loads((llama.root() / "build.json").read_text()),
                "numpy_build": json.loads((dist.overlay() / "build.json").read_text())}
    if args.full:
        manifest["server_files"] = {p.relative_to(SERVER).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                                    for p in sorted(SERVER.rglob("*")) if p.is_file()}
    target = Path("docs/license-inventory.json") if args.full else Path(".cache/windows-licenses.json")
    target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
    print(f"PASS {len(rows)} license records, {output.stat().st_size} bytes of notices")
