"""First-run output on a terminal and through a pipe, without a browser or network."""

import io
import json
import sys
from types import SimpleNamespace

import pytest

from pai import sim_worker, cli, robots, sim_background, terminal


@pytest.fixture
def tty(monkeypatch, capsys):
    monkeypatch.delenv("NO_COLOR", raising=False)
    monkeypatch.delenv("SSH_CONNECTION", raising=False)
    monkeypatch.delenv("ROBOT", raising=False)
    monkeypatch.setattr(robots, "selected", lambda: "")
    monkeypatch.setattr(robots, "simulator", lambda: "127.0.0.1:8765")
    monkeypatch.setattr(type(sys.stdout), "isatty", lambda self: True)
    monkeypatch.setattr(sim_background, "start", lambda _: ({"robot": "127.0.0.1:8765", "log": "/private/log"}, True))


def test_first_two_commands(tty, capsys):
    assert cli.main(["robot", "ls"]) == 0
    assert "lamp  lamp  virtual" in capsys.readouterr().out
    assert cli.main(["env", "open", "live", "--robot", "lamp"]) == 2
    assert "real robot" in capsys.readouterr().err


def test_no_color_and_json_on_a_terminal(tty, monkeypatch, capsys):
    monkeypatch.setenv("NO_COLOR", "")
    assert sim_worker.main(["--background"]) == 0
    out, err = capsys.readouterr()
    assert not err and "\033" not in out and "ROBOT" not in out
    assert "Watch it in your browser:\n  pai env open ENVIRONMENT --robot NAME\n\nStop it:\n  pai robot stop NAME\n" in out
    monkeypatch.delenv("NO_COLOR")
    assert sim_worker.main(["--background", "--json"]) == 0
    out, err = capsys.readouterr()
    assert not err and json.loads(out) == {"robot": "127.0.0.1:8765", "log": "/private/log"}


def test_bold_follows_the_stream_and_home_is_short(tty, monkeypatch, capsys, tmp_path):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
    assert sim_worker.main(["--background"]) == 0
    out, err = capsys.readouterr()
    assert out == cli._robot_line("127.0.0.1:8765") + "\n"
    assert "\033[1mpai env open ENVIRONMENT --robot NAME\033[0m" in err
    terminal.problem(1, "Starting", f"Cannot read {tmp_path / 'lamp'}", "pai robot doctor")
    out, err = capsys.readouterr()
    assert not out and "~" in err and str(tmp_path) not in err and err.count("Try:") == 1


def test_legacy_console():
    stream = io.TextIOWrapper(io.BytesIO(), encoding="cp1252")
    terminal.detail("Ready.", stream)
    assert stream.buffer.getvalue().splitlines() == [b"  Ready."]


def test_sim_failure_has_a_log_and_one_retry(tty, monkeypatch, capsys, tmp_path):
    def fail(_):
        raise sim_background.StartFailed("no simulated robot on port 8765", tmp_path / "sim.log")

    monkeypatch.setattr(sim_background, "start", fail)
    assert sim_worker.main(["--background"]) == 1
    assert capsys.readouterr() == ("", f"Starting your virtual lamp... failed\n\n  Log: {tmp_path / 'sim.log'}\n\n"
                                   "Try:\n  \033[1mpai robot ls\033[0m\n")
    assert sim_worker.main(["--background", "--json"]) == 1
    out, _ = capsys.readouterr()
    assert json.loads(out) == {
        "error": f"no background simulated robot: it did not start: no simulated robot on port 8765 ({tmp_path / 'sim.log'})",
        "exit": 1,
    }
