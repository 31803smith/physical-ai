"""Tests for bridge-handoff.py: when Bench can start, and the handoff's line."""
import importlib.util
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("bridge_handoff", HERE / "bridge-handoff.py")
H = importlib.util.module_from_spec(spec)
spec.loader.exec_module(H)

HEAD = "1" * 40
OLD = "2" * 40
BENCH = "<!-- harness-tab:e1b2a3381f6644cacd3132c5 assignee:dee/bench-m2-b -->"
OTHER = "<!-- harness-tab:e1b2a3381f6644cacd3132c5 assignee:dee/builder-3 -->"
UPDATER = [{"filename": "os/crates/update/src/round.rs"}]
DOCS = [{"filename": "os/docs/joining.md"}]


def comment(body, at, n=1):
    return {"body": body, "created_at": at, "html_url": f"https://example.invalid/c{n}"}


def run(run_id, head=HEAD, at="2026-12-22T14:00:00Z", path=H.WORKFLOW):
    return {"id": run_id, "head_sha": head, "created_at": at, "path": path}


class Gate(unittest.TestCase):
    def test_not_needed_needs_no_verdict(self):
        self.assertEqual(H.handoff_line(DOCS, [], HEAD, lambda r: False),
                         ("Bridge gate: not needed", True))

    def test_a_rename_out_of_the_updater_needs_it(self):
        files = [{"filename": "os/crates/other/x.rs", "previous_filename": "os/crates/update/src/x.rs"}]
        self.assertEqual(H.gate_files(files), ["os/crates/update/src/x.rs"])

    def test_needed_and_no_verdict_waits(self):
        line, ok = H.handoff_line(UPDATER, [], HEAD, lambda r: True)
        self.assertFalse(ok)
        self.assertTrue(line.startswith("Bridge gate: waiting: no marked BRIDGE verdict"))

    def test_a_marked_pass_on_a_build_of_the_head_passes(self):
        c = [comment(f"BRIDGE PASS {HEAD} build 51081303208\nbridge, ordinary, migrate\n{BENCH}", "2026-12-22T15:00:00Z")]
        self.assertEqual(H.handoff_line(UPDATER, c, HEAD, lambda r: r == "51081303208"),
                         ("Bridge gate: PASS https://example.invalid/c1", True))

    def test_an_unmarked_pass_does_not_count(self):
        for marker in ("", OTHER):
            c = [comment(f"BRIDGE PASS {HEAD} build 5\n{marker}", "2026-12-22T15:00:00Z")]
            self.assertFalse(H.handoff_line(UPDATER, c, HEAD, lambda r: True)[1], marker)

    def test_a_pass_at_an_earlier_cut_does_not_count(self):
        c = [comment(f"BRIDGE PASS {OLD} build 5\n{BENCH}", "2026-12-22T15:00:00Z")]
        self.assertFalse(H.handoff_line(UPDATER, c, HEAD, lambda r: True)[1])

    def test_the_newest_verdict_wins(self):
        c = [comment(f"BRIDGE FAIL {HEAD}: two startup owners for one part\n{BENCH}", "2026-12-22T16:00:00Z", 2),
             comment(f"BRIDGE PASS {HEAD} build 5\n{BENCH}", "2026-12-22T15:00:00Z", 1)]
        line, ok = H.handoff_line(UPDATER, c, HEAD, lambda r: True)
        self.assertFalse(ok)
        self.assertIn("BRIDGE FAIL", line)
        c.append(comment(f"BRIDGE PASS {HEAD} build 6\n{BENCH}", "2026-12-22T17:00:00Z", 3))
        self.assertEqual(H.handoff_line(UPDATER, c, HEAD, lambda r: True),
                         ("Bridge gate: PASS https://example.invalid/c3", True))

    def test_a_fail_counts_whatever_follows_it(self):
        for first in (f"BRIDGE FAIL {HEAD}", f"BRIDGE FAIL {HEAD}: two startup owners for one part",
                      f"BRIDGE FAIL {HEAD} build 6 — checker 3 FAIL"):
            c = [comment(f"BRIDGE PASS {HEAD} build 5\n{BENCH}", "2026-12-22T15:00:00Z", 1),
                 comment(f"{first}\nmigrate: refused\n{BENCH}", "2026-12-22T16:00:00Z", 2)]
            line, ok = H.handoff_line(UPDATER, c, HEAD, lambda r: True)
            self.assertFalse(ok, first)
            self.assertIn("BRIDGE FAIL", line)

    def test_a_pass_reads_its_build_with_text_after_it(self):
        c = [comment(f"BRIDGE PASS {HEAD} build 51081303208 · bridge, migrate, checker\n{BENCH}", "2026-12-22T15:00:00Z")]
        self.assertTrue(H.handoff_line(UPDATER, c, HEAD, lambda r: r == "51081303208")[1])
        c = [comment(f"BRIDGE PASS {HEAD}0 build 5\n{BENCH}", "2026-12-22T15:00:00Z")]
        self.assertFalse(H.handoff_line(UPDATER, c, HEAD, lambda r: True)[1])

    def test_a_pass_must_name_a_build_of_the_head(self):
        c = [comment(f"BRIDGE PASS {HEAD}\n{BENCH}", "2026-12-22T15:00:00Z")]
        self.assertIn("names no build", H.handoff_line(UPDATER, c, HEAD, lambda r: True)[0])
        c = [comment(f"BRIDGE PASS {HEAD} build 7\n{BENCH}", "2026-12-22T15:00:00Z")]
        line, ok = H.handoff_line(UPDATER, c, HEAD, lambda r: False)
        self.assertFalse(ok)
        self.assertIn("is not an ARM64 build", line)

    def test_the_verdict_is_the_first_line_only(self):
        c = [comment(f"Bench → first-hey\nBRIDGE PASS {HEAD} build 5\n{BENCH}", "2026-12-22T15:00:00Z")]
        self.assertFalse(H.handoff_line(UPDATER, c, HEAD, lambda r: True)[1])


class Ready(unittest.TestCase):
    def test_ready_once_the_heads_binaries_are_up(self):
        arts = {9: [{"name": "lampos-arm64-tests", "expired": False},
                    {"name": H.binaries(HEAD), "expired": False}]}
        self.assertEqual(H.ready_build([run(9)], lambda r: arts.get(r, []), HEAD),
                         ((9, H.binaries(HEAD)), None))

    def test_not_yet_before_the_upload_or_without_a_run(self):
        build, why = H.ready_build([run(9)], lambda r: [], HEAD)
        self.assertIsNone(build)
        self.assertIn("has not uploaded", why)
        build, why = H.ready_build([run(9, head=OLD), run(8, path=".github/workflows/other.yml")],
                                   lambda r: [{"name": H.binaries(HEAD), "expired": False}], HEAD)
        self.assertIsNone(build)
        self.assertIn("no ARM64 run", why)

    def test_the_newest_run_with_binaries_wins_and_expired_ones_do_not(self):
        arts = {8: [{"name": H.binaries(HEAD), "expired": False}],
                9: [{"name": H.binaries(HEAD), "expired": True}]}
        runs = [run(8, at="2026-12-22T13:00:00Z"), run(9, at="2026-12-22T14:00:00Z")]
        self.assertEqual(H.ready_build(runs, lambda r: arts.get(r, []), HEAD)[0][0], 8)


if __name__ == "__main__":
    unittest.main()
