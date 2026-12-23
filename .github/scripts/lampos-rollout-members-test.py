"""The members script against the updater's own pinned list."""
from pathlib import Path
import io
import runpy
import sys
import unittest
from contextlib import redirect_stdout, redirect_stderr

HERE = Path(__file__).resolve().parent
R = runpy.run_path(str(HERE / "lampos-rollout-members.py"))
ENVELOPE = "ab" * 32
HOSTS = [f"lamp-{i:04x}" for i in range(256)]
# rollout.rs `the_members_script_names_the_lamps_a_share_takes` pins the same.
TAKEN = [
    "lamp-002e", "lamp-004d", "lamp-005b", "lamp-006b", "lamp-0071", "lamp-007b",
    "lamp-007d", "lamp-0084", "lamp-008b", "lamp-0093", "lamp-009f", "lamp-00b4",
    "lamp-00b6", "lamp-00b7", "lamp-00bb", "lamp-00bf", "lamp-00c3", "lamp-00d0",
    "lamp-00e8",
]


class Members(unittest.TestCase):
    def test_the_lamps_take_what_the_script_says(self):
        self.assertEqual([h for h in HOSTS if R["member"](h, ENVELOPE, 1000)], TAKEN)
        self.assertTrue(all(R["member"](h, ENVELOPE, 10000) for h in HOSTS))
        self.assertFalse(any(R["member"](h, ENVELOPE, 0) for h in HOSTS))

    def test_any_share_is_a_wave_and_a_larger_one_keeps_the_smaller(self):
        # 5%, 30% and 75% (#12192): each lamp a share takes, every larger share takes too.
        steps = [[h for h in HOSTS if R["member"](h, ENVELOPE, share)] for share in (500, 3000, 7500)]
        for small, large in zip(steps, steps[1:]):
            self.assertTrue(set(small) < set(large))
        self.assertTrue(set(steps[0]) < set(TAKEN) < set(steps[1]))

    def test_the_command_prints_members_and_their_count(self):
        out, err = io.StringIO(), io.StringIO()
        stdin = sys.stdin
        sys.stdin = io.StringIO("\n".join(HOSTS[:0x50]) + "\n")
        try:
            with redirect_stdout(out), redirect_stderr(err):
                R["main"](["--envelope-sha256", ENVELOPE])
        finally:
            sys.stdin = stdin
        self.assertEqual(out.getvalue().split(), ["lamp-002e", "lamp-004d"])
        self.assertEqual(err.getvalue().strip(), "2 of 80")

    def test_a_line_no_lamp_can_have_is_counted_not_a_stop(self):
        out, err = io.StringIO(), io.StringIO()
        stdin = sys.stdin
        sys.stdin = io.StringIO("lamp-002e\nKai\nlamp-0001\n")
        try:
            with redirect_stdout(out), redirect_stderr(err):
                R["main"](["--envelope-sha256", ENVELOPE])
        finally:
            sys.stdin = stdin
        self.assertEqual(out.getvalue().split(), ["lamp-002e"])
        self.assertEqual(err.getvalue().strip(), "1 of 3 (1 refused: not lamp-xxxx)")

    def test_bad_input_is_refused(self):
        for host, envelope, share in [
            ("lamp-ABCD", ENVELOPE, 1000),
            ("kai", ENVELOPE, 1000),
            ("lamp-0001", "AB" * 32, 1000),
            ("lamp-0001", ENVELOPE, 10001),
            ("lamp-0001", ENVELOPE, -1),
            ("lamp-0001", ENVELOPE, True),
        ]:
            with self.assertRaises(ValueError):
                R["member"](host, envelope, share)


if __name__ == "__main__":
    unittest.main()
