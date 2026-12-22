import base64
from concurrent.futures import ThreadPoolExecutor
import io
import json
from types import SimpleNamespace

from pai import comedy_voice as cv, sim_browser, sim_relay


def test_contract():
    assert set(cv.VOICES) == {"baxter", "elara", "eldrin", "talia"}
    assert cv.choice("../custom") == cv.DEFAULT
    assert cv.choice({}) == cv.DEFAULT
    budget = cv.Budget()
    assert budget.admit("baxter", " a ")
    assert budget.admit("baxter", "a")
    assert budget.admit("talia", "a")
    assert budget.chars == 2
    assert budget.admit("elara", "😄" * 1798)
    assert not budget.admit("elara", "x")
    budget = cv.Budget()
    for i in range(20):
        assert budget.admit("eldrin", str(i))
    assert not budget.admit("eldrin", "20")
    assert budget.admit("eldrin", "19")


def test_viewer_only_claims_spoken_words_once_without_arbitrary_relay_requests():
    calls = []
    def speech(text, *, voice):
        calls.append((text, voice))
        if text == "error":
            raise RuntimeError("timeout")
        return b"\x00\x01" * 50

    page = sim_browser.Browser()
    stage = page.comedy = cv.Stage(SimpleNamespace(on_emit=[]), SimpleNamespace(speech=speech))
    assert stage.tag({"text": "ordinary"}) is None
    scene = {"name": "comedy-club", "comedian_voice": "talia"}
    stage.observe("sim/scene", scene)
    assert page._speech(dict(voice="talia", text="invented")) == {"line": None}
    line = stage.tag({"text": "  Hi there!  "})
    assert line["voice"] == "talia"
    with ThreadPoolExecutor(6) as pool:
        results = list(pool.map(page._speech, [line] * 12))
    assert len(calls) == 1
    for result in results:
        assert base64.b64decode(result["pcm"]) == b"\x00\x01" * 50
        assert result["rate"] == 24000
    stage.observe(cv.TOPIC, dict(voice="elara"))
    page._speech(stage.tag(line))
    assert calls[-1] == ("Hi there!", "elara")
    failed = stage.tag({"text": "error"})
    for _ in range(2):
        assert page._speech(failed) == {"line": None}
    assert len(calls) == 3
    stage.observe("sim/scene", scene)
    assert not stage.budget.lines
    page._speech(stage.tag(line))
    assert len(calls) == 3
    stage.observe("sim/scene", {"name":"dj-club"})
    assert stage.tag(line) is None
    assert page._speech(line) == {"line": None}


def test_existing_relay_keeps_ordinary_lamp_settings():
    calls = []
    relay = sim_relay.Relay("dummy", "http://localhost:8800")
    def respond(request, timeout):
        calls.append((request.full_url, json.loads(request.data)))
        return io.BytesIO(b"\x00\x01")
    relay._open = respond
    relay.speech("ordinary")
    assert calls[0][0] == relay.speech_url
    assert calls[0][1]["voice_settings"] == {"speed": 1.0}


def test_silent_practice_keeps_aliases_without_requesting_audio(monkeypatch):
    from pai import sim_voice

    monkeypatch.setenv("PAI_SIM_SPEAKER", "silent")
    emitted = []
    bridge = SimpleNamespace(on_emit=[], emit=lambda topic, value: emitted.append(value))
    page = sim_browser.Browser()
    relay = SimpleNamespace(speech=lambda *a, **kw: (_ for _ in ()).throw(AssertionError("silent")))
    stage = page.comedy = cv.Stage(bridge, relay)
    sim_voice.speak(bridge, relay, io.StringIO(), page)
    stage.observe("sim/scene", {"comedian_voice": "elara"})
    bridge.emit("voice/said", {"text": "One"})
    stage.observe("comedy/voice", {"voice": "talia"})
    bridge.emit("voice/said", {"text": "Two"})
    assert [line["voice"] for line in emitted] == ["elara", "talia"]
    assert page._speech(emitted[0]) == {"line": None}
    stage.observe("sim/scene", {"name": "dj-club"})
    bridge.emit("voice/said", {"text": "Three"})
    assert emitted[-1] == {"text": "Three"}


def test_developer_voice_is_local_and_never_uses_the_relay(monkeypatch, capsys, caplog):
    monkeypatch.setenv("PAI_RELAY_KEY", "fake-relay")
    monkeypatch.setenv("PAI_RELAY_URL", "https://example.invalid")
    monkeypatch.delenv("ELEVENLABS_API_KEY", raising=False)
    assert cv.local_voice() is None
    assert "ELEVENLABS_API_KEY" in sim_relay.SECRET_NAMES
    monkeypatch.setenv("ELEVENLABS_API_KEY", "fake-personal")
    renderer = cv.local_voice()
    calls = []

    def respond(request, timeout):
        calls.append(request)
        if len(calls) > 1:
            raise OSError("fake-personal")
        return io.BytesIO(b"ab")

    renderer._open = respond
    services = {}
    bridge = SimpleNamespace(on_emit=[], on_publish=[], on_leave=[], add_service=services.__setitem__)
    stage = cv.Stage(bridge, renderer)
    monkeypatch.setattr(sim_browser, "can_render", lambda: False)
    sim_browser.install(bridge, None, comedy=stage)
    stage.observe("sim/scene", {"comedian_voice": "talia"})
    ask = services["sim/speech"]
    assert ask(stage.tag({"text": "one"})) == {"pcm": "YWI=", "rate": 24000}
    assert calls[0].full_url == f"https://api.elevenlabs.io/v1/text-to-speech/{cv.VOICES['talia']}/stream?output_format=pcm_24000"
    assert calls[0].get_header("Xi-api-key") == "fake-personal"
    assert ask(stage.tag({"text": "two"})) == {"line": None}
    output = capsys.readouterr()
    assert "fake-personal" not in output.out + output.err + caplog.text
    assert "fake-personal" not in repr(renderer)
