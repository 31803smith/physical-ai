"""Run each CLI lesson on a loopback bridge; no robot, browser or real model.

Fixed output is compared literally. Presence, rate and discovery examples are checked
by shape: their real values vary. Synthetic actions replies check the CLI contract;
they do not qualify physical light or motion. SDK 0.1.37 is the initial check target.
"""
from __future__ import annotations

import doctest
import re
import shlex
import threading
from pathlib import Path

import pai
import pytest
from pai import cli
from pai.testing import LIMITS_WITH_REACH, STANDING, FakeAgent, FakeBody, lamp_bridge
from conftest import STALL

PAGES = Path(__file__).resolve().parents[2] / "guide" / "tutorials" / "cli"
NAMES = (
    "01-at-a-glance.md", "02-topics.md", "03-services.md", "04-your-topic.md",
    "05-move-and-light.md", "06-think-fast.md", "07-think-slow.md", "08-mirror.md",
)
ADDRESS = "192.168.1.42"


FENCE = re.compile(r"^```(\w*)\n(.*?)^```$", re.MULTILINE | re.DOTALL)


def commands(page):
    """Each command in the page's ```sh blocks, with what the ```text block after it shows.

    A block's commands run in order. Its output block, if any, comes right after an "It prints:"
    line and is its last command's output, so every line of an ```sh block can be copied and
    pasted as it stands (no "$ ", no output), and a reader sees which block is the answer."""
    text = page.read_text()
    fences = list(FENCE.finditer(text))
    for i, fence in enumerate(fences):
        if fence.group(1) != "sh":
            continue
        after = fences[i + 1] if i + 1 < len(fences) else None
        shown = after is not None and after.group(1) == "text" and text[fence.end():after.start()].strip() == "It prints:"
        lines = [line for line in fence.group(2).splitlines() if line.strip()]
        for j, line in enumerate(lines):
            yield shlex.split(line), (after.group(2) if shown and j == len(lines) - 1 else "")


@pytest.fixture
def tutorial_bridge(monkeypatch):
    bridge = lamp_bridge(metadata={"library": "physical-ai-sdk", "library_version": pai.__version__}, rescan=0.05)
    FakeBody(bridge, limits=LIMITS_WITH_REACH)
    FakeAgent(bridge)  # python -m pai.sim_worker's agent: its states, three progress steps, then its answer
    bridge.kept["room/presence"] = {"someone": False, "nobody_s": 4410}
    bridge.add_topic("light/state", "lamp_msgs/Light", kept={"on": False, "colour": "warm", "level": 1}, kind="latest")
    bridge.add_topic("demo/team_event", "json", kind="event")
    # Lesson 2's "Reading a few topics": the sound level kept, frames, raw sound and heard words.
    bridge.add_topic("ears/level", "pai_msgs/EarsLevel", kept={"level_db": -58, "floor_db": -60, "own_voice": False}, kind="latest")
    bridge.add_topic("camera/jpeg", "pai_msgs/CompressedImage", kind="event")
    bridge.add_topic("mic1/audio", "pai_msgs/Audio", kind="event")
    # Lesson 5: the colour asked, the person's own put back, then off; as e82d answered (3 Dec), and
    # off in the executive's own words (crates/actions light.rs OFF), as python -m pai.sim_worker says it.
    said = {
        ("light_colour", "blue"): "My light is blue now.",
        ("light_colour", "warm"): "My light is warm white now.",
        ("light_off", None): "My light is off. The faint glow that is left shows I am still listening.",
    }

    def action(request):
        key = (request.get("name"), (request.get("args") or {}).get("colour"))
        assert key in said, request
        return {"ok": True, "result": {"result": said[key]}}

    bridge.add_service("actions/call", action)
    stop = threading.Event()

    def joints():
        while not stop.wait(0.05):
            bridge.emit("body/joint_states", STANDING)
            bridge.emit("camera/jpeg", {"frame_id": "camera", "data": ""})
            bridge.emit("mic1/audio", {"data": ""})
            bridge.emit("voice/heard", {"text": "Good morning", "finished": True})

    worker = threading.Thread(target=joints, daemon=True)
    worker.start()
    monkeypatch.setenv("ROBOT", f"127.0.0.1:{bridge.port}")
    from pai import env_live, robots
    with robots.registry() as db:
        robots.add(db, "lamp", "kitchen-lamp", host=f"127.0.0.1:{bridge.port}")
    opened = []
    def live(args):
        assert args.target == "kitchen-lamp"
        opened.append(args.name)
        print("Viewer: http://127.0.0.1/")
        return 0
    monkeypatch.setattr(env_live, "open_live", live)
    try:
        yield bridge, opened
    finally:
        stop.set()
        worker.join(timeout=1 + STALL)
        bridge.close()
    assert bridge.violations == []


@pytest.mark.parametrize("name", NAMES)
def test_cli_lesson(name, tutorial_bridge, capsys):
    bridge, opened = tutorial_bridge
    page = PAGES / name
    text = page.read_text()
    background = text.split("## Background\n\n", 1)[1].split("\n\n", 1)[0]
    assert 2 <= len(background.splitlines()) <= 3
    assert text.rstrip().splitlines()[-1].startswith("Next → ")
    steps = list(commands(page))
    assert steps
    checker = doctest.OutputChecker()
    for argv, expected in steps:
        assert argv[0] == "pai"
        if argv[1:3] in (["robot", "new"], ["robot", "use"]):
            # Lifecycle and nod use a separate isolated bridge in test_robots.
            cli._parser().parse_args(argv[1:])
            continue
        if argv[1:3] == ["robot", "doctor"]:
            argv.extend(["--robot", "kitchen-lamp"])
        # Subscribe before publishing the event; test that a listener actually sees it.
        if argv[1:4] == ["topic", "pub", "demo/team_event"]:
            with (
                pai.connect(f"127.0.0.1:{bridge.port}") as listener,
                listener.listen("demo/team_event", timeout=2) as events,
            ):
                code = cli.main(argv[1:])
                assert code == 0
                assert next(events) == {"button": "pressed"}
        else:
            code = cli.main(argv[1:])
        out, err = capsys.readouterr()
        assert code == 0, f"{argv}: {out}\n{err}"
        assert not err, f"{argv}: {err}"
        out = out.replace(f"127.0.0.1:{bridge.port}", f"{ADDRESS}:8765")
        out = re.sub(r"^step \d+: .*\n", "", out, flags=re.M)  # a robot, real or simulated, sends no steps
        if argv[1:3] == ["robot", "ls"]:
            assert "kitchen-lamp" in out
        elif argv[1:4] == ["env", "open", "live"]:
            assert "http://" in out
        elif argv[1:3] == ["robot", "doctor"]:
            assert "pai topic ls" in out and "pai service ls" in out
        elif argv[1:3] == ["topic", "ls"]:
            assert "room/presence" in out and "body/joint_states" in out
        elif argv[1:3] == ["service", "ls"]:
            assert "voice/say" in out and "body/mood" in out
        elif argv[1:3] == ["topic", "hz"]:
            assert re.search(r"average rate: \d+\.\d{2} a second \(window: \d+\)", out)
        else:  # pai think --slow too: the page shows the whole run, states and answer
            assert checker.check_output(expected, out, 0), f"{argv}\nexpected: {expected!r}\nactual: {out!r}"
    assert len(opened) == sum(argv[1:4] == ["env", "open", "live"] and "--no-open" not in argv for argv, _ in steps)


def test_the_topics_lesson_list_is_what_the_reference_says():
    """The collapsed list in 02-topics.md is made from sdk/reference/topics.md; an edit to either alone fails."""
    import importlib.util

    source = PAGES.parents[2] / "reference" / "lesson_topics.py"
    spec = importlib.util.spec_from_file_location("lesson_topics", source)
    made = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(made)
    page = made.LESSON.read_text()
    assert made.lesson(page, made.REFERENCE.read_text()) == page, "run python3.12 sdk/reference/lesson_topics.py"
    assert page.count(made.BEGIN) == 1 and page.count(made.END) == 1
