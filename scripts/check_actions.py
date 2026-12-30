"""Read-only public GitHub Actions diagnosis and SignPath input identification."""
from datetime import datetime, timezone
import json
from urllib.error import HTTPError
import re
import sys
import urllib.request

API = "https://api.github.com/repos/stemja1/Super-magnet-na-klientov"
JOBS = {"frontend", "backend", "windows", "windows-fresh", "signing-input"}


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=20) as response:
            return json.load(response)
    except HTTPError as exc:
        headers = exc.headers or {}
        if exc.code != 429 and not (exc.code == 403 and headers.get("X-RateLimit-Remaining") == "0"):
            raise
        reset = headers.get("X-RateLimit-Reset", "")
        hint = ""
        if headers.get("Retry-After"):
            hint = " Retry-After: " + headers["Retry-After"]
        elif reset.isdecimal() and len(reset) <= 10:
            hint = " Reset: " + datetime.fromtimestamp(int(reset), timezone.utc).isoformat()
        raise OSError("API rate limit." + hint) from exc


def assess(sha, run, jobs, artifacts):
    if (run["head_sha"] != sha or run["head_branch"] != "main" or run["event"] != "push"
            or run["path"] != ".github/workflows/ci.yml"):
        return "BLOCKED unexpected source"
    if run["conclusion"] not in (None, "success") or any(
            j["conclusion"] not in (None, "success") for j in jobs):
        return "BLOCKED unsuccessful CI"
    if not jobs and run.get("status") in ("pending", "queued", "waiting", "requested"):
        return "PENDING workflow has no jobs yet: " + run["status"]
    if any(j.get("run_attempt") != run["run_attempt"] for j in jobs):
        return "BLOCKED inconsistent attempts"
    waiting = [j for j in jobs if j["status"] == "queued" and not j.get("runner_id")]
    if waiting:
        return "QUEUED no assigned runner: " + ", ".join(sorted(j["name"] for j in waiting))
    if (run["conclusion"] != "success" or {j["name"] for j in jobs} != JOBS
            or len(jobs) != len(JOBS) or any(j["conclusion"] != "success" for j in jobs)):
        return "BLOCKED incomplete or unsuccessful CI"
    expected = f"unsigned-nsis-{run['id']}-{run['run_attempt']}"
    candidates = [a for a in artifacts if a["name"] == expected]
    if len(candidates) != 1 or candidates[0]["expired"] or not candidates[0]["size_in_bytes"]:
        return "BLOCKED missing, ambiguous or expired artifact"
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", candidates[0].get("digest") or ""):
        return "BLOCKED missing or invalid archive digest"
    return f"REVIEW {expected} artifact-id={candidates[0]['id']}"


def main():
    sha = get(API + "/commits/main")["sha"]
    if not re.fullmatch("[0-9a-f]{40}", sha):
        raise ValueError("Invalid commit")
    runs = get(API + "/actions/workflows/ci.yml/runs?event=push&branch=main&head_sha=" + sha)
    if not runs["workflow_runs"]:
        print("BLOCKED no push run for", sha)
        return 1
    run = runs["workflow_runs"][0]
    base = API + f"/actions/runs/{run['id']}"
    jobs = get(base + "/jobs?per_page=100")["jobs"]
    artifacts = get(base + "/artifacts?per_page=100")["artifacts"] if run["conclusion"] == "success" else []
    print(sha, run["html_url"], run["created_at"])
    for j in jobs:
        print(j["name"], j["labels"], j["runner_name"] or "-", j["conclusion"] or j["status"])
    result = assess(sha, run, jobs, artifacts)
    print(result)
    if result.startswith("QUEUED"):
        try:
            status = get("https://www.githubstatus.com/api/v2/summary.json")
        except (OSError, ValueError) as exc:
            print("Incident details unavailable:", exc)
            return 1
        for incident in status["incidents"]:
            if any(c["name"] == "Actions" for c in incident["components"]):
                print("GitHub incident (check scope):", incident["name"], incident["shortlink"])
    return 0 if result.startswith("REVIEW ") else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(f"GitHub diagnosis unavailable: {exc}")
