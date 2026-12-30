import json
from pathlib import Path
import runpy
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
monitor = runpy.run_path(str(ROOT / "scripts/check_actions.py"))


def test_signpath_policy():
    app = json.loads((ROOT / "frontend/src-tauri/tauri.conf.json").read_bytes())
    policy = ET.parse(ROOT / "scripts/signpath-rc.xml").getroot()
    ns = "{http://signpath.io/artifact-configuration/v1}"
    assert [n.tag for n in policy.iter()] == [
        ns + name for name in ("artifact-configuration", "zip-file", "pe-file", "authenticode-sign")]
    assert policy[0][0].attrib == {
        "path": f"{app['productName']}_{app['version']}_x64-setup.exe",
        "product-name": app["productName"], "product-version": app["version"],
        "min-matches": "1", "max-matches": "1",
    }
    assert not policy[0][0][0].attrib


def test_only_tested_current_attempt_is_identified():
    run = dict(head_sha="abc", head_branch="main", event="push", path=".github/workflows/ci.yml",
               id=10, run_attempt=2, conclusion="success")
    jobs = [dict(name=n, run_attempt=2, status="completed", conclusion="success") for n in monitor["JOBS"]]
    artifact = dict(name="unsigned-nsis-10-2", id=42, expired=False, size_in_bytes=100, digest="sha256:" + "a" * 64)

    def check(r=run, j=jobs, a=None):
        return monitor["assess"]("abc", r, j, [artifact] if a is None else a)

    assert check() == "REVIEW unsigned-nsis-10-2 artifact-id=42"
    for change in (dict(head_sha="old"), dict(event="pull_request"), dict(head_branch="dev"),
                   dict(conclusion="failure"), dict(run_attempt=3)):
        assert check(r={**run, **change}).startswith("BLOCKED")
    for artifacts in ([dict(artifact, digest=None)], [dict(artifact, digest="sha256:bad")], [], [artifact, artifact], [dict(artifact, expired=True)],
                      [dict(artifact, size_in_bytes=0)], [dict(artifact, name="windows-acceptance-10-2")]):
        assert check(a=artifacts).startswith("BLOCKED")
    assert check(j=jobs[:-1]).startswith("BLOCKED")
    assert check(j=[dict(jobs[0], conclusion="skipped"), *jobs[1:]]).startswith("BLOCKED")
    pending = dict(run, status="pending", conclusion=None)
    assert check(pending, []).startswith("PENDING")
    assert check(j=[dict(job, run_attempt=1) for job in jobs]).startswith("BLOCKED")
    queued = dict(jobs[0], status="queued", runner_id=None, conclusion=None)
    assert check(pending, [queued]).startswith("QUEUED")
    assert check(pending, [queued, dict(jobs[1], conclusion="failure")]).startswith("BLOCKED")


def test_incident_timeout(monkeypatch, capsys):
    sha = "a" * 40
    responses = iter([{"sha": sha}, {"workflow_runs": [dict(
        head_sha=sha, head_branch="main", event="push", path=".github/workflows/ci.yml",
        id=1, run_attempt=1, conclusion=None, html_url="example", created_at="now")]},
        {"jobs": [dict(name="windows", labels=[], runner_name=None, status="queued",
                       run_attempt=1, conclusion=None)]}])

    def fetch(url):
        if "githubstatus.com" in url:
            raise TimeoutError
        return next(responses)

    monkeypatch.setitem(monitor["main"].__globals__, "get", fetch)
    assert monitor["main"]() == 1
    assert "QUEUED" in capsys.readouterr().out


def test_uploaded_archive(tmp_path):
    import hashlib
    import zipfile
    import pytest

    verify = runpy.run_path(str(ROOT / "scripts/verify_archive.py"))["verify"]
    policy = ET.parse(ROOT / "scripts/signpath-rc.xml").getroot()
    name = policy[0][0].attrib["path"]
    path = tmp_path / "input.zip"
    payload = b"fixture"
    sha = hashlib.sha256(payload).hexdigest()

    def pack(*names):
        with zipfile.ZipFile(path, "w") as archive:
            for filename in names:
                archive.writestr(filename, payload)
        return hashlib.sha256(path.read_bytes()).hexdigest()

    checksum = pack(name)
    verify(path, checksum, sha.upper())
    with pytest.raises(ValueError, match="ZIP digest"):
        verify(path, sha, sha)
    with pytest.raises(ValueError, match="Installer digest"):
        verify(path, checksum, checksum)
    for names in ((), ("setup.exe",), (name, "extra"), ("../" + name,)):
        with pytest.raises(ValueError, match="Expected only"):
            verify(path, pack(*names), sha)


def test_rate_limit_is_not_a_runner_verdict(monkeypatch):
    from urllib.error import HTTPError
    import urllib.request
    import pytest

    def reject(url, timeout):
        raise HTTPError(url, 403, "Forbidden", headers, None)

    headers = {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "1800000000"}
    monkeypatch.setattr(urllib.request, "urlopen", reject)
    with pytest.raises(OSError, match="API rate limit.*2027-01-15"):
        monitor["get"](monitor["API"])
    headers.clear()
    with pytest.raises(HTTPError):
        monitor["get"](monitor["API"])
