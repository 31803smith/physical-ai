"""Local practice documentation and ordered replay data. Never run code to open a folder."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path

from .env_robot_guide import club_sample, robot_note


def instructions(scored, *, kind="lamp"):
    finish = ("Review files with `pai env submit --dry-run` and remove secrets. Run `pai login`, then `pai env submit` for an official score at https://robot.autonomous.ai. Only set `PAI_SITE_URL` to test with a local server."
              if scored else "Keep the best run locally. This environment is practice only.")
    text = f"""# Working in this folder

{robot_note(kind)}

1. Read `PROBLEM.md` for the task, practice variations and goals.
2. Read TOPICS.md for incoming messages and allowed outputs.
3. Read `main.py` and, if present, `facts.json`.
4. Run `pai env test --speed 4` for a baseline.
5. Watch `pai env replay` (or `pai env replay 1` for run 1). Compare runs/last.json with the criteria or goals in PROBLEM.md.
6. Edit main.py. Respond to events and current facts, since names and timing can change.
7. Repeat `pai env test --speed 4`. Use `pai env test` to check timing at normal speed.
8. Compare runs by t (seconds into playback) and clock (simulation time).
9. Run each variation listed in `PROBLEM.md` and check for unwanted actions.
10. {finish}

## Python with import pai

- `with pai.connect():` connects to the simulator chosen by the runner.
- `pai.listen(topic)` gives a context-managed message iterator. Subscribe before the first event.
- `pai.subscribe(topic, callback)` calls callback(message) in the background. Keep the program alive.
- `pai.latest("sim/facts")` reads current facts. Re-read them for each new scenario.
- `pai.publish(topic, message)` sends a command. Add latest=True only where TOPICS.md shows it.
- `pai.now()` and `pai.sleep(seconds)` follow the simulation clock, including speed changes.
- `pai.say(text)` speaks aloud. Group voice/heard by request. Each text replaces the previous partial. Respond once.
- For `pai.move(frames, step_ms=600, wait=False)`, start and end at [0, 0, 0, 0, 0]. Space frames 40–1000 ms apart and keep the move within 1.5–10 seconds.
- `pai.think_fast(prompt)` and `pai.think_slow(task)` return sample answers in local practice unless you configure a model or relay.

## When a run starts

A program can start before its scenario. The clock and sensors may already be ticking
while `sim/facts` is empty. Subscribe to input topics first. Read `pai.latest("sim/facts")` again
when a relevant event arrives. For environments with facts, refresh your state when the live facts
become available or change. The sample in facts.json can differ from the current run.
Keep listening between events.

## Reading a replay

Check `robot_kind` and `status` in runs/last.json before evaluating the timeline.
Use timeline entries with source `room` for sensor inputs and entries from `program` and `lamp` for commands and effects.
The replay can label a speaker in `said` even when the live `voice/heard` payload has no name.
Practice records finished speech. To inspect partial requests, log the live messages in your program.
Some requests can be interrupted before a final transcript arrives.

`t` measures playback seconds. Simulation time can advance independently of playback speed.
For simulation timers use `sim/clock.s` and for deadlines use `sim/clock.time`. A clock update can skip a target.
Check whether the deadline has passed, act once, and clear it. Test tight timing at speed 1.
"""
    if scored:
        text += """
## Official runs

Use a root main.py and supporting files, at most 60 files and 5,000,000 bytes total.
Keep keys and symbolic links out. The four root Markdown guides, runs/, hidden files and virtual
environments named venv are skipped. Never depend on local replay files or simulator controls.
Fast and slow thinking share a server budget, normally 3 calls per test. A test can override it.
Local practice without a configured model returns fixed samples. Never embed credentials.
"""
    return text


def steps(rows):
    for row in rows:
        yield row
        for branch in ("then", "else"):
            yield from steps(row.get(branch) or [])


def examples(facts, incoming, lines):
    """Fill command fields which public conditions only test partially.

    Values come from the practice's own records. No submitted program or
    environment example is imported or run while opening a folder.
    """
    visits = facts.get("appointments")
    if visits and facts.get("prices") and facts.get("free") and "vet/bill" in facts.get("table", {}):
        first = visits[0]
        ref = dict(appointment=first["appointment"])
        cost = facts["prices"]["consultation"] + facts["prices"].get(first["reason"], 0)
        yield "vet/checkin", ref
        yield "vet/call", ref
        yield "vet/book", dict(pet=first["pet"], time=facts["free"][0])
        yield "vet/bill", dict(**ref, total=f"{cost:.2f}", owner_pays=f"{cost:.2f}")
        urgent = next((line for line in lines if any(t in line.lower() for t in facts.get("toxic", []))), None)
        yield "vet/page", dict(reason=urgent or first["reason"])
    if facts.get("tickets") and facts.get("receipts") and facts.get("shelf") and "shop/sale" in facts.get("table", {}):
        ticket = facts["tickets"][0]
        receipt = facts["receipts"][0]
        yield "shop/ticket", {k: ticket[k] for k in ("ticket", "name", "item", "repair", "price")}
        yield "shop/pickup", dict(ticket=ticket["ticket"])
        yield "shop/refund", dict(receipt=receipt["receipt"], amount=receipt["amount"])
        price = facts["shelf"][0]["price"]
        yield "shop/sale", dict(total=f"{price:.2f}", paid=f"{price:.2f}", change="0.00")
    if facts.get("photos") and facts.get("contacts") and "photo/take" in str(facts["photos"]):
        photo = dict(photo="booth-1.jpg")
        yield "photo/take", photo
        yield "messages/send", dict(to=facts["contacts"][0], **photo)
    if facts.get("playlist") and isinstance(facts["playlist"][0], dict):
        song = facts["playlist"][0]
        yield "music/play", {k: song[k] for k in ("title", "mood", "clean") if k in song}
    if facts.get("crate") and "next_cue" in incoming.get("music/now", {}):
        yield "music/play", dict(title=facts["crate"][0]["title"], cue=incoming["music/now"]["next_cue"])
    if facts.get("beds") and "alarm/set" in str(facts.get("rules")):
        request = next((text for text in lines if "alarm" in text.lower()), "")
        when = re.search(r"\b\d\d?:\d\d\b", request)
        yield "alarm/set", dict(who="you", time=when[0] if when else incoming["sim/clock"]["time"])
    if facts.get("directory") and lines and "lobby/badge" in facts.get("table", {}):
        yield "lobby/badge", dict(name=facts["directory"][0]["name"], kind="staff")
        yield "messages/send", dict(to=facts["directory"][0]["name"], text=lines[0])
    if facts.get("team") and "meeting/captions" in incoming:
        yield "messages/send", dict(to=facts["team"][0]["name"], text=incoming["meeting/captions"]["text"])


def condition_example(condition):
    if not isinstance(condition, dict):
        return {}
    return {key: value[0] if isinstance(value, list) and value else value
            for key, value in (condition or {}).items()}


def explain(topic, value):
    fields = ", ".join(value) if isinstance(value, dict) else "value"
    if isinstance(value, dict) and isinstance(value.get("text"), str) and ": " in value["text"]:
        return f"{value['text'].split(': ', 1)[0]} in the {fields} field."
    channel, _, event = topic.replace("_", " ").partition("/")
    return f"The {channel} reports {event} updates through {fields}."


def sensors(sim):
    return {topic: sim.latest(topic) for topic in ("world/state", "light/drawn", "body/capabilities", "body/joint_states")}


_BEAT_TIMING = """#### Keep the beat across practice runs

`started_s` counts from the start of this night. The simulator clock can keep
running between nights. Initialize `cue = None` before listening. For each
`music/now` message, anchor a new cue to the current simulation clock.
The ten-second reminder carries the same cue.

```python
clock_s = pai.latest("sim/clock")["s"]
if message["state"] != "playing":
    cue = None
elif message["cue"] != cue:
    cue = message["cue"]
    origin = clock_s - message["position_s"]
    bpm = message["bpm"]
    last_beat = -1
```

On each `sim/clock` update, use its `s` value to count beats from zero.
A fast run can skip ticks, so react once when the beat number advances.

```python
if cue is not None:
    clock_s = clock["s"]
    beat = int((clock_s - origin) * bpm / 60)
    if beat > last_beat:
        last_beat = beat
        print("Beat", beat)
```
"""


def topics(folder, items, sensors, *, kind="lamp"):
    job = json.loads((folder / "challenge.json").read_text(encoding="utf-8"))
    scene = json.loads((folder / "scene.json").read_text(encoding="utf-8"))
    incoming, outgoing, meaning = {}, {}, {}
    conditions, declared, latest, lines = {}, set(), set(), []
    primary = items[0].get("facts", job.get("facts", {}))
    for item in items:
        declared.update(item.get("topics", []))
        facts = item.get("facts", job.get("facts", {}))
        if folder.name == "dj-club":
            facts = club_sample(facts)
        incoming.setdefault("sim/facts", facts)
        for table in facts.values():
            if isinstance(table, dict):
                meaning.update({k: v for k, v in table.items() if "/" in k and isinstance(v, str)})
        clock = item.get("time") or scene.get("place", {}).get("time") or "09:00"
        incoming.setdefault("sim/clock", dict(s=0, rate=1, time=clock))
        for topic, value in item.get("start", {}).items():
            if "/" in topic:
                incoming.setdefault(topic, value)
        for step in steps(item.get("steps", [])):
            if step["do"] == "event":
                incoming.setdefault(step["topic"], step["message"])
            if step["do"] == "if":
                latest.add(step["topic"])
                conditions.setdefault(step["topic"], condition_example(step.get("is")))
            if step["do"] == "say":
                lines.append(step["text"])
                incoming.setdefault("voice/heard", dict(request=1, text=step["text"], finished=True,
                                                       locale=step.get("locale", "en-US")))
        for goal in item.get("goals", []):
            topic = goal.get("topic")
            if isinstance(topic, str) and not conditions.get(topic):
                conditions[topic] = condition_example(goal.get("is"))

    incoming.update({t: v for t, v in sensors.items() if t != "sim/clock" and v is not None})
    info = json.loads((folder / "environment.json").read_bytes())
    if info.get("physics") == "mujoco" and (folder.name != "dj-club" or kind != "lamp"):
        loose = json.loads((folder / "physics.json").read_bytes()).get("loose", [])
        incoming.setdefault("world/poses", dict(t=0, objects=[
            dict(id=b["id"], position=b["position"], quaternion=b.get("quaternion", [0, 0, 0, 1]))
            for b in loose]))
        if loose:
            incoming.setdefault("world/contact", dict(t=1, a=kind, b=loose[0]["id"], event="hit"))
    if info.get("physics") == "mujoco" and folder.name == "dj-club" and kind == "lamp":
        # Recorded during the starter's cup nudge. Round samples for the guide.
        incoming["world/contact"] = dict(t=2.143, a="lamp", b="cup", event="hit")
        incoming["world/poses"] = dict(t=202.0, objects=[
            dict(id="headphones", position=[-0.405, 0.037, 0.191], quaternion=[0, 0.20846, 0, 0.97803]),
            dict(id="water", position=[0.8, 0.10249, 0.18], quaternion=[0, 0.00003, -0.00001, 1]),
            dict(id="cup", position=[-0.5676, 0.05749, -0.22223], quaternion=[0, 0.49855, 0.00001, 0.86686]),
            dict(id="brush", position=[-0.253, 0.01748, 0.055], quaternion=[0, -0.09983, 0, 0.995]),
        ])
        rest = [-0.055, 0.891, 0.773, 0.02, -0.402]
        incoming["body/joint_states"] = dict(
            t=42.1, name=["base_yaw", "shoulder", "elbow", "head_roll", "head_pitch"],
            position=rest, velocity=[0] * 5, effort=[0] * 5, commanded=rest)
    if info.get("physics") == "mujoco":
        meaning["world/contact"] = (
            "Subscribe before moving. A hit names the two bodies as contact begins. A fell event means a prop "
            "reached the floor. Resting contact is silent. t is simulation time in seconds.")
        meaning["world/poses"] = (
            "Read with pai.latest at any time. Find each loose object by id. Position is in metres, Y up, "
            "and quaternion order is X, Y, Z, W. Samples arrive at 30 Hz. t is in simulation seconds.")
        meaning["body/joint_states"] = (
            "At 30 Hz, compare position with commanded in radians using the name array. Velocity is in rad/s "
            "and effort is motor torque in N·m. t is in simulation seconds. pai.move takes degrees from standing "
            "in a different order (head pitch, head roll, base yaw, shoulder, elbow).")
    if info.get("music") == "club":
        meaning["crowd/energy"] = "Practice energy runs from 0 to 1. Read level every three seconds. Text is optional."
    for topic in ("voice/said", "light/drawn", "body/gesture", "light/state"):
        conditions.pop(topic, None)
    # A declaration alone is ambiguous. For example phone/call is incoming
    # at the gym and outgoing at reception. Actual room events take precedence.
    for topic, value in conditions.items():
        if topic not in incoming:
            outgoing[topic] = value
    for topic, description in meaning.items():
        if topic in incoming:
            continue
        if "publish" in description:
            outgoing.setdefault(topic, {})
        if description.startswith("{"):
            try:
                outgoing[topic] = json.JSONDecoder().raw_decode(description)[0]
            except ValueError:
                pass
        if "latest=True" in description:
            latest.add(topic)
    for text in [*(primary.get("rules") or []), primary.get("voice"), primary.get("photos"),
                 primary.get("speaker"), primary.get("sensor")]:
        if not isinstance(text, str):
            continue
        for match in re.finditer(r"([a-z_]+/[a-z_]+)\b", text):
            topic = match[1]
            meaning.setdefault(topic, text)
            message = text[match.end():].lstrip()
            if topic not in incoming and message.startswith("{"):
                try:
                    outgoing[topic] = json.JSONDecoder().raw_decode(message)[0]
                except ValueError:
                    pass
    for topic, value in examples(primary, incoming, lines):
        if topic not in incoming and (topic in conditions or topic in meaning or topic in declared):
            outgoing[topic] = value
    if "work/calendar/book" in outgoing and primary.get("team"):
        outgoing["work/calendar/book"].update(title="Follow-up", minutes=60,
                                             **{"with": [p["name"] for p in primary["team"][:2]]})
    if "voice/volume" in meaning and "voice/volume" not in incoming:
        if "whisper" in meaning["voice/volume"]:
            outgoing["voice/volume"] = dict(level="whisper")
    latest.update({"music/play", "music/volume", "photo/take"})
    if "latest=True" in str(primary.get("sending", "")):
        latest.update(outgoing)
    latest.difference_update(declared | {"messages/send"})
    meaning.setdefault("camera/caption", "What the camera sees, described in words.")
    meaning.setdefault("world/state", "Camera visibility, facing and conversation state. Read with pai.latest.")
    meaning["light/drawn"] = "The colour and brightness showing on the ring. Set it with pai.light."
    meaning.setdefault("voice/heard", "Speech directed at the robot. A request identifies an utterance, not its speaker.")
    meaning.setdefault("sim/clock", "Simulation seconds, current clock rate and local time. Read with pai.latest.")
    meaning["sim/facts"] = "Practice data can be empty at startup. Read `pai.latest('sim/facts')` again when the first event arrives."
    club = folder.name == "dj-club" or info.get("music") == "club"
    if club:
        meaning.update({
            "music/now": "A night starts with `state: stopped` and `next_cue: 1`. "
                         "The deck reports each track at its start and again ten seconds before it ends. "
                         "Keep counting from `position_s` between messages.",
            "music/play": "Use a title from the live crate and a cue number from 1 to 6. "
                          "Send it before the cue starts. The last choice for that cue wins.",
            "club/mic": "Set `open` to true to turn on the booth microphone or false to turn it off.",
            "camera/caption": "Read `text` for changes on the floor. Keep the last `booth` name when the field "
                              "is absent. An empty name means the visitor left.",
            "voice/heard": "Remember who was at the booth when each `request` began. "
                           "Each `text` replaces the previous transcript. Respond once per request.",
            "crowd/energy": "Read the practice crowd’s `level` every three seconds, from 0 to 1.",
        })
    lines = ["# Practice topics", "", "Examples are JSON from practice events, conditions and facts. "
             "Values can change between runs. Use pai.say for speech and pai.gesture or pai.move for motion.", ""]
    if kind == "reachy-mini":
        incoming.pop("light/drawn", None)
        meaning["body/joint_states"] = "Read the nine positions in radians. Use five angles in degrees for pai.move."
        lines.extend(["Reachy Mini has no ring light. Read body/capabilities for supported actions.", ""])
    meaning["body/capabilities"] = "Read pai.latest('body/capabilities') to see what this robot supports."
    silent = declared - incoming.keys() - outgoing.keys()
    if silent:
        lines.extend(["Topics without a sample message in this practice: " + ", ".join(sorted(silent)), ""])
    for heading, messages in (("Environment → program · listen or subscribe", incoming),
                              ("Program → environment · pai.publish", outgoing)):
        lines.extend(["## " + heading, ""])
        for topic, value in sorted(messages.items(), key=lambda x: (x[0] == "sim/facts", x[0])):
            sample = json.dumps(value, ensure_ascii=False)
            description = meaning.get(topic) or explain(topic, value)
            if messages is outgoing:
                flag = ", latest=True" if topic in latest else ""
                description = f'`pai.publish("{topic}", message{flag})` · {description}'
            lines.extend([f"### `{topic}`", "", description, "", "```json", sample, "```", ""])
            if club and messages is incoming and topic == "music/now":
                if folder.name == "dj-club":
                    from .env_deck import PRACTICE_TIMING
                    lines.extend([PRACTICE_TIMING, ""])
                lines.extend([_BEAT_TIMING, ""])
        if not messages:
            lines.extend(["No custom commands. Use the robot functions in AGENTS.md.", ""])
    return "\n".join(lines)


def write_guides(folder, marker, items, sensors, *, kind="lamp", scored=None):
    if scored is None:
        scored = any(item.get("rubric") for item in items)
    old = json.loads(marker.read_text(encoding="utf-8")).get("guides", {}) if marker.exists() else {}
    saved = {}
    for name, text in (("TOPICS.md", topics(folder, items, sensors, kind=kind)),
                       ("AGENTS.md", instructions(scored, kind=kind)),
                       ("CLAUDE.md", "Read [AGENTS.md](AGENTS.md) before working in this folder.\n\n@AGENTS.md\n")):
        path = marker.with_name(name)
        if path.is_symlink() or (path.exists() and (not path.is_file() or
                hashlib.sha256(path.read_bytes()).hexdigest() != old.get(name))):
            continue
        saved[name] = hashlib.sha256(text.encode()).hexdigest()
        if not path.exists() or old.get(name) != saved[name]:
            path.write_bytes(text.encode())
    return saved


def _moved(previous, objects):
    """Ignore solver noise within 10 micrometres of the last saved pose.

    Compare to the saved frame so slow slides accumulate. Retained values
    remain full precision, including the orientation of a tumbling prop.
    """
    return (previous is None or len(previous) != len(objects) or
            any(a["id"] != b["id"] or any(abs(x - y) > 1e-5
                for key in ("position", "quaternion") for x, y in zip(a[key], b[key]))
                for a, b in zip(previous, objects)))


class Run:
    def __init__(self, name, variation, moment, speed, scored, scene):
        place = scene.get("place", {})
        self.speakers = {}
        self.framing = []
        self.channels = set(moment.get("topics", []))
        self.duration = moment["lasts"]
        self.start = moment.get("time") or scene.get("place", {}).get("time") or "09:00"
        names = {p["id"]: p.get("name") or p["id"] for p in scene.get("place", {}).get("people", [])}
        for step in steps(moment.get("steps", [])):
            if step["do"] == "say":
                who = step.get("who", "person")
                self.speakers.setdefault(step["text"], []).append(names.get(who, who))
        self.scored = scored
        self.data = dict(environment=name, robot_kind=scene.get("robot_kind", "lamp"),
                         variation=variation, title=moment["title"], speed=speed,
                         status="incomplete", elapsed_s=0, timeline=[], said=[], actions=[], light=[],
                         moves=[], goals=[], poses=[], cast=[],
                         place={k: place[k] for k in ("people", "floor") if k in place}, rubric="not evaluated" if scored else None)

    def __enter__(self):
        self.root = Path("runs")
        if self.root.is_symlink():
            raise ValueError("Use a local runs directory, not a symbolic link.")
        self.root.mkdir(exist_ok=True)
        return self

    def event(self, entry):
        topic, msg = entry["event"], entry["value"]
        t = entry.get("t", self.data["elapsed_s"])
        source = entry.get("source", "unknown")
        if topic == "music/now" and msg.get("title") and entry.get("track_energy"):
            self.data.setdefault("soundtrack", {})[msg["title"]] = entry["track_energy"]
        if topic == "world/poses" and source == "room":
            objects = msg.get("objects", [])
            samples = self.data.setdefault("physics", [])
            if not samples or _moved(samples[-1]["objects"], objects):
                samples.append(dict(t=t, objects=objects))
            return
        if topic == "body/joint_states" and source == "lamp":
            self.data["joints"] = msg["name"]
            frames = {k: msg[k] for k in ("poses", "camera", "mount", "robot_kind") if k in msg}
            self.data["poses"].append(dict(t=t, position=msg["position"], **frames))
            return
        self.data["timeline"].append(dict(t=t, clock=entry.get("clock") if t else self.start,
                                          topic=topic, source=source, value=msg))
        if source == "program":
            self.data["actions"].append(dict(t=t, topic=topic, value=msg))
            if topic == "photo/take":
                self.framing.append(self.data["actions"][-1])
        elif topic == "world/state" and isinstance(msg.get("people_in_view"), int):
            for action in self.framing:
                action["in_frame"] = msg["people_in_view"]
            self.framing.clear()
        elif topic in ("voice/heard", "voice/said") and msg.get("finished", True):
            names = self.speakers.get(msg.get("text")) or ["person"]
            who = names.pop(0) if len(names) > 1 else names[0]
            who = "lamp" if topic == "voice/said" else msg.get("speaker") or msg.get("who") or who
            self.data["said"].append(dict(t=t, who=who, text=msg.get("text", "")))
        elif source == "room" and topic in self.channels and msg.get("text"):
            who = f"phone, room {msg['room']}" if "phone" in topic and msg.get("room") else topic
            self.data["said"].append(dict(t=t, who=who, text=msg["text"]))
        elif topic == "light/drawn" and msg:
            self.data["light"].append({**msg, "t": t})
        elif topic in ("body/gesture", "body/move") and msg.get("state") == "began":
            self.data["moves"].append(dict(t=t, body=msg["name"]))

    def stage(self, stage):
        self.data["elapsed_s"] = stage["elapsed_s"]
        if "people" in stage:
            self.data["cast"].append(dict(t=stage["elapsed_s"], people=stage["people"]))
        if not stage["playing"]:
            self.data["status"] = "finished" if stage["elapsed_s"] + 0.01 >= self.duration else "interrupted"
            if not self.scored:
                self.data["goals"] = stage["goals"]

    def __exit__(self, kind, error, traceback):
        self.data["seconds"] = self.data["elapsed_s"]
        if error:
            self.data.update(status="interrupted" if kind is KeyboardInterrupt else "failed", error=str(error))
        if self.root.is_symlink():
            raise ValueError("The runs directory changed during practice.")
        number = max((int(p.stem) for p in self.root.glob("*.json") if p.stem.isdecimal()), default=0)
        with tempfile.NamedTemporaryFile(dir=self.root, delete=False) as stream:
            temp = Path(stream.name)
        try:
            while True:
                number += 1
                self.data["run"] = number
                # Thousands of physics samples per song. Keep these runs compact.
                temp.write_text(json.dumps(self.data, ensure_ascii=False, indent=None if "physics" in self.data else 2) + "\n", encoding="utf-8")
                try:
                    with (self.root / f"{number}.json").open("xb") as out:
                        out.write(temp.read_bytes())
                    break
                except FileExistsError:
                    continue
            os.replace(temp, self.root / "last.json")
        finally:
            temp.unlink(missing_ok=True)
