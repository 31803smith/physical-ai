"""Tests for bridge-gate.py: which changed files need the bridge gate."""
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("bridge_gate", HERE / "bridge-gate.py")
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)


class Paths(unittest.TestCase):
    def test_the_updater_and_unit_files_need_it(self):
        for path in [
            "os/crates/update/src/round.rs",
            "os/crates/update/tests/round.rs",
            "os/crates/update/src/migration/job.rs",
            "os/deploy/product/pai-air-clock.service",
            "os/deploy/units/lamp-update.timer",
            "os/deploy/product/pai-control.socket",
            "os/deploy/product/pai.target",
            "os/deploy/product/pai-voice.service.d/10-mic.conf",
            # What the updater's binary builds in (Reviewer 1, #12351).
            "os/deploy/product/settings/update.env",
            "os/deploy/product/settings/voice.env",
            "os/deploy/image/shipped.json",
            "os/deploy/harness/harness.env",
            "os/crates/tasks/script-helper/lib/run.py",
            "os/crates/setup/fixtures/reset-plan-product.json",
            "robots/lamp/rootfs/etc/systemd/system/lamp-ring-off.service",
            "robots/lamp/rootfs/etc/systemd/system/sysinit.target.wants/lamp-x.service",
            "robots/lamp/overrides/pro/rootfs/etc/systemd/system/a.service",
        ]:
            self.assertTrue(G.needs_gate(path), path)

    def test_everything_else_does_not(self):
        for path in [
            "os/crates/voice/src/main.rs",
            "os/crates/audio/src/pcm.rs",
            "os/docs/updates.md",
            "robots/lamp/rootfs/etc/asound.conf",
            "os/crates/setup/fixtures/other.json",
            "os/crates/tasks/src/run.rs",
            "sdk/guide/environments.md",
            ".github/scripts/bridge-gate.py",
            # A unit's name in a file outside where units come from.
            "os/docs/pai-voice.service",
            # A folder ending in .d that isn't a unit's drop-in folder.
            "robots/lamp/rootfs/etc/conf.d/a.conf",
        ]:
            self.assertFalse(G.needs_gate(path), path)


class Diff(unittest.TestCase):
    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.repo, check=True, capture_output=True)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.email", "t@example.invalid")
        self.git("config", "user.name", "t")
        (self.repo / "a.md").write_text("a\n")
        self.git("add", "a.md")
        self.git("commit", "-q", "-m", "base")

    def tearDown(self):
        self.tmp.cleanup()

    def run_gate(self):
        cwd = os.getcwd()
        os.chdir(self.repo)
        try:
            from io import StringIO
            from contextlib import redirect_stdout
            out = StringIO()
            with redirect_stdout(out):
                self.assertEqual(G.main(["--base", "main", "--head", "HEAD"]), 0)
            return out.getvalue().splitlines()
        finally:
            os.chdir(cwd)

    def test_a_docs_train_is_not_gated(self):
        self.git("switch", "-q", "-c", "train")
        (self.repo / "a.md").write_text("b\n")
        self.git("commit", "-qam", "docs")
        self.assertEqual(self.run_gate(), ["bridge gate: not needed"])

    def test_a_renamed_unit_names_both_sides(self):
        units = self.repo / "os/deploy/product"
        units.mkdir(parents=True)
        (units / "lamp-x.service").write_text("[Unit]\n")
        self.git("add", ".")
        self.git("commit", "-qm", "unit")
        self.git("switch", "-q", "-c", "train")
        self.git("mv", "os/deploy/product/lamp-x.service", "os/deploy/product/pai-x.service")
        self.git("commit", "-qm", "rename")
        self.assertEqual(self.run_gate(), [
            "bridge gate: needed",
            "  os/deploy/product/lamp-x.service",
            "  os/deploy/product/pai-x.service",
        ])


if __name__ == "__main__":
    unittest.main()
