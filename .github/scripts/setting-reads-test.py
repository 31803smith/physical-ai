"""The renamed-setting reads check against a real temporary repository."""
import contextlib
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("setting_reads", Path(__file__).with_name("setting-reads.py"))
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)

# The base: LAMP_HOST and LAMPOS_HOME were shipped names; PAI_FRESH never had an old one.
BASE = {
    "os/crates/host/src/main.rs": "fn main() {\n    let _ = pai_env::var(\"PAI_HOST\");\n}\n",
    "os/deploy/product/old.env": "LAMP_HOST=lamp-0001\nLAMPOS_HOME=/home/lamp\n",
    "os/docs/verification/old-run/old.sh": "echo \"$LAMP_CAPTURED\"\n",
}


class SettingReads(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.cwd = os.getcwd()
        os.chdir(self.root)
        for args in (["init", "-q", "-b", "main"], ["config", "user.email", "t@example.org"],
                     ["config", "user.name", "t"], ["config", "commit.gpgsign", "false"]):
            subprocess.run(["git", *args], check=True)
        self.write(BASE)
        self.commit("base")
        subprocess.run(["git", "branch", "base"], check=True)
        S._NAMED.clear()

    def tearDown(self):
        os.chdir(self.cwd)
        self.tmp.cleanup()

    def write(self, files):
        for name, text in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)

    def commit(self, message):
        subprocess.run(["git", "add", "-A"], check=True)
        subprocess.run(["git", "commit", "-q", "-m", message], check=True)

    def check(self, files):
        self.write(files)
        self.commit("change")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = S.main(["--base", "base"])
        return code, out.getvalue()

    def assertFails(self, files, where):
        code, out = self.check(files)
        self.assertEqual(code, 1, out)
        self.assertIn(where, out)

    def assertPasses(self, files):
        code, out = self.check(files)
        self.assertEqual(code, 0, out)
        self.assertIn("No new read of a renamed setting skips its old name.", out)

    # Rust
    def test_rust_reading_a_renamed_setting_with_std_fails(self):
        self.assertFails({"os/crates/host/src/net.rs": "fn f() {\n    let _ = std::env::var(\"PAI_HOST\");\n}\n"},
                         "os/crates/host/src/net.rs:2: reads PAI_HOST directly")

    def test_rust_through_pai_env_passes(self):
        self.assertPasses({"os/crates/host/src/net.rs": "fn f() {\n    let _ = pai_env::var_os(\"PAI_HOST\");\n}\n"})

    def test_rust_by_a_constant_is_followed(self):
        self.assertFails({"os/crates/host/src/net.rs":
                          "const HOST: &str = \"PAI_HOST\";\nfn f() {\n    let _ = std::env::var_os(HOST);\n}\n"},
                         "net.rs:3: reads PAI_HOST")

    def test_rust_by_a_path_to_another_files_constant_is_followed(self):
        # #11714's slip, line for line: the constant is in npu.rs, the read in main.rs.
        self.write({"os/crates/eyes/src/npu.rs": "pub const ENVIRONMENT: &str = \"PAI_EYES_NPU\";\n",
                    "os/deploy/product/eyes.env": "LAMP_EYES_NPU=on\n"})
        self.commit("the constant")
        subprocess.run(["git", "branch", "-f", "base"], check=True)
        self.assertFails({"os/crates/eyes/src/main.rs": "fn main() {\n"
                          "        pai_eyes::npu::Switch::parse(std::env::var(pai_eyes::npu::ENVIRONMENT).ok().as_deref())\n"
                          "}\n"},
                         "os/crates/eyes/src/main.rs:2: reads PAI_EYES_NPU directly")

    def test_rust_by_a_path_through_pai_env_passes(self):
        self.write({"os/crates/eyes/src/npu.rs": "pub const ENVIRONMENT: &str = \"PAI_EYES_NPU\";\n",
                    "os/deploy/product/eyes.env": "LAMP_EYES_NPU=on\n"})
        self.commit("the constant")
        subprocess.run(["git", "branch", "-f", "base"], check=True)
        self.assertPasses({"os/crates/eyes/src/main.rs":
                           "fn main() {\n    let _ = pai_env::var(pai_eyes::npu::ENVIRONMENT);\n}\n"})

    def test_a_common_constant_name_resolves_to_the_reading_crates_own(self):
        # Two crates' SWITCH: the updater reads its own (no PAI_ value), not the eyes'.
        self.write({"os/crates/eyes/src/own.rs": "pub const SWITCH: &str = \"PAI_HOST\";\n",
                    "os/crates/update/src/own.rs": "pub const SWITCH: &str = \"PAI_FRESH\";\n"})
        self.commit("two switches")
        subprocess.run(["git", "branch", "-f", "base"], check=True)
        self.assertPasses({"os/crates/update/src/main.rs": "fn main() {\n    let _ = std::env::var(own::SWITCH);\n}\n"})
        self.assertFails({"os/crates/eyes/src/main.rs": "fn main() {\n    let _ = std::env::var(own::SWITCH);\n}\n"},
                         "os/crates/eyes/src/main.rs:2: reads PAI_HOST")

    def test_an_old_spelling_only_in_a_comment_is_no_fallback(self):
        self.assertFails({"os/tools/host.py": "import os\n# was LAMP_HOST\nhost = os.environ.get(\"PAI_HOST\")\n"},
                         "host.py:3")

    def test_rust_unit_tests_examples_and_build_scripts_are_not_judged(self):
        self.assertPasses({
            "os/crates/host/src/net.rs": "fn f() {}\n\n#[cfg(test)]\nmod tests {\n    fn t() { let _ = std::env::var(\"PAI_HOST\"); }\n}\n",
            "os/crates/host/examples/try.rs": "fn main() { let _ = std::env::var(\"PAI_HOST\"); }\n",
            "os/crates/host/build.rs": "fn main() { let _ = std::env::var(\"PAI_HOST\"); }\n",
        })

    # Python
    def test_python_without_the_old_name_fails(self):
        self.assertFails({"os/tools/host.py": "import os\nhost = os.environ.get(\"PAI_HOST\", \"lamp\")\n"},
                         "os/tools/host.py:2: reads PAI_HOST")

    def test_python_falling_back_passes_and_lampos_counts_as_old(self):
        self.assertPasses({"os/tools/host.py": "import os\n"
                           "host = os.environ.get(\"PAI_HOST\", os.environ.get(\"LAMP_HOST\"))\n"
                           "home = os.getenv(\"PAI_HOME\") or os.getenv(\"LAMPOS_HOME\")\n"})

    def test_python_setting_a_name_for_a_child_is_not_a_read(self):
        self.assertPasses({"os/tools/host.py": "import os\nos.environ[\"PAI_HOST\"] = \"lamp\"\n"})

    def test_python_reading_by_index_fails(self):
        self.assertFails({"os/tools/host.py": "import os\nhost = os.environ[\"PAI_HOST\"]\n"}, "host.py:2")

    # Shell and units
    def test_shell_without_the_old_name_fails(self):
        self.assertFails({"os/tools/host.sh": "#!/bin/sh\nhost=${PAI_HOST:-lamp}\n"}, "os/tools/host.sh:2: reads PAI_HOST")

    def test_shell_falling_back_passes(self):
        self.assertPasses({"os/tools/host.sh": "#!/bin/sh\nhost=${PAI_HOST:-${LAMP_HOST:-lamp}}\n",
                           "os/deploy/product/host.service":
                           "[Service]\nExecStart=/bin/sh -c 'echo \"$${PAI_HOST-$$LAMP_HOST}\"'\n"})

    def test_a_variable_the_script_sets_itself_is_not_a_setting(self):
        self.assertPasses({"os/tools/host.sh": "#!/bin/sh\nPAI_HOST=$ROOT/etc/host\ncat \"$PAI_HOST\"\n"})

    def test_a_name_put_before_a_command_is_not_the_scripts_own(self):
        self.assertFails({"os/tools/host.sh": "#!/bin/sh\necho \"${PAI_HOST:-}\"\nPAI_HOST=x /bin/run\n"}, "host.sh:2")

    # What is not judged at all
    def test_a_name_that_never_had_an_old_one_passes(self):
        self.assertPasses({"os/tools/fresh.py": "import os\nx = os.environ.get(\"PAI_FRESH\")\n",
                           "os/tools/fresh.sh": "echo \"$PAI_FRESH\"\n"})

    def test_an_old_spelling_only_in_a_recorded_capture_is_no_old_name(self):
        self.assertPasses({"os/tools/captured.sh": "echo \"$PAI_CAPTURED\"\n"})

    def test_comments_tests_and_ci_are_not_judged(self):
        self.assertPasses({"os/tools/host.sh": "#!/bin/sh\n# reads $PAI_HOST\n",
                           "os/crates/host/src/net.rs": "// std::env::var(\"PAI_HOST\")\nfn f() {}\n",
                           "os/tools/tests/host.py": "import os\nos.environ.get(\"PAI_HOST\")\n",
                           ".github/scripts/ci.sh": "echo \"$PAI_HOST\"\n"})

    def test_a_same_release_name_passes(self):
        self.assertPasses({"os/tools/wrap.sh": "#!/bin/sh\n[ -z \"${PAI_NS_NET-}\" ]\n",
                           "os/deploy/product/ns.env": "LAMP_NS_NET=run\n"})

    # The whole tree
    def test_without_a_base_it_counts_what_is_left(self):
        self.write({"os/tools/host.py": "import os\nhost = os.environ.get(\"PAI_HOST\")\n"})
        self.commit("left")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(S.main([]), 0)
        self.assertIn("Reads of a renamed setting that skip its old name: 1", out.getvalue())
        self.assertIn("os/tools/host.py:2: PAI_HOST", out.getvalue())


if __name__ == "__main__":
    unittest.main()
