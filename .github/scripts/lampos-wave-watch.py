"""Which lamps a wave's grant admits, where each one is, and whether the wave must stop.

Read-only. It joins two things that already exist:

- the grant, as the lamps read it: stable's `lampos-rollout.json` (fetched from the
  public release, or a file). Its share and envelope, or its gate ids, decide each
  lamp exactly as `os/crates/update/src/rollout.rs` does (lampos-rollout-members.py);
- what the lamps already report to the backend: each lamp's running build (its
  ping) and its newest update stage (`pai-cloud`'s update alerts,
  `os/crates/cloud/src/update_alerts.rs`: started, done, failed, refused,
  rolled-back, self-switched, self-confirmed, self-put-back, not-switched). The
  backend's holder exports them as JSON Lines, one lamp a line:

      {"host": "lamp-0c4e", "build": "23970+d24d983", "stage": "done", "at": 1797900000,
       "online": true}

  `build` is the running build as reported (sequence, then `+commit` or not);
  `stage` and `at` (Unix seconds) the newest stage, or null; `online` optional.

  A lamp that reports to no backend (a bench guest) is read from its own `update/status`
  instead: `--status lamp-0007=FILE`, FILE holding that topic's newest message (`lamp-bus tap
  update/status` output; its last JSON line is taken). Its running build, its round in progress
  (`started`) and its last outcome are read as the lamp's alerts tell them (`told_as` in
  `update_alerts.rs`: switched and held are `done`; the outcomes that change nothing are
  `not-switched`).

Each admitted lamp is listed as on N, moving, held, failed, still on the old build,
on another build, or not reported. The last line is the stop line: the wave stops
(share 0, fix forward: the Lead's ruling #12192 c7907123627 under the bar #9961
c7777278678) when an admitted lamp failed or put itself back, or a lamp the grant
does not admit moved; NO DATA when no admitted lamp has reported. Nothing is sent, kept or written; the lamps' names stay on the
machine that runs it.

    python3 -IB .github/scripts/lampos-wave-watch.py --to 23970 --from 21233 \
        --reports fleet.jsonl [--status lamp-0007=FILE] [--grant stable | --grant FILE | --all --since UNIX] \
        [--except lamp-0c4e,...] [--every 900]
"""
import argparse
import base64
import json
from pathlib import Path
import runpy
import sys
import time
import urllib.request

HERE = Path(__file__).resolve().parent
MEMBERS = runpy.run_path(str(HERE / "lampos-rollout-members.py"))
ROLLOUT = runpy.run_path(str(HERE / "lampos-rollout.py"))
STABLE = "https://github.com/autonomous-ai/physical-ai/releases/download/lampos-stable/lampos-rollout.json"

FAILED = {"failed", "rolled-back", "self-put-back"}
MOVING = {"started", "self-switched"}
HELD = {"refused", "not-switched"}
STALLED = 30 * 60   # a move with no end after this long is named, not stopped on


def sequence(build):
    """The build's sequence number, or None: "23970+d24d983" and "23970" are 23970."""
    head = str(build or "").split("+", 1)[0].strip()
    return int(head) if head.isdigit() else None


# `update_alerts.rs`: the outcomes told as a stage by their own names, and those that change nothing.
STAGED = {"switched": "done", "held": "done", "self-switched": "self-switched", "self-confirmed": "self-confirmed",
          "self-put-back": "self-put-back", "refused": "refused", "rolled-back": "rolled-back", "failed": "failed"}
NOT_SWITCHED = {"not-quiet", "unreachable", "would", "up-to-date", "nothing-published"}


def from_status(host, text):
    """A report row from a lamp's own `update/status` (the newest JSON object in `text` with `now`)."""
    message = None
    for line in reversed([line.strip() for line in text.strip().splitlines() if line.strip()] or [text]):
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict) and "now" in value:
            message = value
            break
    if message is None:
        try:
            message = json.loads(text)
        except ValueError:
            raise ValueError(f"{host}: no update/status message") from None
    running, last, round_ = message.get("running"), message.get("last"), message.get("round")
    build = (f"{running['sequence']}+{str(running.get('commit', ''))[:7]}".rstrip("+")
             if isinstance(running, dict) and "sequence" in running else None)
    stage, at = None, None
    if isinstance(last, dict) and last.get("outcome"):
        outcome = last["outcome"]
        stage = STAGED.get(outcome, "not-switched" if outcome in NOT_SWITCHED else None)
        at = int(last.get("at_unix_ms", 0)) // 1000 or None
    if isinstance(round_, dict) and message.get("now") not in (None, "idle", "checking"):
        stage, at = "started", int(round_.get("started_at_unix_ms", 0)) // 1000 or at
    return {"host": host, "build": build, "stage": stage, "at": at, "online": True}


def read_grant(where):
    """The grant's decoded authorization (its signature is the lamps' to check, not this)."""
    raw = urllib.request.urlopen(STABLE, timeout=30).read() if where == "stable" else Path(where).read_bytes()
    return json.loads(base64.b64decode(json.loads(raw)["authorization"], validate=True))


def admits(grant, host):
    """Whether the lamp takes this grant, by `rollout.rs`'s own rule."""
    if grant is None:   # --all: a feed with no grant, such as the dev lamps' list
        return True
    if grant.get("audience") == "gate":
        return ROLLOUT["gate_id"](host) in grant["gate_ids"]
    return MEMBERS["member"](host, grant["github_envelope_sha256"], grant["share_bps"])


def state(row, to, old, since, now):
    """(state, detail) of one lamp from its newest report."""
    if row is None:
        return "not reported", ""
    seq, stage, at = sequence(row.get("build")), row.get("stage"), row.get("at") or 0
    fresh = at >= since
    when = time.strftime("%H:%M", time.localtime(at)) if at else ""
    offline = "" if row.get("online", True) else ", offline"
    if fresh and stage in FAILED:
        return "failed", f"{stage} at {when}, running {row.get('build')}{offline}"
    if seq == to:
        return f"on {to}", f"{stage or 'no stage'}{' at ' + when if when else ''}{offline}"
    if fresh and stage in MOVING:
        late = now - at > STALLED
        return "moving", f"{stage} at {when}{', no end for %d min' % ((now - at) // 60) if late else ''}{offline}"
    if fresh and stage in HELD:
        return "held", f"{stage} at {when}, running {row.get('build')}{offline}"
    if seq == old:
        return f"still on {old}", f"{stage or 'no stage'}{' at ' + when if when else ''}{offline}"
    return "other build", f"running {row.get('build')}{offline}"


def watch(rows, grant, to, old, hosts=None, now=None, since=None, excepted=()):
    """The listing's lines, the stop line last. `since` is when this wave's moves begin (the grant's
    `not_before` unless given): a stage before it is history. `excepted` lamps are moved by another feed
    or grant (the dev feed's lamps, a gate's guest) and are not judged here."""
    now = int(now if now is not None else time.time())
    if since is None:
        since = int(grant.get("not_before", 0)) if grant else 0
    by_host = {}
    for row in rows:
        host = row.get("host", "")
        if host in by_host:
            raise ValueError(f"{host} is reported twice")
        by_host[host] = row
    names = sorted(set(by_host) | set(hosts or ()))
    lines, failed, leaked, counts, earlier, skipped = [], [], [], {}, 0, 0
    for host in names:
        if host in excepted:
            skipped += 1
            continue
        try:
            inside = admits(grant, host)
        except ValueError:
            continue   # not lamp-xxxx: the updater takes no grant there
        row = by_host.get(host)
        if not inside:
            # A lamp the grant doesn't admit must not move under it: a move counts when its newest stage
            # is after `since`. One already on N before (a gate's guest) is history, as an old failure is.
            fresh = row is not None and (row.get("at") or 0) >= since
            if fresh and (sequence(row.get("build")) == to or row.get("stage") in MOVING | FAILED):
                leaked.append(f"{host} ({row.get('stage')}, running {row.get('build')})")
            elif row is not None and sequence(row.get("build")) == to:
                earlier += 1
            continue
        name, detail = state(row, to, old, since, now)
        counts[name] = counts.get(name, 0) + 1
        lines.append(f"{host}  {name}{'  ' + detail if detail else ''}")
        if name == "failed":
            failed.append(f"{host} ({detail})")
    admitted = sum(counts.values())
    order = [f"on {to}", "moving", "held", f"still on {old}", "other build", "failed", "not reported"]
    summary = ", ".join(f"{counts[k]} {k}" for k in order if counts.get(k))
    lines.append(f"{admitted} admitted of {len(names)} listed: {summary or 'none'}"
                 + (f"; {earlier} outside the grant on {to} before it" if earlier else "")
                 + (f"; {skipped} excepted" if skipped else ""))
    if failed or leaked:
        why = "; ".join(filter(None, ["failed: " + ", ".join(failed) if failed else "",
                                      "outside the grant yet moving: " + ", ".join(leaked) if leaked else ""]))
        lines.append(f"STOP: pause the wave with share 0 and fix forward (#12192 c7907123627). {why}")
    elif admitted and counts.get("not reported", 0) == admitted:
        lines.append("NO DATA: no admitted lamp has reported, so nothing can be told. Check the reports' export.")
    else:
        silent = counts.get("not reported", 0)
        lines.append("GO: no admitted lamp failed, and no lamp outside the grant moved"
                     + (f" ({silent} admitted not reported)." if silent else "."))
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--to", type=int, required=True, help="the wave's build, N")
    parser.add_argument("--from", dest="old", type=int, required=True, help="the build the lamps leave, as 21233")
    parser.add_argument("--reports", help="the fleet's reports, JSON Lines; re-read each time")
    parser.add_argument("--status", action="append", default=[], metavar="HOST=FILE",
                        help="a lamp's own update/status (a bench guest that reports to no backend); re-read each time")
    which = parser.add_mutually_exclusive_group(required=True)
    which.add_argument("--grant", help="'stable' (the published grant) or a lampos-rollout.json file")
    which.add_argument("--all", action="store_true", help="no grant: every listed lamp is admitted (the dev feed)")
    parser.add_argument("--hosts", default="", help="comma-separated lamps to list even with no report")
    parser.add_argument("--since", type=int, help="Unix seconds a move counts from; the grant's not_before "
                                                   "unless given; required with --all")
    parser.add_argument("--except", dest="excepted", default="",
                        help="comma-separated lamps another feed or grant moves (the dev lamps, a gate's guest)")
    parser.add_argument("--every", type=int, default=0, help="seconds between listings (900 = 15 min); 0 once")
    args = parser.parse_args(argv)
    if args.all and args.since is None:
        parser.error("--all has no grant to date the wave: give --since")
    if not args.reports and not args.status:
        parser.error("give --reports, --status HOST=FILE, or both")
    statuses = []
    for item in args.status:
        host, _, path = item.partition("=")
        if not path:
            parser.error(f"--status {item!r}: give HOST=FILE")
        statuses.append((host, path))
    hosts = [h for h in args.hosts.split(",") if h]
    excepted = {h for h in args.excepted.split(",") if h}
    while True:
        head = time.strftime("%Y-%m-%d %H:%M:%S %z")
        try:
            grant = None if args.all else read_grant(args.grant)
            rows = ([json.loads(line) for line in Path(args.reports).read_text().splitlines() if line.strip()]
                    if args.reports else [])
            seen = {row.get("host") for row in rows}
            rows += [from_status(host, Path(path).read_text()) for host, path in statuses if host not in seen]
            since = args.since if args.since is not None else int(grant["not_before"])
            if grant:
                head += (f" · grant {grant['audience']} {grant['sequence']} rev {grant['revision']},"
                         f" share {grant['share_bps']}, {len(grant['gate_ids'])} gate ids")
            head += f" · moves from {time.strftime('%Y-%m-%d %H:%M', time.localtime(since))}"
            if excepted:
                head += " · excepted: " + ",".join(sorted(excepted))
            listing = watch(rows, grant, args.to, args.old, hosts, since=since, excepted=excepted)
        except Exception as error:   # noqa: BLE001 - a watch through the night keeps going
            if not args.every:
                raise
            listing = [f"NO LISTING this turn ({type(error).__name__}: {error}); trying again in {args.every} s"]
        print(head)
        print("\n".join(listing), flush=True)
        if not args.every:
            return
        time.sleep(args.every)


if __name__ == "__main__":
    main()
