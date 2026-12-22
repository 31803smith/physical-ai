"""lampos-wave-watch.py: who the grant admits, each lamp's state, and the stop line."""
import base64
import json
from pathlib import Path
import runpy
import unittest

HERE = Path(__file__).resolve().parent
W = runpy.run_path(str(HERE / "lampos-wave-watch.py"))
ENVELOPE = "873c7c153cb69b15718054f157767f1f41c59c1bc40d12eb65ea9d0c85bdd74b"
SINCE, NOW = 1_800_000_000, 1_800_003_600
WAVE = {"audience": "stable", "sequence": 23970, "revision": 2, "share_bps": 1000, "gate_ids": [],
        "github_envelope_sha256": ENVELOPE, "not_before": SINCE}
HOSTS = [f"lamp-{n:04x}" for n in range(400)]
INSIDE = [h for h in HOSTS if W["admits"](WAVE, h)]
OUTSIDE = [h for h in HOSTS if not W["admits"](WAVE, h)]


def row(host, build="21233+0fc31b4", stage=None, at=None, online=True):
    return {"host": host, "build": build, "stage": stage, "at": at, "online": online}


class Watch(unittest.TestCase):
    def listing(self, rows, grant=WAVE, hosts=None):
        return W["watch"](rows, grant, 23970, 21233, hosts, now=NOW)

    def test_the_share_admits_about_a_tenth_by_the_updaters_own_rule(self):
        members = W["MEMBERS"]["member"]
        self.assertEqual(INSIDE, [h for h in HOSTS if members(h, ENVELOPE, 1000)])
        self.assertTrue(20 <= len(INSIDE) <= 60, len(INSIDE))

    def test_each_admitted_lamp_has_one_state_and_a_quiet_wave_goes(self):
        a, b, c, d, e = INSIDE[:5]
        rows = [row(a, "23970+d24d983", "done", SINCE + 60), row(b, stage="self-switched", at=SINCE + 30),
                row(c, stage="refused", at=SINCE + 90), row(d), row(e, "22896+aaaaaaa"), row(OUTSIDE[0])]
        lines = self.listing(rows)
        self.assertIn(f"{a}  on 23970  done at", "\n".join(lines))
        self.assertIn(f"{b}  moving  self-switched at", "\n".join(lines))
        self.assertIn(f"{c}  held  refused at", "\n".join(lines))
        self.assertIn(f"{d}  still on 21233  no stage", lines)
        self.assertIn(f"{e}  other build  running 22896+aaaaaaa", lines)
        self.assertFalse(any(line.startswith(OUTSIDE[0]) for line in lines))
        self.assertEqual(lines[-2], "5 admitted of 6 listed: 1 on 23970, 1 moving, 1 held, 1 still on 21233, "
                                    "1 other build")
        self.assertTrue(lines[-1].startswith("GO:"))

    def test_a_failure_or_a_put_back_after_the_grant_stops_the_wave(self):
        for stage in ("failed", "rolled-back", "self-put-back"):
            lines = self.listing([row(INSIDE[0], stage=stage, at=SINCE + 5), row(INSIDE[1])])
            self.assertTrue(lines[-1].startswith("STOP: pause the wave with share 0"), stage)
            self.assertIn(INSIDE[0], lines[-1])

    def test_a_failure_from_before_the_grant_is_history_not_a_stop(self):
        lines = self.listing([row(INSIDE[0], stage="rolled-back", at=SINCE - 86400)])
        self.assertIn(f"{INSIDE[0]}  still on 21233  rolled-back at", "\n".join(lines))
        self.assertTrue(lines[-1].startswith("GO:"))

    def test_a_lamp_outside_the_grant_that_moves_stops_the_wave(self):
        for moved in (row(OUTSIDE[0], "23970+d24d983", "done", SINCE + 9),
                      row(OUTSIDE[0], stage="started", at=SINCE + 9)):
            lines = self.listing([moved])
            self.assertIn("outside the grant yet moving: " + OUTSIDE[0], lines[-1])
        # Its updater's self-switch from before the grant is no move under it.
        self.assertTrue(self.listing([row(OUTSIDE[0], stage="self-switched", at=SINCE - 5)])[-1].startswith("GO:"))

    def test_a_long_move_is_named_and_a_listed_lamp_with_no_report_is_counted(self):
        lines = self.listing([row(INSIDE[0], stage="self-switched", at=NOW - 47 * 60, online=False)],
                             hosts=[INSIDE[1]])
        self.assertIn("no end for 47 min, offline", "\n".join(lines))
        self.assertIn(f"{INSIDE[1]}  not reported", lines)
        self.assertTrue(lines[-1].startswith("GO:"))

    def test_a_gate_admits_its_ids_only_and_all_admits_every_lamp(self):
        gate = dict(WAVE, audience="gate", share_bps=10000, gate_ids=[W["ROLLOUT"]["gate_id"]("lamp-0007")])
        self.assertTrue(W["admits"](gate, "lamp-0007"))
        self.assertFalse(W["admits"](gate, "lamp-0008"))
        lines = W["watch"]([row("lamp-0c4e", "23970"), row("lamp-75c9")], None, 23970, 21233, now=NOW)
        self.assertEqual(lines[-2], "2 admitted of 2 listed: 1 on 23970, 1 still on 21233")

    def test_no_report_from_any_admitted_lamp_is_no_data_not_go(self):
        self.assertTrue(self.listing([], hosts=INSIDE[:2])[-1].startswith("NO DATA:"))
        lines = self.listing([row(INSIDE[0])], hosts=INSIDE[:2])
        self.assertEqual(lines[-1], "GO: no admitted lamp failed, and no lamp outside the grant moved "
                                    "(1 admitted not reported).")

    def test_a_lamp_already_on_n_before_the_grant_is_history_not_a_leak(self):
        # The reviewers' case (#12280): step 1's guest, outside step 2's share, on N by its gate grant.
        lines = self.listing([row(OUTSIDE[0], "23970+d24d983", "done", SINCE - 600), row(INSIDE[0])])
        self.assertEqual(lines[-2], "1 admitted of 2 listed: 1 still on 21233; 1 outside the grant on 23970 before it")
        self.assertTrue(lines[-1].startswith("GO:"))

    def test_an_excepted_lamp_is_not_judged_even_when_it_moves_after_the_grant(self):
        rows = [row(OUTSIDE[0], "23990+aaaaaaa", "done", SINCE + 60), row(INSIDE[0], stage="failed", at=SINCE + 60)]
        lines = W["watch"](rows, WAVE, 23970, 21233, now=NOW, excepted={OUTSIDE[0], INSIDE[0]})
        self.assertEqual(lines[-2], "0 admitted of 2 listed: none; 2 excepted")
        self.assertFalse(lines[-1].startswith("STOP"))

    def test_since_dates_the_moves_when_there_is_no_grant(self):
        rows = [row("lamp-0c4e", stage="rolled-back", at=SINCE - 86400), row("lamp-75c9", "23970", "done", SINCE + 5)]
        lines = W["watch"](rows, None, 23970, 21233, now=NOW, since=SINCE)
        self.assertTrue(lines[-1].startswith("GO:"), lines)
        self.assertTrue(W["watch"](rows, None, 23970, 21233, now=NOW, since=0)[-1].startswith("STOP"))
        with self.assertRaises(SystemExit):
            W["main"](["--to", "23970", "--from", "21233", "--reports", "x", "--all"])

    def test_a_watch_keeps_going_past_a_bad_turn(self):
        import contextlib, io, tempfile
        glob = W["main"].__globals__
        turns = []

        class Clock:
            strftime, localtime = staticmethod(lambda *a: "t"), staticmethod(lambda *a: None)

            @staticmethod
            def sleep(_):
                turns.append(1)
                if len(turns) == 2:
                    raise KeyboardInterrupt

            @staticmethod
            def time():
                return NOW

        with tempfile.NamedTemporaryFile("w", suffix=".jsonl") as bad:
            bad.write("{not json\n")
            bad.flush()
            saved, glob["time"] = glob["time"], Clock
            out = io.StringIO()
            try:
                with contextlib.redirect_stdout(out), self.assertRaises(KeyboardInterrupt):
                    W["main"](["--to", "23970", "--from", "21233", "--reports", bad.name, "--all", "--since", "1",
                               "--every", "900"])
            finally:
                glob["time"] = saved
        self.assertEqual(out.getvalue().count("NO LISTING this turn (JSONDecodeError"), 2)

    def test_a_guest_is_read_from_its_own_update_status(self):
        def status(now, running=21233, outcome=None, at_ms=None, round_ms=None):
            message = {"running": {"sequence": running, "commit": "0fc31b4f2a9e"}, "now": now}
            if outcome:
                message["last"] = {"outcome": outcome, "sequence": 23970, "at_unix_ms": at_ms}
            if round_ms:
                message["round"] = {"started_at_unix_ms": round_ms, "step_started_at_unix_ms": round_ms,
                                    "target": {"sequence": 23970, "commit": "d24d983"}}
            return json.dumps(message)
        read = W["from_status"]
        self.assertEqual(read("lamp-0007", status("idle")),
                         {"host": "lamp-0007", "build": "21233+0fc31b4", "stage": None, "at": None, "online": True})
        # A round past checking is a move begun; switched is told as done; an unchanged round as not-switched.
        self.assertEqual(read("lamp-0007", status("fetching", round_ms=(SINCE + 60) * 1000))["stage"], "started")
        row = read("lamp-0007", status("idle", 23970, "switched", (SINCE + 900) * 1000))
        self.assertEqual((row["build"], row["stage"], row["at"]), ("23970+0fc31b4", "done", SINCE + 900))
        self.assertEqual(read("lamp-0007", status("idle", outcome="up-to-date", at_ms=1000))["stage"], "not-switched")
        self.assertEqual(read("lamp-0007", status("idle", outcome="self-put-back", at_ms=1000))["stage"], "self-put-back")
        # A tap's output: lines before the newest message are passed over.
        tap = "listening on update/status\n" + status("idle") + "\n" + status("idle", 23970, "held", 5000)
        self.assertEqual(read("lamp-0007", tap)["stage"], "done")
        with self.assertRaises(ValueError):
            read("lamp-0007", "no message here")
        # Through main: the gated guest under its gate grant, on N, says GO.
        import contextlib, io, tempfile
        gate = dict(WAVE, audience="gate", share_bps=10000, gate_ids=[W["ROLLOUT"]["gate_id"]("lamp-0007")])
        with tempfile.TemporaryDirectory() as tmp:
            grant, guest = Path(tmp, "grant.json"), Path(tmp, "guest.txt")
            grant.write_text(json.dumps({"authorization": base64.b64encode(json.dumps(gate).encode()).decode()}))
            guest.write_text(status("idle", 23970, "switched", (SINCE + 900) * 1000))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                W["main"](["--to", "23970", "--from", "21233", "--grant", str(grant), "--status", f"lamp-0007={guest}"])
        self.assertIn("lamp-0007  on 23970  done at", out.getvalue())
        self.assertIn("GO:", out.getvalue().splitlines()[-1])

    def test_a_lamp_reported_twice_is_refused(self):
        with self.assertRaises(ValueError):
            self.listing([row(INSIDE[0]), row(INSIDE[0])])


if __name__ == "__main__":
    unittest.main()
