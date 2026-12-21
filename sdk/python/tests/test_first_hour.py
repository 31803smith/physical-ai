"""First-session failures and recovery. No network or model credentials."""
import io
from pathlib import Path, PureWindowsPath
import subprocess
import sys
import zipfile

import pytest

from pai import cli, env_cli, env_diagnostics, env_output, env_submit, environments


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path / "My Robot Projects" / "sample"
    root.mkdir(parents=True)
    monkeypatch.chdir(root)
    monkeypatch.setenv("PAI_HOME", str(tmp_path / "private state"))
    monkeypatch.setenv("PAI_SITE_URL", "http://127.0.0.1:8800")
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "sim state"))
    (root / ".pai-env.json").write_text('{"name":"sample","robot":"127.0.0.1:8799"}')
    (root / "main.py").write_text("pass")
    return root


def test_spaces_and_zip_separators(project):
    folder = project / "my files"
    folder.mkdir()
    (folder / "some facts.json").write_text("{}")
    base = PureWindowsPath(r"C:\My Robot Projects\sample")
    entry = (base / "my files" / "some facts.json").relative_to(base).as_posix()
    with zipfile.ZipFile(io.BytesIO(env_submit.pack(project))) as files:
        assert entry == "my files/some facts.json" and files.read(entry) == b"{}"


def test_missing_folder_and_syntax(project, capsys):
    (project / "main.py").write_text("if broken\n")
    assert cli.main(["env", "test"]) == 1
    error = capsys.readouterr().err.splitlines()
    assert len(error) == 1 and "main.py line 1" in error[0]
    (project / ".pai-env.json").unlink()
    assert cli.main(["env", "test"]) != 0
    assert "Run pai env test in the working folder" in capsys.readouterr().err


def test_empty_offline_catalog(project, monkeypatch, capsys):
    monkeypatch.setattr(environments, "catalog", lambda: {"entries": {}})
    assert cli.main(["env", "ls"]) != 0
    assert "PAI_ENVIRONMENTS" in capsys.readouterr().err


def test_missing_download(project, monkeypatch):
    monkeypatch.setattr(environments, "catalog", lambda: dict(revision="demo", entries={
        "demo": dict(info=dict(name="demo"), files={"starter/main.py": "abc"})}))
    monkeypatch.setenv("XDG_CACHE_HOME", str(project))
    def offline(*args, **kwargs):
        raise OSError("offline")
    monkeypatch.setattr(environments, "urlopen", offline)
    with pytest.raises(ValueError, match="retry pai env open demo"):
        environments.resolve("demo")


def test_official_clock_note():
    for scored in (False, True):
        text = env_output.guide("Example", [dict(title="Sample", rubric=[dict(say="Try it")] if scored else [])])
        assert ("Official runs play in real time" in text and "pai.sleep" in text) == scored


@pytest.mark.parametrize("source,match", [
    ("pass", "exited without connecting"),
    ("import time; time.sleep(10)", "did not connect"),
    ("raise RuntimeError('boom')", "main.py line 1 .*RuntimeError: boom"),
])
def test_program_errors(project, monkeypatch, source, match):
    (project / "main.py").write_text(source)
    monkeypatch.setattr(env_diagnostics, "CONNECT_SECONDS", 1)
    with subprocess.Popen([sys.executable, "-u", "main.py"], stderr=subprocess.PIPE, text=True) as child:
        try:
            with pytest.raises(env_cli.LampError, match=match):
                env_diagnostics.Diagnostics(child).wait()
        finally:
            if child.poll() is None:
                child.kill()


@pytest.mark.parametrize("status,method,why", [
    (401, "POST", "pai login"),
    (401, "GET", "open the run link"),
    (503, "POST", "before submitting again"),
    (TimeoutError, "POST", "took too long"),
    (ConnectionRefusedError, "POST", "retry pai env submit"),
    (TimeoutError, "GET", "run link above"),
])
def test_site_errors(project, monkeypatch, status, method, why):
    calls = []
    class Connection:
        def request(self, *args, **kwargs):
            calls.append(args[0])
            if isinstance(status, type):
                raise status()
        def getresponse(self):
            self.status = status
            return self
        def close(self):
            pass
    monkeypatch.setattr(env_submit.http.client, "HTTPConnection", lambda *a, **kw: Connection())
    with pytest.raises(env_submit.LampError, match=why):
        env_submit.request(method, "/api/submit/sample/run", "test")
    assert calls == [method]


def interrupt(*args, **kwargs):
    raise KeyboardInterrupt


@pytest.mark.parametrize("args", ["env ls", "env open sample", "env test", "env submit", "login", "logout"])
def test_interrupts(project, monkeypatch, capsys, args):
    parsed = cli._parser().parse_args(args.split())
    parsed.run = interrupt
    assert cli._dispatch(parsed) == 130
    assert len(capsys.readouterr().err.splitlines()) == 1


def test_interrupted_upload(project, monkeypatch, capsys):
    entries = {"sample": {"info": {"scored_by": "judge"}}}
    monkeypatch.setattr(environments, "catalog", lambda: {"entries": entries})
    monkeypatch.setattr(env_submit, "credential", lambda: "t" * 43)
    monkeypatch.setattr(env_submit, "request", interrupt)
    assert cli.main(["env", "submit"]) == 130
    assert "before submitting again" in capsys.readouterr().err


def test_nested_open_does_not_download_or_create_another_project(project, monkeypatch, capsys):
    monkeypatch.setattr(environments, "resolve", lambda _: pytest.fail("nested open should not download"))
    assert cli.main(["env", "open", "sample", "--no-open"]) != 0
    assert "cd .." in capsys.readouterr().err
    assert not (project / "sample").exists()


def test_no_browser_keeps_the_viewer_url(monkeypatch, capsys):
    url = "http://127.0.0.1:8765/?environment=sample"
    for browser in (lambda _: False, lambda _: (_ for _ in ()).throw(OSError())):
        monkeypatch.setattr(env_cli.webbrowser, "open", browser)
        env_cli._browse(url, "sample")
        lines = capsys.readouterr().err.splitlines()
        assert len(lines) == 1 and url in lines[0] and "pai env test" in lines[0]
