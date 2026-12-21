"""pai's own of `pai app` and `pai login`: --json, exit codes, and the sign-in the SDK reads too."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from test_store import OTP, TOKEN, fake, make_app  # noqa: F401 - fake is a fixture

from pai.cli import main
from pai.store import client as stores

SDK = Path(__file__).resolve().parents[3] / "os" / "crates" / "tasks" / "script-helper" / "src"


def test_check_with_json_is_a_document_a_path(tmp_path, capsys):
    good, bad = make_app(tmp_path / "a"), make_app(tmp_path / "b", min_build=0)
    assert main(["skill", "check", str(good), str(bad), "--json"]) == 1
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert [(line["path"], line["ok"]) for line in lines] == [(str(good), True), (str(bad), False)]
    assert any("min_build" in error for error in lines[1]["errors"])


@pytest.mark.parametrize("verb", ["check", "pack", "submit"])
def test_old_store_commands_are_removed(verb):
    with pytest.raises(SystemExit, match="2"):
        main(["app", verb, "sample"])


def test_app_with_no_verb_is_usage(capsys):
    with pytest.raises(SystemExit) as raised:
        main(["app"])
    assert raised.value.code == 2


def test_submit_with_json_is_the_check_then_the_stores_answer(fake, tmp_path, capsys):  # noqa: F811
    stores.save_token(TOKEN, fake.where)
    assert main(["skill", "publish", str(make_app(tmp_path)), "--json", *fake.args()]) == 0
    checked, app = (json.loads(line) for line in capsys.readouterr().out.splitlines())
    assert checked["ok"] is True and app["review_status"] == "pending"
    assert main(["logout", "--json", *fake.args()]) == 0
    assert json.loads(capsys.readouterr().out) == {"signed_out": True}


@pytest.mark.skipif(not (SDK / "lampos" / "store.py").is_file(), reason="the SDK is not beside this copy")
def test_one_sign_in_serves_lm_and_the_sdk(fake, tmp_path):  # noqa: F811
    stores.save_token(TOKEN, fake.where)
    where = json.dumps([fake.where.account, fake.where.store])
    read = (
        "import json, sys\nfrom lampos import store\naccount, at = json.loads(sys.argv[1])\n"
        "print(store.kept_token(store.Endpoints(account=account, store=at))[0])"
    )
    env = {**os.environ, "PYTHONPATH": str(SDK)}
    done = subprocess.run([sys.executable, "-c", read, where], env=env, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip() == TOKEN
    assert stores.kept_token(fake.where)[0] == TOKEN
