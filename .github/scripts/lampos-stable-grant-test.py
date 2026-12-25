"""Exercise the stable grant without GitHub, the CDN, its bucket or a persistent key."""
import base64
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("stable_grant", Path(__file__).with_name("lampos-stable-grant.py"))
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)
CDN = f"{P.M.CDN}/{P.CDN_FOLDER}/"


def keypair():
    der = subprocess.check_output(["openssl", "genpkey", "-algorithm", "Ed25519", "-outform", "DER"])
    public = subprocess.check_output(["openssl", "pkey", "-inform", "DER", "-pubout",
                                      "-outform", "DER"], input=der)[-32:]
    return base64.b64encode(der).decode(), public


class Store:
    """The bucket: every write lands on the fake CDN at once."""

    def __init__(self, test):
        self.test = test

    def put_immutable(self, local, path, work):
        self.test.assertNotIn(path, self.test.bucket, "never rewritten")
        self.upload(local, path, P.M.IMMUTABLE_CACHE, clobber=False)

    def upload(self, local, path, cache, clobber):
        self.test.assertTrue(path.startswith("lampos/stable/"))
        self.test.assertEqual(cache == P.M.MUTABLE_CACHE, path.endswith("/" + P.ASSET))
        self.test.bucket[path] = Path(local).read_bytes()


class Stable(unittest.TestCase):
    def setUp(self):
        self.key, self.public = keypair()
        self.seq = 90001
        self.tag = f"lampos-lamp-voice-{self.seq}"
        self.manifest = dict(channel="lamp-voice", sequence=self.seq, commit="a" * 40,
                             files_url=f"https://github.com/{P.REPO}/releases/download/{self.tag}/",
                             min_updater=20, rollout_bps=1000, files=[{"name": "lamp-update"}],
                             units=[{}], settings=[{}])
        self.github_envelope = self.seal(self.manifest)
        self.cdn_envelope = self.seal(dict(self.manifest, files_url=f"{CDN}{self.seq}/files/"))
        self.pinned = self.github_envelope
        self.assets = [dict(name=P.MANIFEST, id=1, body=self.github_envelope)]
        self.bucket = {f"lampos/stable/{P.MANIFEST}": self.cdn_envelope}
        self.renames = []
        self.now = 1000
        self.inputs = dict(sequence=str(self.seq), share_bps="1000", expires_at="5000",
                           github_envelope_sha256=hashlib.sha256(self.github_envelope).hexdigest(),
                           cdn_envelope_sha256=hashlib.sha256(self.cdn_envelope).hexdigest())

    def seal(self, manifest):
        raw = json.dumps(manifest).encode()
        return P.R["encoded"](dict(format="lampos-update/1",
            key=hashlib.sha256(self.public).hexdigest()[:16], manifest=base64.b64encode(raw).decode(),
            signature=base64.b64encode(P.G["sign"](self.key, self.public, raw)).decode()))

    def github(self, *args):
        self.assertNotIn("LAMPOS_UPDATE_KEY", os.environ)
        if args[:3] == ("api", "-X", "PATCH"):
            asset, name = int(args[3].rsplit("/", 1)[1]), args[5].removeprefix("name=")
            self.assertNotIn(name, [a["name"] for a in self.assets])
            next(a for a in self.assets if a["id"] == asset)["name"] = name
            self.renames.append(name)
            return b"{}"
        if args[0] == "api":
            path = args[1].removeprefix(f"repos/{P.REPO}/")
            if path == "actions/runs/7":
                return json.dumps(dict(created_at="1970-01-01T00:15:00Z")).encode()
            self.assertEqual(path, f"releases/tags/{P.STABLE}")
            return json.dumps(dict(assets=[dict(name=a["name"], id=a["id"]) for a in self.assets])).encode()
        self.assertEqual(args[0], "release")
        if args[1] == "upload":
            self.assertEqual((args[2], args[4:]), (P.STABLE, ("--repo", P.REPO)))
            name = Path(args[3]).name
            self.assertNotIn(name, [a["name"] for a in self.assets], "never --clobber")
            self.assets.append(dict(name=name, id=100 + len(self.assets), body=Path(args[3]).read_bytes()))
            return b""
        if args[2] == self.tag:
            return self.pinned
        self.assertEqual(args[2], P.STABLE)
        found = [a["body"] for a in self.assets if a["name"] == args[6]]
        if not found:
            raise subprocess.CalledProcessError(1, "gh")
        return found[0]

    def cdn(self, url, path, most, sleep=None):
        name = url.removeprefix(P.M.CDN + "/")
        if name not in self.bucket:
            raise P.M.Refused("download failed: HTTPError")
        Path(path).write_bytes(self.bucket[name])

    def dispatch(self, mode="publish", **changes):
        env = dict(GITHUB_EVENT_NAME="workflow_dispatch", GITHUB_REPOSITORY=P.REPO,
                   GITHUB_REF="refs/heads/main", GITHUB_RUN_ATTEMPT="1", GITHUB_RUN_ID="7",
                   LAMPOS_UPDATE_PUBLISH="on", LAMPOS_CDN_MIRROR="on", LAMPOS_UPDATE_KEY=self.key,
                   LAMPOS_MIRROR_BUCKET="test-bucket")
        env.update(changes)
        with tempfile.TemporaryDirectory() as tmp:
            event = Path(tmp, "event")
            event.write_text(json.dumps({"inputs": self.inputs}))
            env["GITHUB_EVENT_PATH"] = str(event)
            trust = Path(tmp, "key.pub")
            trust.write_bytes(base64.b64encode(self.public))
            with patch.dict(P.S, TRUST_FILE=trust), patch.dict(os.environ, env), \
                    patch.object(P, "gh", self.github), patch.object(P.M, "fetch", self.cdn), \
                    patch.object(P.M, "Store", lambda bucket: Store(self)), \
                    patch.object(P.time, "time", return_value=self.now), \
                    patch.object(P.time, "sleep"), patch("builtins.print") as self.said:
                P.main(mode)

    def served(self):
        github = next(a["body"] for a in self.assets if a["name"] == P.ASSET)
        self.assertEqual(github, self.bucket[f"lampos/stable/{P.ASSET}"], "both feeds serve one grant")
        return P.G["verified_grant"](github, base64.b64encode(self.public))

    def refused(self, why, **changes):
        before = (json.dumps(self.assets, default=str), dict(self.bucket))
        with self.assertRaisesRegex(ValueError, why):
            self.dispatch(**changes)
        self.assertEqual((json.dumps(self.assets, default=str), self.bucket), before, "nothing written")

    def test_a_first_grant_binds_both_mirrors_and_goes_to_both_feeds(self):
        self.dispatch()
        grant = self.served()
        self.assertEqual(grant, dict(channel="lamp-voice", sequence=self.seq, revision=1,
                                     github_envelope_sha256=self.inputs["github_envelope_sha256"],
                                     cdn_envelope_sha256=self.inputs["cdn_envelope_sha256"],
                                     audience="stable", share_bps=1000, gate_ids=[],
                                     not_before=900, expires_at=5000))
        self.assertIn(f"lampos/stable/lampos-rollout-{self.seq}-r1.json", self.bucket)

    def test_a_pause_takes_the_next_revision_and_keeps_the_last_aside(self):
        self.dispatch()
        first = self.served()
        self.inputs["share_bps"] = "0"
        self.dispatch()
        grant = self.served()
        self.assertEqual((grant["revision"], grant["share_bps"]), (2, 0))
        self.assertEqual(self.renames[-2:], [f"lampos-rollout-{self.seq}-r1.json", P.ASSET])
        kept = next(a["body"] for a in self.assets if a["name"] == f"lampos-rollout-{self.seq}-r1.json")
        self.assertEqual(P.G["verified_grant"](kept, base64.b64encode(self.public)), first)
        self.assertEqual(sorted(k for k in self.bucket if "rollout-" in k),
                         [f"lampos/stable/lampos-rollout-{self.seq}-r{n}.json" for n in (1, 2)])

    def test_a_first_wave_names_no_gate(self):
        self.dispatch()
        self.assertNotIn("gated lamp", " ".join(map(str, self.said.call_args_list)))

    def test_a_preview_writes_nothing(self):
        before = (len(self.assets), dict(self.bucket))
        self.dispatch("preview")
        self.assertEqual((len(self.assets), self.bucket), before)

    def test_the_cdn_must_hold_this_builds_mirror_first(self):
        del self.bucket[f"lampos/stable/{P.MANIFEST}"]
        self.refused("mirror the promotion first")

    def test_given_digests_must_be_the_served_envelopes(self):
        self.inputs["cdn_envelope_sha256"] = "0" * 64
        self.refused("CDN stable envelope is not the given one")
        self.setUp()
        self.inputs["github_envelope_sha256"] = "0" * 64
        self.refused("GitHub stable envelope is not the given one")

    def test_the_cdn_envelope_must_be_the_same_build(self):
        self.bucket[f"lampos/stable/{P.MANIFEST}"] = other = self.seal(
            dict(self.manifest, files_url=f"{CDN}{self.seq}/files/", commit="b" * 40))
        self.inputs["cdn_envelope_sha256"] = hashlib.sha256(other).hexdigest()
        self.refused("not this build's mirror")

    def test_github_stable_must_be_the_pinned_builds_bytes(self):
        self.pinned = self.seal(dict(self.manifest, units=[{}, {}]))
        self.refused("not the pinned build's own envelope")

    def test_share_and_lease_are_bounded(self):
        for bad in ("10001", "-1", "0500", "5%", "500.0", "", " 500"):
            self.inputs["share_bps"] = bad
            self.refused("share is 0")
        self.inputs.update(share_bps="10000", expires_at=str(900 + P.LONGEST + 1))
        self.refused("oversized stable lease")

    def test_the_steps_5_30_75_100_are_each_a_wave(self):
        # The product owner's steps (#12192), each a later revision over the last.
        for revision, share in enumerate((500, 3000, 7500, 10000), 1):
            self.inputs["share_bps"] = str(share)
            self.dispatch()
            self.assertEqual((self.served()["share_bps"], self.served()["revision"]), (share, revision))

    def test_a_stable_lease_may_last_a_year(self):
        self.assertEqual(P.LONGEST, 365 * 24 * 3600)
        self.inputs.update(share_bps="10000", expires_at=str(900 + P.LONGEST))
        self.dispatch()
        self.assertEqual(self.served()["expires_at"], 900 + 365 * 24 * 3600)

    def test_a_grant_never_goes_back_or_changes_a_builds_hashes(self):
        self.dispatch()
        self.assets = [a for a in self.assets if a["name"] != f"lampos-rollout-{self.seq}-r1.json"]
        live = next(a for a in self.assets if a["name"] == P.ASSET)
        fields = dict(json.loads(base64.b64decode(json.loads(live["body"])["authorization"])),
                      cdn_envelope_sha256="c" * 64)
        live["body"] = self.bucket[f"lampos/stable/{P.ASSET}"] = P.G["signed_grant"](
            fields, base64.b64encode(self.public), self.key)
        self.refused("binds other envelopes")
        fields.update(sequence=self.seq + 1, cdn_envelope_sha256=self.inputs["cdn_envelope_sha256"])
        live["body"] = self.bucket[f"lampos/stable/{P.ASSET}"] = P.G["signed_grant"](
            fields, base64.b64encode(self.public), self.key)
        self.refused("for a newer build")

    def level(self, level):
        """The same build asking updater `level`, on both feeds."""
        self.manifest["min_updater"] = level
        envelope = self.seal(self.manifest)
        self.github_envelope = self.pinned = self.assets[0]["body"] = envelope
        self.cdn_envelope = self.seal(dict(self.manifest, files_url=f"{CDN}{self.seq}/files/"))
        self.bucket[f"lampos/stable/{P.MANIFEST}"] = self.cdn_envelope
        self.inputs.update(github_envelope_sha256=hashlib.sha256(envelope).hexdigest(),
                           cdn_envelope_sha256=hashlib.sha256(self.cdn_envelope).hexdigest())

    def wave(self, share):
        """A live stable grant for this build at `share`, signed before the level rose."""
        fields = dict(channel="lamp-voice", sequence=self.seq, revision=1,
                      github_envelope_sha256=self.inputs["github_envelope_sha256"],
                      cdn_envelope_sha256=self.inputs["cdn_envelope_sha256"],
                      audience="stable", share_bps=share, gate_ids=[], not_before=800,
                      expires_at=5000)
        body = P.G["signed_grant"](fields, base64.b64encode(self.public), self.key)
        self.assets.append(dict(name=P.ASSET, id=2, body=body))
        self.bucket[f"lampos/stable/{P.ASSET}"] = body

    def test_a_level_18_wave_can_be_paused_cut_kept_and_resumed(self):
        self.held_wave(18)

    def test_a_level_19_wave_can_be_paused_cut_kept_and_resumed(self):
        self.held_wave(19)

    def held_wave(self, level):
        self.level(level)
        self.wave(3000)
        for revision, share in enumerate((3000, 500, 0, 500, 3000), 2):
            self.inputs["share_bps"] = str(share)
            self.dispatch()
            self.assertEqual((self.served()["share_bps"], self.served()["revision"]), (share, revision))

    def test_a_level_18_build_takes_no_first_wave_or_gate_but_can_be_paused(self):
        self.level(18)
        self.refused("a first grant needs updater 19 or 20")
        self.gate()
        self.refused("a first grant needs updater 19 or 20")
        self.inputs.update(gate_ids="", share_bps="0")
        self.dispatch()
        self.assertEqual(self.served()["share_bps"], 0)

    def test_a_level_19_build_with_no_parts_takes_a_first_wave(self):
        self.level(19)
        self.dispatch()
        self.assertEqual((self.served()["share_bps"], self.served()["revision"]),
                         (int(self.inputs["share_bps"]), 1))

    def test_any_other_level_is_refused_even_for_a_pause(self):
        self.level(17)
        self.inputs["share_bps"] = "0"
        self.refused("wrong signed build policy")

    def gate(self):
        ident = hashlib.sha256(b"lampos-rollout/1\0lamp-0007").hexdigest()
        self.inputs.update(gate_ids=ident, share_bps="10000", expires_at="5000")
        return ident

    def test_a_gate_on_the_stable_feed_lists_its_lamps_and_the_wave_follows_it(self):
        ident = self.gate()
        self.dispatch()
        grant = self.served()
        self.assertEqual((grant["audience"], grant["gate_ids"], grant["share_bps"], grant["revision"]),
                         ("gate", [ident], 10000, 1))
        self.inputs.update(gate_ids="", share_bps="1000")
        self.dispatch()
        self.assertIn("gated lamp has switched", " ".join(map(str, self.said.call_args_list)))
        grant = self.served()
        self.assertEqual((grant["audience"], grant["gate_ids"], grant["share_bps"], grant["revision"]),
                         ("stable", [], 1000, 2))

    def test_a_gate_is_all_its_lamps_for_hours_and_never_follows_the_wave(self):
        self.gate()
        self.inputs["share_bps"] = "1000"
        self.refused("is share 10000")
        self.inputs.update(share_bps="10000", expires_at=str(900 + P.GATE_LONGEST + 1))
        self.refused("oversized gate lease")
        self.setUp()
        self.dispatch()
        self.gate()
        self.refused("never follows this build's stable grant")
        self.setUp()
        self.gate()
        self.dispatch()
        self.inputs["gate_ids"] = hashlib.sha256(b"lampos-rollout/1\0lamp-0008").hexdigest()
        self.refused("keeps every lamp")

    def test_the_two_feeds_must_agree_before_a_grant(self):
        self.dispatch()
        self.bucket[f"lampos/stable/{P.ASSET}"] = b"{}"
        self.refused("serve different grants")

    def test_publishing_needs_the_mirror_on(self):
        self.refused("the CDN mirror is off", LAMPOS_CDN_MIRROR="off")


if __name__ == "__main__":
    unittest.main()
