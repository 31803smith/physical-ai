import io
import json
import zipfile

import pytest

from pai import cli, env_submit as site


@pytest.fixture
def folder(tmp_path, tmp_path_factory, monkeypatch):
    monkeypatch.chdir(tmp_path)
    catalog = tmp_path_factory.mktemp("catalog")
    booth = catalog / "photo-booth"
    booth.mkdir(parents=True, exist_ok=True)
    (booth / "environment.json").write_text('{"name":"photo-booth","scored_by":"judge"}')
    monkeypatch.setenv("PAI_ENVIRONMENTS", str(catalog))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / ".state"))
    monkeypatch.setenv("PAI_SITE_URL", "http://127.0.0.1:8800")
    monkeypatch.setenv("PAI_HOME", str(tmp_path / ".config"))
    (tmp_path / ".pai-env.json").write_text('{"name":"photo-booth"}')
    (tmp_path / "main.py").write_text("pass")
    (tmp_path / "facts.json").write_text("{}")
    (tmp_path / ".env").write_text("private")
    return tmp_path


@pytest.mark.parametrize("url", [None, "https://robot.autonomous.ai/", "http://127.0.0.1:8800"])
def test_submit(folder, monkeypatch, capsys, url):
    if url is None:
        monkeypatch.delenv("PAI_SITE_URL")
    else:
        monkeypatch.setenv("PAI_SITE_URL", url)
    target = (url or "https://robot.autonomous.ai").rstrip("/")
    assert site.site() == target
    calls = []
    token = "t" * 43

    def request(method, path, auth, body=None):
        calls.append((method, path))
        if method == "POST" and path == "/api/cli/token":
            assert auth == "c" * 20
            return dict(token=token, handle="ada")
        assert auth == token
        if method == "DELETE":
            return {}
        if method == "POST":
            with zipfile.ZipFile(io.BytesIO(body)) as z:
                assert sorted(z.namelist()) == ["facts.json", "main.py"]
            return dict(status="running", run_id="abc")
        return dict(status="done", run_id="abc", score=None, reasons=[], rank=None,
                    message="Your night has been played. Watch it here.")

    monkeypatch.setattr(site, "request", request)
    monkeypatch.setattr(site.time, "sleep", lambda _: None)
    monkeypatch.setattr(site.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(site.getpass, "getpass", lambda _: "c" * 20)
    opened = []
    monkeypatch.setattr(site.webbrowser, "open", opened.append)
    assert cli.main(["login"]) == 0
    assert opened == [target + "/auth/cli"]
    assert (folder / ".config/store.json").stat().st_mode & 0o077 == 0
    assert cli.main(["env", "submit"]) == 0
    out, err = capsys.readouterr()
    assert out.endswith(f"Your night has been played. Watch it here.\n{target}/photo-booth/abc\n")
    assert f"{target}/photo-booth/abc" in err and token not in out + err
    assert calls[1:] == [("POST", "/api/submit?environment=photo-booth"), ("GET", "/api/submit/photo-booth/abc")]
    assert cli.main(["env", "submit", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["message"].startswith("Your night has been played")
    assert cli.main(["logout"]) == 0
    assert not (folder / ".config/store.json").exists()


def test_no_upload(folder, monkeypatch):
    monkeypatch.setattr(site, "request", lambda *a: pytest.fail("unexpected request"))
    assert cli.main(["env", "submit"]) != 0
    with pytest.raises(SystemExit, match="2"):
        cli.main(["login", "--token", "not-a-site-token"])
    (folder / ".pai-env.json").write_text('{"name":"../other"}')
    assert cli.main(["env", "submit"]) != 0


def test_limits(folder):
    (folder / "large").write_bytes(b"x" * site.LIMIT)
    with pytest.raises(ValueError, match="5 MB"):
        site.pack(folder)
    (folder / "large").unlink()
    (folder / "link").symlink_to("main.py")
    with pytest.raises(ValueError, match="symbolic"):
        site.pack(folder)


@pytest.mark.parametrize("url", [
    "http://robot.autonomous.ai", "https://example.com", "http://localhost.example.com",
    "http://127.0.0.1@outside.test", "http://localhost:8800/path", "http://localhost:99999",
    "http://localhost?test", "http://localhost:0", "http://localhost#fragment",
])
def test_site_refuses_non_local_overrides(monkeypatch, url):
    monkeypatch.setenv("PAI_SITE_URL", url)
    with pytest.raises(ValueError):
        site.site()


def test_local_site_isolation(folder, monkeypatch):
    monkeypatch.delenv("PAI_SITE_URL", raising=False)
    assert site.site() == "https://robot.autonomous.ai"
    site.store.save_token("t" * 43, site.site_account())
    for url in ["http://127.0.0.1:8800", "http://localhost:8800", "https://[::1]:8800"]:
        monkeypatch.setenv("PAI_SITE_URL", url + "/")
        assert site.site() == url
        with pytest.raises(site.LampError):
            site.credential()
        site.store.save_token("u" * 43, site.site_account())
    monkeypatch.delenv("PAI_SITE_URL")
    assert site.credential() == "t" * 43


def test_wait_and_interrupt(folder, monkeypatch, capsys):
    monkeypatch.setattr(site, "credential", lambda: "t" * 43)
    monkeypatch.setattr(site, "request", lambda *args: dict(status="running", run_id="run123"))
    import types
    def interrupt(seconds):
        raise KeyboardInterrupt
    for args in ([], ["--json"]):
        times = iter([0, 31])
        monkeypatch.setattr(site, "time", types.SimpleNamespace(monotonic=lambda: next(times), sleep=interrupt))
        assert cli.main(["env", "submit", *args]) == 130
        out, err = capsys.readouterr()
        assert not out and "Stopped waiting. Your run goes on: http://127.0.0.1:8800/photo-booth/run123" in err
        assert ("Playing (0:31)" in err) == (not args)


def test_practice_only_submission_is_one_line(folder, monkeypatch, capsys):
    def reject(*args):
        raise site.LampError("This environment does not accept official submissions.")

    monkeypatch.setattr(site, "credential", lambda: "t" * 43)
    monkeypatch.setattr(site, "request", reject)
    assert cli.main(["env", "submit"]) != 0
    out, err = capsys.readouterr()
    assert not out
    assert err.startswith("Uploading to http://127.0.0.1:8800 for photo-booth")
    assert [line for line in err.splitlines() if line.startswith("pai:")] == [
        "pai: This environment does not accept official submissions."]



def test_practice_only_stops_before_login(folder, monkeypatch, capsys):
    monkeypatch.setenv("PAI_ENVIRONMENTS", str(folder))
    desk = folder / "desk"
    desk.mkdir()
    (desk / "environment.json").write_text('{"name":"desk"}')
    (desk / "challenge.json").write_text('{"practice":[{"goals":[]}]}')
    monkeypatch.setattr(site, "credential", lambda: pytest.fail("must refuse before login"))
    from pai import env_publish
    monkeypatch.setattr(env_publish, "published", lambda name: None)
    (folder / ".pai-env.json").write_text('{"name":"desk"}')
    assert cli.main(["env", "submit"]) != 0
    assert capsys.readouterr().err.splitlines() == ["pai: desk is practice only and does not accept submissions."]


@pytest.mark.parametrize("moved", [True, False])
def test_unknown_or_moved_fork_stops_before_credentials_and_pack(folder, monkeypatch, capsys, moved):
    from pai import environments

    if moved:
        source = folder / ".sources" / "my-fork"
        source.mkdir(parents=True)
        (source / "environment.json").write_text('{"name":"my-fork","scored_by":"goals"}')
        environments.remember(source)
        assert environments.created("my-fork") == source.resolve()
        source.rename(source.with_name("renamed"))
    assert environments.created("my-fork") is None
    (folder / ".pai-env.json").write_text('{"name":"my-fork"}')
    for function in ("credential", "pack", "request"):
        monkeypatch.setattr(site, function, lambda *args: pytest.fail("must refuse locally"))
    assert cli.main(["env", "submit"]) != 0
    assert capsys.readouterr().err.splitlines() == [
        "pai: my-fork is practice only and does not accept submissions."]


def test_local_problem_guide_stays_out_of_submission(tmp_path):
    (tmp_path / "main.py").write_text("pass")
    (tmp_path / "PROBLEM.md").write_text("My personal notes")
    (tmp_path / "support.md").write_text("Required by my program")
    with zipfile.ZipFile(io.BytesIO(site.pack(tmp_path))) as files:
        assert sorted(files.namelist()) == ["main.py", "support.md"]


@pytest.mark.parametrize("saved", [b"t" * 43, b"bad", b"\xff"])
def test_local_logout_even_if_revoke_fails(folder, monkeypatch, capsys, saved):
    site.store.save_token(saved.decode("latin1"), site.site_account())

    def offline(*args):
        raise site.LampError("offline")

    monkeypatch.setattr(site, "request", offline)
    assert cli.main(["logout"]) == 0
    assert site.store.saved_token(site.site_account())[0] is None
    assert "Could not confirm revocation" in capsys.readouterr().out


@pytest.mark.parametrize("response", [dict(token="å" * 43, handle="ada"),
                                      dict(token=None, handle="ada"), dict(token="t" * 43)])
def test_bad_exchange_preserves_existing_login(folder, monkeypatch, capsys, response):
    site.store.save_token("x" * 43, site.site_account())
    monkeypatch.setattr(site, "request", lambda *args: response)
    monkeypatch.setattr(site.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(site.getpass, "getpass", lambda _: "c" * 20)
    monkeypatch.setattr(site.webbrowser, "open", lambda _: True)
    assert cli.main(["login"]) != 0
    assert "Invalid site sign-in response" in capsys.readouterr().err
    assert site.credential() == "x" * 43


def test_a_played_run_ends_with_its_link_and_never_a_score(folder, monkeypatch, capsys):
    """How it went is for whoever watches the run on the site, even where the site's answer still says it."""
    monkeypatch.setattr(site, "credential", lambda: "t" * 43)
    monkeypatch.setattr(site, "request", lambda *args: dict(status="done", score=83, rank=2, reasons=["Too slow"], run_id="abc"))
    assert cli.main(["env", "submit"]) == 0
    out, err = capsys.readouterr()
    assert out == "Your run has been played. Watch it here.\nhttp://127.0.0.1:8800/photo-booth/abc\n"
    assert not any(word in out + err for word in ("83", "Rank", "Too slow", "judge"))


def test_a_run_still_to_watch_is_said_with_its_link(folder, monkeypatch, capsys):
    monkeypatch.setattr(site, "credential", lambda: "t" * 43)
    said = "Watch your last night first, then play the next one: http://127.0.0.1:8800/photo-booth/abc"

    def refuse(*args):
        raise site.LampError(said)

    monkeypatch.setattr(site, "request", refuse)
    assert cli.main(["env", "submit"]) == 1
    out, err = capsys.readouterr()
    assert not out and said in err


def test_site_and_store_do_not_share_credentials(folder, monkeypatch):
    where = site.store.Endpoints(account=site.site(), store=site.site())
    site.store.save_token("a" * 43, where)
    monkeypatch.setenv("PAI_STORE_TOKEN", "b" * 43)
    with pytest.raises(site.LampError):
        site.credential()
    site.store.save_token("c" * 43, site.site_account())
    assert site.credential() == "c" * 43
    monkeypatch.setattr(site, "request", lambda *args: {})
    assert cli.main(["logout"]) == 0
    assert site.store.saved_token(where)[0] == "a" * 43
    assert site.store.kept_token(where)[0] == "b" * 43


def test_failed_replace_cleans_up_new_credential(folder, monkeypatch):
    site.store.save_token("x" * 43, site.site_account())

    def fail(*args):
        raise OSError("write failed")

    monkeypatch.setattr(site.store.os, "replace", fail)
    with pytest.raises(OSError):
        site.store.save_token("y" * 43, site.site_account())
    assert site.credential() == "x" * 43
    assert [p.name for p in (folder / ".config").iterdir()] == ["store.json"]

@pytest.mark.parametrize("value", ["", "x" * 20 + "\n", "x" * 21])
def test_login_reads_one_piped_code_without_console_or_browser(folder, monkeypatch, capsys, value):
    import io
    monkeypatch.setattr(site.sys, "stdin", io.StringIO(value + "ignored" if "\n" in value else value))
    monkeypatch.setattr(site.getpass, "getpass", lambda *_: pytest.fail("console read"))
    monkeypatch.setattr(site.webbrowser, "open", lambda *_: pytest.fail("browser opened"))
    calls = []

    def request(method, path, code):
        calls.append((method, path, code))
        return {"handle": "tester", "token": "a" * 43}

    monkeypatch.setattr(site, "request", request)
    result = cli.main(["login", "--json"])
    valid = value.endswith("\n")
    assert (result == 0) == valid
    assert calls == ([("POST", "/api/cli/token", "x" * 20)] if valid else [])
    out, err = capsys.readouterr()
    assert "x" * 20 not in out + err and "a" * 43 not in out + err


@pytest.mark.parametrize("dry", [True, False])
def test_submit_after_removing_local_robot(folder, monkeypatch, dry):
    marker = dict(name="photo-booth", kind="lamp", robot_name="former", robot_id="a" * 32)
    (folder / ".pai-env.json").write_text(json.dumps(marker))
    monkeypatch.setattr(site, "credential", lambda: "fake")
    calls = []

    def request(method, path, token, body=None):
        calls.append(method)
        return dict(status="done", run_id="abc", score=1, reasons=[], rank=1)

    monkeypatch.setattr(site, "request", request)
    assert cli.main(["env", "submit"] + (["--dry-run"] if dry else [])) == 0
    assert bool(calls) != dry
    assert cli.main(["env", "submit", "--robot", "former", "--dry-run"]) != 0


def test_submit_rejects_nested_projects(folder):
    nested = folder / "other"
    nested.mkdir()
    (nested / ".pai-env.json").write_text("{}")
    with pytest.raises(ValueError, match="nested environment"):
        site.pack(folder)

def test_kept_run_without_a_score_is_not_a_failed_run(folder, monkeypatch, capsys):
    monkeypatch.setattr(site, "credential", lambda: "t" * 43)
    monkeypatch.setattr(site.time, "sleep", lambda _: None)
    answers = iter([dict(status="running", run_id="run9"),
                    dict(status="failed", run_id="run9", kept=True, error="The judge could not be reached, so this run has no score yet.")])
    monkeypatch.setattr(site, "request", lambda *args: next(answers))
    assert cli.main(["env", "submit"]) == site.KEPT == cli.KEPT == 4
    assert cli.UNREACHABLE == 3          # 3 stays "the robot can't be reached"
    out, err = capsys.readouterr()
    assert not out
    assert "The run plays on the site in real time. It can take ten minutes or more." in err
    assert "Your run is kept, with no score yet: the judge did not answer. Its page: http://127.0.0.1:8800/photo-booth/run9" in err
    assert "pai: " not in err


def test_kept_run_in_json_prints_the_answer_and_exits_4(folder, monkeypatch, capsys):
    monkeypatch.setattr(site, "credential", lambda: "t" * 43)
    kept = dict(status="failed", run_id="run9", kept=True, error="no score yet")
    monkeypatch.setattr(site, "request", lambda *args: kept)
    assert cli.main(["env", "submit", "--json"]) == 4
    out, err = capsys.readouterr()
    assert json.loads(out) == kept and "ten minutes" not in err


def test_failed_run_without_the_kept_field_exits_1_and_points_to_the_page(folder, monkeypatch, capsys):
    monkeypatch.setattr(site, "credential", lambda: "t" * 43)
    monkeypatch.setattr(site.time, "sleep", lambda _: None)
    # A site that does not say "kept" (or says anything but true) is a failed run, whatever its words.
    for flag in ({}, dict(kept=False), dict(kept="yes")):
        answers = iter([dict(status="running", run_id="run9"),
                        dict(status="failed", run_id="run9", error="The judge could not be reached, so this run has no score yet.", **flag)])
        monkeypatch.setattr(site, "request", lambda *args, answers=answers: next(answers))
        assert cli.main(["env", "submit"]) == 1
        err = capsys.readouterr().err
        assert "The judge could not be reached" in err
        assert "Open http://127.0.0.1:8800/photo-booth/run9 to see what happened." in err and "Score it again" not in err
        assert "Your run is kept" not in err


def test_failed_run_with_no_run_id_has_no_link_to_point_to(folder, monkeypatch, capsys):
    monkeypatch.setattr(site, "credential", lambda: "t" * 43)
    monkeypatch.setattr(site, "request", lambda *args: dict(status="failed", error="The site is busy."))
    assert cli.main(["env", "submit"]) == 1
    err = capsys.readouterr().err
    assert "No run ID received" in err and "Open " not in err


class Clock:
    """A clock the waiting loop and its retries share: sleeping moves it."""
    def __init__(self):
        self.now = 0.0
        self.slept = []

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


def waiting(monkeypatch, replies):
    """`pai env submit` against a site whose POST starts a run and whose status requests give `replies` in turn
    (an exception is raised); returns the requests made and the clock."""
    import types
    clock = Clock()
    monkeypatch.setattr(site, "time", types.SimpleNamespace(monotonic=clock.monotonic, sleep=clock.sleep))
    monkeypatch.setattr(site, "credential", lambda: "t" * 43)
    made, replies = [], iter(replies)

    def request(method, path, token, body=None):
        made.append(method)
        if method == "POST":
            return dict(status="running", run_id="run9")
        reply = next(replies)
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(site, "request", request)
    return made, clock


def test_one_dropped_status_request_is_asked_again(folder, monkeypatch, capsys):
    made, clock = waiting(monkeypatch, [site.Trouble("Could not reach the site."), site.Trouble("again"),
                                        dict(status="done", run_id="run9")])
    assert cli.main(["env", "submit"]) == 0
    out, err = capsys.readouterr()
    assert out == "Your run has been played. Watch it here.\nhttp://127.0.0.1:8800/photo-booth/run9\n"
    assert err.count("Connection lost; your run goes on. Trying again…") == 1      # once per spell of trouble
    assert made == ["POST", "GET", "GET", "GET"]                                    # the POST is never repeated
    assert clock.slept[:3] == [2, 1, 2]                                             # the wait, then a growing pause


def test_a_long_drop_ends_with_the_link_after_two_minutes(folder, monkeypatch, capsys):
    made, clock = waiting(monkeypatch, [site.Trouble("Could not reach the site.")] * 60)
    assert cli.main(["env", "submit"]) == 1
    err = capsys.readouterr().err
    assert err.count("Connection lost; your run goes on. Trying again…") == 1
    assert "Could not reach http://127.0.0.1:8800 for 2 minutes. Your run goes on: open http://127.0.0.1:8800/photo-booth/run9 to watch it later." in err
    assert made.count("POST") == 1 and 120 <= clock.now < 160


def test_a_sign_in_that_expired_is_not_asked_again(folder, monkeypatch, capsys):
    made, _ = waiting(monkeypatch, [site.LampError("Your sign-in expired. Run pai login and open the run link above.")])
    assert cli.main(["env", "submit"]) == 1
    out, err = capsys.readouterr()
    assert "Your sign-in expired" in err and "Connection lost" not in err
    assert made == ["POST", "GET"]


def test_a_site_error_response_is_asked_again_and_a_refusal_is_not(folder, monkeypatch, capsys):
    # request() turns a 5xx into Trouble (asked again) and a 4xx into a plain LampError (not asked again).
    made, _ = waiting(monkeypatch, [site.Trouble("Could not reach the site."), dict(status="done", score=1, run_id="run9")])
    assert cli.main(["env", "submit", "--json"]) == 0
    out, err = capsys.readouterr()
    assert json.loads(out)["score"] == 1                                            # stdout is the answer alone
    assert "Connection lost" in err
    made, _ = waiting(monkeypatch, [site.LampError("There is no such run.")])
    assert cli.main(["env", "submit"]) == 1 and made == ["POST", "GET"]


def test_the_request_marks_a_5xx_and_a_dropped_connection_as_trouble_and_a_401_as_not(monkeypatch):
    import http.client
    seen = {}

    class Response:
        def __init__(self, code, body=b"{}"):
            self.status, self.body = code, body

        def read(self, _):
            return self.body

    class Connection:
        def __init__(self, *a, **k):
            pass

        def request(self, *a, **k):
            if seen["code"] == "drop":
                raise ConnectionResetError

        def getresponse(self):
            return Response(seen["code"] if isinstance(seen["code"], int) else 200, seen.get("body", b'{"error": "no"}'))

        def close(self):
            pass

    monkeypatch.setattr(site.http.client, "HTTPConnection", Connection)
    monkeypatch.setenv("PAI_SITE_URL", "http://127.0.0.1:8800")
    for code, trouble in ((500, True), ("drop", True), (401, False), (404, False)):
        seen["code"] = code
        with pytest.raises(site.LampError) as caught:
            site.request("GET", "/api/submit/photo-booth/run9", "t" * 43)
        assert isinstance(caught.value, site.Trouble) is trouble, code
    seen.update(code=404, body=b"<html>Not Found</html>")     # a 4xx that is not JSON (a proxy's own page): not asked again
    with pytest.raises(site.LampError) as caught:
        site.request("GET", "/api/submit/photo-booth/run9", "t" * 43)
    assert not isinstance(caught.value, site.Trouble) and "HTTP 404" in str(caught.value)
    seen.update(code=500, body=b'{"error": "no"}')
    with pytest.raises(site.LampError) as caught:        # the POST that submits: never Trouble, never asked again
        site.request("POST", "/api/submit?environment=photo-booth", "t" * 43, b"zip")
    assert not isinstance(caught.value, site.Trouble)


@pytest.mark.parametrize("code, body, said", [
    (400, b'{"detail": "This code expired. Run pai login --site again."}', "This code expired. Run pai login again."),
    (400, b'{"error": "Bad code.", "detail": "ignored"}', "Bad code."),
    (401, b'{"detail": "no"}', "Run pai login and paste a new code."),
    (404, b"<html>Not Found</html>", "Site returned HTTP 404"),
    (422, b"[1]", "Site returned HTTP 422"),
])
def test_a_refusal_says_the_sites_word_once_and_is_not_trouble(monkeypatch, code, body, said):
    class Response:
        status = code

        def read(self, _):
            return body

    class Connection:
        def __init__(self, *a, **k):
            pass

        def request(self, *a, **k):
            pass

        def getresponse(self):
            return Response()

        def close(self):
            pass

    monkeypatch.setattr(site.http.client, "HTTPConnection", Connection)
    monkeypatch.setenv("PAI_SITE_URL", "http://127.0.0.1:8800")
    for method, path in (("POST", "/api/cli/token"), ("GET", "/api/rooms/x")):
        with pytest.raises(site.LampError) as caught:
            site.request(method, path, "t" * 43)
        assert str(caught.value) == said and not isinstance(caught.value, site.Trouble)


def test_upload_guard(folder):
    fake = "sk-" + "x" * 36
    (folder / ".env.local").write_text(fake)
    (folder / ".env").write_text(fake)
    with zipfile.ZipFile(io.BytesIO(site.pack(folder))) as archive:
        assert not any(".env" in name for name in archive.namelist())
    (folder / "code.py").write_text("pass\n# " + fake)
    with pytest.raises(ValueError) as failure:
        site.pack(folder)
    assert "code.py:2:" in str(failure.value)
    assert fake not in str(failure.value)


def test_submit_refuses_before_request(folder, monkeypatch, capsys):
    fake = "0123456789aBcDeFgHiJkLmN"
    (folder / "main.py").write_text(f'pass\nMY_KEY = "{fake}"')
    monkeypatch.setattr(site, "credential", lambda: "fake")
    monkeypatch.setattr(site, "request", lambda *a, **kw: pytest.fail("attempted upload"))
    assert cli.main(["env", "submit"]) != 0
    output = capsys.readouterr()
    assert "main.py:2:" in output.err and fake not in output.err + output.out


def test_regular_names_and_examples_can_be_uploaded():
    from hashlib import sha256
    from pathlib import Path
    from pai.upload_guard import credential_error

    text = ("desk_lamp_brightness_level = 3\ntask_queue_length_limit = 4\n"
            "def ask_the_judge_again_politely(): pass\nrisk_assessment_threshold = 0.5\n"
            f'cache_key = "{sha256(b"example").hexdigest()}"')
    assert credential_error("main.py", text.encode()) is None
    examples = list((Path(__file__).resolve().parents[1] / "examples").glob("*.py"))
    assert examples
    for path in examples:
        assert credential_error(path.name, path.read_bytes()) is None


def test_personal_voice_key_is_refused_even_without_a_prefix(folder, monkeypatch):
    from pai.upload_guard import credential_error

    key = "example-personal-voice-value"
    monkeypatch.setenv("ELEVENLABS_API_KEY", key)
    (folder / "notes.txt").write_text(key)
    with pytest.raises(ValueError, match="possible credential") as failure:
        site.pack(folder)
    assert key not in str(failure.value)
    error = credential_error(f"{key}.txt", b"plain")
    assert error and key not in error
