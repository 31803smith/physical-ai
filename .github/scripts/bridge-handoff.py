"""The bridge gate's CI half: when Bench can start, and the handoff's line.

`os/docs/joining.md`, "The bridge gate": a train that changes the updater or
a unit file waits for Bench M2 (b)'s stock 21233 start on the train's own
build before its merge handoff.

    bridge-handoff.py ready --pr N
        `bridge build: ready <run id> <artifact>` once the train's ARM64 run
        has uploaded the binaries of the train's head (its release job; the
        test shards may still be running), or `bridge build: not yet: <why>`.
    bridge-handoff.py line --pr N
        The handoff's line: `Bridge gate: not needed`, or `Bridge gate: PASS
        <link>` from Bench's newest marked verdict at the train's head, on a
        build of that head. Anything else prints `Bridge gate: waiting: <why>`
        and exits 1: the handoff is not posted.

Which files need the gate is `bridge-gate.py`'s rule, read from the pull
request's own file list (both sides of a rename), so no checkout is needed.
GitHub is read with `gh api`.
"""
import argparse
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

REPO = "autonomous-ai/physical-ai"
WORKFLOW = ".github/workflows/lampos-arm64.yml"
# Bench's verdicts carry its harness marker: an unmarked line could come from
# anyone and is not counted (verdicts carry the marker, as READ-OK does).
BENCH_MARKER = re.compile(r"<!-- harness-tab:\S+ assignee:dee/bench-m2(?:-b)? -->")
# The word and the head's sha, then anything: a FAIL counts whatever reason
# follows it on the line. A PASS takes its build from ` build N` right after.
VERDICT = re.compile(r"^BRIDGE (PASS|FAIL) ([0-9a-f]{40})\b(.*)$")
BUILD = re.compile(r"^ build (\d+)\b")

_gate_path = pathlib.Path(__file__).with_name("bridge-gate.py")
_spec = importlib.util.spec_from_file_location("bridge_gate", _gate_path)
bridge_gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bridge_gate)


def gh_obj(path):
    """One GitHub API object."""
    out = subprocess.run(["gh", "api", path], check=True, capture_output=True, text=True).stdout
    return json.loads(out)


def gh_list(path, key=None):
    """Every page of a GitHub API list; `key` names the list in an object page."""
    out = subprocess.run(
        ["gh", "api", "--paginate", "--slurp", path],
        check=True, capture_output=True, text=True,
    ).stdout
    items = []
    for page in json.loads(out):
        items.extend(page[key] if key else page)
    return items


def gate_files(files):
    """The pull request's files that need the gate, renames on both sides."""
    paths = set()
    for f in files:
        paths.add(f["filename"])
        if f.get("previous_filename"):
            paths.add(f["previous_filename"])
    return sorted(p for p in paths if bridge_gate.needs_gate(p))


def marked(body):
    return bool(BENCH_MARKER.search(body))


def newest_verdict(comments, head):
    """Bench's newest marked verdict at `head`: (PASS|FAIL, run id, url) or None.

    Newest wins: a FAIL after a PASS at the same head means not passed. A
    verdict at another head (an earlier cut) doesn't count.
    """
    found = None
    for c in sorted(comments, key=lambda c: c["created_at"]):
        body = c.get("body") or ""
        m = VERDICT.match(body.splitlines()[0] if body else "")
        if not m or not marked(body) or m.group(2) != head:
            continue
        build = BUILD.match(m.group(3))
        found = (m.group(1), build.group(1) if build else None, c["html_url"])
    return found


def binaries(head):
    return f"lampos-arm64-{head}"


def ready_build(runs, artifacts_of, head):
    """(run id, artifact) of the newest ARM64 run at `head` with its binaries.

    `artifacts_of(run_id)` lists a run's artifacts. Returns (None, why).
    """
    at_head = [r for r in runs if r["head_sha"] == head and r["path"] == WORKFLOW]
    if not at_head:
        return None, f"no ARM64 run at {head[:10]} yet"
    for run in sorted(at_head, key=lambda r: r["created_at"], reverse=True):
        for a in artifacts_of(run["id"]):
            if a["name"] == binaries(head) and not a["expired"]:
                return (run["id"], a["name"]), None
    return None, f"the ARM64 run at {head[:10]} has not uploaded {binaries(head)} yet"


def handoff_line(files, comments, head, build_ok):
    """(line, ok). `build_ok(run_id)` says whether that run built `head`."""
    if not gate_files(files):
        return "Bridge gate: not needed", True
    verdict = newest_verdict(comments, head)
    if verdict is None:
        return f"Bridge gate: waiting: no marked BRIDGE verdict at {head[:10]}", False
    kind, run_id, url = verdict
    if kind == "FAIL":
        return f"Bridge gate: waiting: BRIDGE FAIL at {head[:10]} ({url})", False
    if not run_id:
        return f"Bridge gate: waiting: the PASS names no build ({url})", False
    if not build_ok(run_id):
        return f"Bridge gate: waiting: build {run_id} is not an ARM64 build of {head[:10]} ({url})", False
    return f"Bridge gate: PASS {url}", True


def _runs(head):
    return gh_list(f"repos/{REPO}/actions/runs?head_sha={head}&per_page=100", "workflow_runs")


def _artifacts(run_id):
    return gh_list(f"repos/{REPO}/actions/runs/{run_id}/artifacts?per_page=100", "artifacts")


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("what", choices=("ready", "line"))
    parser.add_argument("--pr", type=int, required=True)
    args = parser.parse_args(argv)
    head = gh_obj(f"repos/{REPO}/pulls/{args.pr}")["head"]["sha"]
    if args.what == "ready":
        build, why = ready_build(_runs(head), _artifacts, head)
        print(f"bridge build: ready {build[0]} {build[1]}" if build else f"bridge build: not yet: {why}")
        return 0
    files = gh_list(f"repos/{REPO}/pulls/{args.pr}/files?per_page=100")
    comments = gh_list(f"repos/{REPO}/issues/{args.pr}/comments?per_page=100")

    def build_ok(run_id):
        run = gh_obj(f"repos/{REPO}/actions/runs/{run_id}")
        if run.get("head_sha") != head or run.get("path") != WORKFLOW:
            return False
        return any(a["name"] == binaries(head) and not a["expired"] for a in _artifacts(run_id))

    line, ok = handoff_line(files, comments, head, build_ok)
    print(line)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
