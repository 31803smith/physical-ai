import io
import json
import sys
from types import SimpleNamespace

import pytest
from pai import env_check, env_cli, env_model, env_new, env_replay, environments as data

BOTH = dict(title="Night", name="night", robots=["lamp", "reachy-mini"])


def test_legacy_and_list():
    assert data.robot_kinds({}) == ["lamp"]
    assert data.robot_kinds({"robot": "future"}) == ["future"]
    assert data.listing({"info": dict(BOTH, robot="old")})["robots"] == BOTH["robots"]
    with pytest.raises(ValueError, match="cannot simulate"):
        data.require_simulator(dict(name="night", robot="future"))
    with pytest.raises(ValueError, match="does not support"):
        data.require_simulator(BOTH, "other")


@pytest.mark.parametrize("value", [None, [], ["lamp", "lamp"], "lamp", ["../bad"], [1], [{}]])
def test_invalid_list(value):
    with pytest.raises(ValueError, match="robots"):
        data.robot_kinds({"robots": value})


def test_filter(monkeypatch, capsys):
    monkeypatch.setattr(data, "catalog", lambda: {"entries": {"a": {"info": BOTH}, "b": {"info": dict(name="old")}}})
    from pai import robots
    with robots.registry() as db:
        robots.add(db, "reachy-mini", "desk")
    env_cli.run(SimpleNamespace(action="ls", target="desk", all=False, json=True))
    row, = json.loads(capsys.readouterr().out)
    assert row["name"] == "night" and row["robots"] == BOTH["robots"]


def test_unknown_robot_is_never_substituted():
    from pai import robot_cli
    with pytest.raises(ValueError, match="missing"):
        robot_cli.resolve("missing", models=BOTH["robots"], create=True)


def test_new(tmp_path):
    folder = tmp_path / "night"
    folder.mkdir()
    env_new._write(folder, "night", "author", "reachy-mini")
    assert data.read(folder / "environment.json")["robots"] == ["reachy-mini"]
    assert data.practice(folder, "night", 0)[0]["robot_kind"] == "reachy-mini"


def test_check(monkeypatch, tmp_path, capsys):
    (tmp_path / "environment.json").write_text(json.dumps(BOTH))
    args = SimpleNamespace(folder=tmp_path, kind=None, write_picture=False, write_physics=False,
                           target=None, speed=1, json=True)
    monkeypatch.setattr(data, "preflight", lambda k: None)
    monkeypatch.setattr(env_check, "_check_robot", lambda a, f, k: dict(kind=k))
    env_check.run(args)
    assert [r["kind"] for r in json.loads(capsys.readouterr().out)["checks"]] == BOTH["robots"]
    args.write_picture = True
    with pytest.raises(ValueError, match="--robot"):
        env_check.run(args)
    args.target = "lamp"
    env_check.run(args)
    assert json.loads(capsys.readouterr().out)["kind"] == "lamp"


def test_model(monkeypatch):
    monkeypatch.setitem(sys.modules, "pai.reachy_viewer", SimpleNamespace(payload=lambda: b"sample"))
    headers = {"Host": "127.0.0.1:5022"}
    status, reply, body = env_model.response(headers, 5022, "reachy-mini")
    assert status == 200 and body == b"sample" and "no-store" in reply["Cache-Control"]
    assert env_model.response(headers, 5022, "lamp")[0] == 404
    for extra in [{"Host": "other"}, {"Origin": "null"}, {"Sec-Fetch-Site": "cross-site"}]:
        assert env_model.response({**headers, **extra}, 5022, "reachy-mini")[0] == 404


def test_replay_uses_run(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    (tmp_path / env_cli.MARKER).write_text(json.dumps(dict(name="night", kind="lamp")))
    (tmp_path / "runs").mkdir()
    run = dict(environment="night", elapsed_s=2)
    for kind in [None, "reachy-mini"]:
        if kind:
            run["robot_kind"] = kind
        (tmp_path / "runs/last.json").write_text(json.dumps(run))
        assert env_replay.recording("last")[1]["robot_kind"] == (kind or "lamp")


def test_submit_guidance(tmp_path, monkeypatch):
    from pai import env_output, env_submit
    from pai.errors import LampError
    items = [dict(title="Night", rubric=[{"say": "Keep the beat", "points": 1}])]
    assert "pai env submit" in env_output.guide("Night", items)
    assert "pai env submit" in env_output.guide("Night", items, kind="reachy-mini")
    monkeypatch.chdir(tmp_path)
    (tmp_path / env_cli.MARKER).write_text(json.dumps(dict(name="dj-club", kind="reachy-mini")))
    (tmp_path / "main.py").write_text("pass")
    monkeypatch.setattr(env_submit, "credential", lambda: "fixture")
    calls = []

    def request(method, path, *args):
        calls.append((method, path))
        return {"run_id": "trial", "status": "done", "score": 1}

    monkeypatch.setattr(env_submit, "request", request)
    assert env_submit.run(SimpleNamespace(json=True)) == 0
    assert calls == [("POST", "/api/submit?environment=dj-club&kind=reachy-mini")]
    (tmp_path / env_cli.MARKER).write_text(json.dumps(dict(name="dj-club", kind="other")))
    with pytest.raises(LampError, match="supported robot"):
        env_submit.run(SimpleNamespace())
    assert len(calls) == 1


@pytest.mark.parametrize("minor", [10, 11, 12, 13, 14])
def test_missing_reachy_python_range(monkeypatch, minor):
    from pai import reachy_body

    monkeypatch.setattr(reachy_body, "sys", SimpleNamespace(version_info=(3, minor, 0)))
    monkeypatch.setattr(reachy_body, "find_spec", lambda name: None)
    data.preflight("lamp")
    with pytest.raises(ValueError) as exc:
        data.preflight("reachy-mini")
    message = str(exc.value)
    assert len(message.splitlines()) == 1
    assert "Reachy Mini needs Python 3.11 to 3.13" in message
    assert ("physical-ai-sdk" in message) == (11 <= minor <= 13)

def test_only_explicit_reachy_preflight_fetches(monkeypatch):
    from pai import reachy_body

    calls = []
    monkeypatch.setattr(reachy_body, "model_path", lambda **kw: calls.append(kw))
    data.preflight("lamp")
    assert calls == []
    data.preflight("reachy-mini")
    assert calls == [{"fetch": True}]
