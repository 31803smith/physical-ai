"""Sign one stable wave grant for the promoted build, on both stable feeds. Never promote.

The grant binds both mirror hashes (updates.md, "Signed product waves"), so it is signed only
once the build is promoted and mirrored: the GitHub `lampos-stable` envelope must be the pinned
build's own bytes, and the CDN one its mirror, the same manifest but for its URLs. A lamp keeps
the first grant it reads for a build and refuses a later one naming other hashes, so a grant
signed before the CDN envelope exists would stop every lamp that read it.
"""
import base64
from datetime import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import runpy
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
G = runpy.run_path(str(HERE / "lampos-gate-grant.py"))
_SPEC = importlib.util.spec_from_file_location("mirror", HERE / "lampos-mirror.py")
M = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(M)
R, S, require, number = G["R"], G["S"], G["require"], G["number"]
REPO, ASSET, MANIFEST = G["REPO"], G["ASSET"], G["MANIFEST"]
STABLE = "lampos-stable"
CDN_FOLDER = M.STABLE
# Any share from 0 (a pause) to 10000 (every lamp), in basis points: the product owner's
# steps are 5%, 30%, 75% and 100% (#12192). The lamp's updater takes the same range.
SHARE = re.compile(r"0|[1-9][0-9]{0,4}")
# Read back from the CDN after a pause while it still serves the old grant (a cache).
CDN_PAUSES = M.CDN_PAUSES
# A stable lamp may be offline for months and still find its move, so the lease is a year (the
# owner, #12192); a pause is a later grant with share 0, which every lamp takes over the one it
# holds.
LONGEST = 365 * 24 * 3600
# A gate grant on the stable feed moves only the lamps it lists, at share 10000, to rehearse
# a wave on one guest by its own rounds (#12192): it lasts a gate's window, never a wave's.
GATE_LONGEST = 6 * 3600


def gh(*args):
    return G["gh"](*args)


def api(path):
    return json.loads(gh("api", f"repos/{REPO}/{path}"))


def download(tag, name):
    return gh("release", "download", tag, "--repo", REPO, "--pattern", name, "--output", "-")


def rename(asset, name):
    gh("api", "-X", "PATCH", f"repos/{REPO}/releases/assets/{asset}", "-f", f"name={name}")


def kept(sequence, revision):
    return f"lampos-rollout-{sequence}-r{revision}.json"


def cdn_read(path, work):
    """The CDN's copy of `path`, or None when it has none."""
    local = Path(work, "cdn-read")
    try:
        M.fetch(M.cdn_url(path), local, R["LIMIT"] if path.endswith(ASSET) else M.MOST_ENVELOPE)
    except M.Refused:
        return None
    return local.read_bytes()


def envelopes(seq, inputs, public, work):
    """The verified GitHub stable envelope (the pinned build's bytes) and its CDN mirror: their
    hashes and the updater level the build asks."""
    github = download(STABLE, MANIFEST)
    require(hashlib.sha256(github).hexdigest() == inputs["github_envelope_sha256"],
            "the GitHub stable envelope is not the given one")
    require(download(f"lampos-lamp-voice-{seq}", MANIFEST) == github,
            "GitHub stable is not the pinned build's own envelope")
    m = S["verified"](json.loads(github), public)
    require(m["sequence"] == seq and m["files_url"] in M.release_urls(seq)
            and m["min_updater"] in (18, 19, 20) and m["rollout_bps"] == 1000
            and any(f["name"] == "lamp-update" for f in m["files"]), "wrong signed build policy")
    cdn = cdn_read(f"{CDN_FOLDER}/{MANIFEST}", work)
    require(cdn is not None, "the CDN has no stable envelope: mirror the promotion first")
    require(hashlib.sha256(cdn).hexdigest() == inputs["cdn_envelope_sha256"],
            "the CDN stable envelope is not the given one")
    c = S["verified"](json.loads(cdn), public)
    raw = lambda envelope: base64.b64decode(json.loads(envelope)["manifest"])
    require(c["files_url"] == f"{M.CDN}/{CDN_FOLDER}/{seq}/files/"
            and M.without_urls(raw(cdn)) == M.without_urls(raw(github)),
            "the CDN envelope is not this build's mirror")
    return hashlib.sha256(github).hexdigest(), hashlib.sha256(cdn).hexdigest(), m["min_updater"]


def live(public, work):
    """The grants both feeds serve now, verified, and every revision kept on GitHub."""
    release = api(f"releases/tags/{STABLE}")
    names = {a["name"]: a["id"] for a in release["assets"]}
    github = download(STABLE, ASSET) if ASSET in names else None
    cdn = cdn_read(f"{CDN_FOLDER}/{ASSET}", work)
    require(github is None or cdn is None or github == cdn,
            "the two feeds serve different grants: inspect both before any grant")
    held = github or cdn
    return (G["verified_grant"](held, public) if held else None), held, names


def plan(inputs, start, now, public, work):
    seq = number(inputs["sequence"])
    require(seq > 21525, "21525 and earlier builds are closed")
    require(isinstance(inputs["share_bps"], str) and SHARE.fullmatch(inputs["share_bps"])
            and int(inputs["share_bps"]) <= 10000, "share is 0 (pause) to 10000 basis points")
    share = int(inputs["share_bps"])
    end = number(inputs["expires_at"])
    require(start <= now < end <= start + LONGEST, "expired or oversized stable lease")
    gate_ids = [g for g in inputs.get("gate_ids", "").split(",") if g]
    if gate_ids:
        require(share == 10000, "a gate grant on the stable feed is share 10000")
        require(end <= start + GATE_LONGEST, "oversized gate lease")
    github, cdn, level = envelopes(seq, inputs, public, work)
    grant, _, names = live(public, work)
    # A build that asks updater 18 and already has a stable wave can still be paused, cut,
    # kept, or resumed after a pause; only a first wave (or a gate) needs a build that asks 19
    # or 20. A build that carries a hardware part's files asks 20: lamp-update refuses one below.
    held = grant if grant and grant["sequence"] == seq and grant["audience"] == "stable" else None
    require(level in (19, 20) or share == 0 or bool(held),
            "wrong signed build policy: a first grant needs updater 19 or 20")
    revision = 1
    if grant:
        require(grant["channel"] == "lamp-voice" and grant["audience"] in ("stable", "gate"),
                "the live grant is not a stable or gate grant")
        require(grant["sequence"] <= seq, "the live grant is for a newer build")
        if grant["sequence"] == seq:
            # A lamp holding this build's grant refuses one with other hashes or an older revision.
            require(grant["github_envelope_sha256"] == github and grant["cdn_envelope_sha256"] == cdn,
                    "the live grant binds other envelopes")
            # A gate comes before the build's wave, never after it: a later gate grant would
            # take the wave's admission from every lamp it does not list, mid-switch too. A
            # later gate grant keeps every lamp the live one lists.
            if gate_ids:
                require(grant["audience"] == "gate", "a gate grant never follows this build's stable grant")
                require(set(grant["gate_ids"]) <= set(gate_ids), "a later gate grant keeps every lamp")
            elif grant["audience"] == "gate":
                # Nothing here can see the guest: a guest still between its rounds' checks
                # when the wave opens falls under the wave's share like any lamp.
                print(f"> **Follows build {seq}'s gate grant.** Open the wave only once every "
                      "gated lamp has switched: its `update/status` names this build as "
                      "installed.\n")
            revision = grant["revision"] + 1
    revision = max([revision] + [int(n.rsplit("-r", 1)[1][:-5]) + 1 for n in names
                                 if n.startswith(f"lampos-rollout-{seq}-r")])
    fields = dict(channel="lamp-voice", sequence=seq, github_envelope_sha256=github,
                  cdn_envelope_sha256=cdn, revision=revision,
                  audience="gate" if gate_ids else "stable", share_bps=share,
                  gate_ids=gate_ids, not_before=start, expires_at=end)
    R["payload"](**fields)
    return fields


def publish_github(fields, grant, held, names):
    """Beside the live grant, the live one renamed aside (kept), the new one into its name."""
    seq, revision = fields["sequence"], fields["revision"]
    # The kept name exists only until the rename below. If the run dies in between, it stays,
    # and the next plan counts it and takes the revision after it: the safe side. Keep it.
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp, kept(seq, revision))
        path.write_bytes(grant)
        gh("release", "upload", STABLE, str(path), "--repo", REPO)
    require(download(STABLE, path.name) == grant, "uploaded grant differs")
    assets = {a["name"]: a["id"] for a in api(f"releases/tags/{STABLE}")["assets"]}
    if ASSET in assets:
        old = json.loads(base64.b64decode(json.loads(held)["authorization"]))
        rename(assets[ASSET], kept(old["sequence"], old["revision"]))
    rename(assets[path.name], ASSET)
    require(download(STABLE, ASSET) == grant, "uploaded grant differs")


def publish_cdn(fields, grant, store, work):
    """Each revision once at its own name for good, then the head beside the envelope."""
    local = Path(work, "grant")
    local.write_bytes(grant)
    store.put_immutable(local, f"{CDN_FOLDER}/{kept(fields['sequence'], fields['revision'])}", Path(work))
    store.upload(local, f"{CDN_FOLDER}/{ASSET}", M.MUTABLE_CACHE, clobber=True)
    for pause in (*CDN_PAUSES, None):
        if cdn_read(f"{CDN_FOLDER}/{ASSET}", work) == grant:
            return
        if pause is not None:
            time.sleep(pause)
    raise M.Refused("the CDN does not serve the new grant")


def main(mode):
    env = os.environ
    key = env.pop("LAMPOS_UPDATE_KEY", "")
    require(mode in ("preview", "publish") and env["GITHUB_EVENT_NAME"] == "workflow_dispatch"
            and env["GITHUB_REPOSITORY"] == REPO and env["GITHUB_REF"] == "refs/heads/main"
            and env["GITHUB_RUN_ATTEMPT"] == "1", "wrong dispatch context")
    run = number(env["GITHUB_RUN_ID"])
    start = datetime.fromisoformat(api(f"actions/runs/{run}")["created_at"].replace("Z", "+00:00"))
    public = S["TRUST_FILE"].read_bytes()
    inputs = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_bytes())["inputs"]
    with tempfile.TemporaryDirectory() as work:
        fields = plan(inputs, int(start.timestamp()), int(time.time()), public, work)
        print(f"### {STABLE}: build {fields['sequence']}, revision {fields['revision']}, "
              f"{fields['audience']}, share {fields['share_bps']}\n\n```json")
        print(json.dumps(fields, indent=2), "\n```")
        if mode == "publish":
            require(env["LAMPOS_UPDATE_PUBLISH"] == "on" and env.get("LAMPOS_CDN_MIRROR") == "on"
                    and key, "signing or the CDN mirror is off")
            grant = G["signed_grant"](fields, public, key)
            _, held, names = live(public, work)
            require(int(time.time()) < fields["expires_at"], "expired before upload")
            publish_github(fields, grant, held, names)
            publish_cdn(fields, grant, M.Store(env.get("LAMPOS_MIRROR_BUCKET")), work)
            print("Verified grant SHA-256", hashlib.sha256(grant).hexdigest())


if __name__ == "__main__":
    main(sys.argv[1])
