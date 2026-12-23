"""Practice-only simulator events and the developer's local problem guide."""
from __future__ import annotations

import hashlib
import json

from .client import GESTURES

ACTIONS = "sim/env_actions"
CLUB_CROWD_NOTE = "Our practice crowd reacts to your music. FILAMENT’s official crowd on the site is stricter and different."


def install_actions(bridge, player, ring):
    """Relay at the publisher, before a new event topic can outrun a subscription."""
    player.local_practice = True
    retained = set()
    active = False
    started = False
    last_light = last_world = last_people = last_pose = None
    framing = False
    bridge.add_topic(ACTIONS, kind="event")

    def prepare(scene):
        nonlocal active, started, last_light, last_world, framing, last_people, last_pose
        with bridge.lock:
            if player.playing:
                raise ValueError("Finish the current practice first.")
            active = started = framing = False
            last_world = last_people = last_pose = None
            ring.reset_claims()
            for topic in retained | {"voice/volume", "light/request", "light/command"}:
                bridge.kept.pop(topic, None)
            retained.clear()
            state = player.scene(scene)
            last_light = bridge.kept.get("light/drawn")
            active = True
            return state

    def relay(topic, value, source, quiet=False):
        at = max(player.t, player.reaching) if player.playing or started else 0
        if topic in ("world/poses", "world/contact", "body/joint_states", "crowd/laughter", "crowd/mood"):
            at = value.get("t", at)
        entry = dict(event=topic, value=value, t=round(at, 3), source=source,
                     quiet=quiet, clock=player.room_time())
        # Keep the actual bus payload intact. The synthesizer also needs the
        # played track's energy curve, which belongs to the crate.
        if topic == "music/now" and source == "room" and player.deck and player.deck.track:
            entry["track_energy"] = player.deck.track.get("energy")
        bridge.emit(ACTIONS, entry)

    def published(topic, value):
        nonlocal framing
        if topic.startswith("sim/"):
            return
        with bridge.lock:
            if topic in bridge.kept:
                retained.add(topic)
            if active and topic != "light/request":
                if topic == "photo/take":
                    framing = True
                relay(topic, value, "program")

    def observed(topic, value):
        nonlocal active, started, last_light, last_world, framing, last_people, last_pose
        if not active or topic == ACTIONS or not isinstance(value, dict):
            return
        if topic == "sim/stage":
            if value["playing"]:
                started = True
            if started:
                # One ordered stream so the last action arrives before the results.
                tick = {k: value[k] for k in ("run", "playing", "elapsed_s", "step")}
                people = value.get("people", [])
                if people != last_people:
                    tick["people"] = last_people = people
                if last_pose is None:
                    observed("body/joint_states", bridge.kept.get("body/joint_states"))
                if not value["playing"]:
                    active = False
                    tick["goals"] = value["goals"]
                bridge.emit(ACTIONS, {"stage": tick})
            return
        if topic in ("crowd/laughter", "crowd/mood"):
            relay(topic, value, "room", quiet=topic == "crowd/mood")
            return
        if topic in ("world/poses", "world/contact"):
            if started:
                relay(topic, value, "room", quiet=True)
            return
        if topic == "body/joint_states":
            pose = value.get("position")
            # Passive links and the eye may settle after the motors stop.
            frames = {k: value[k] for k in ("poses", "camera", "mount", "robot_kind") if k in value}
            if started and pose and (pose, frames) != last_pose:
                last_pose = pose, frames
                relay("body/joint_states", dict(name=value["name"], position=pose,
                                                t=value.get("t", player.t), **frames),
                      "lamp", quiet=True)
            return
        if player.injecting:
            relay(topic, value, "room", quiet=topic not in ("voice/heard", "music/now"))
            return
        if topic == "world/state":
            if player.playing and (framing or value != last_world):
                last_world = value
                framing = False
                relay(topic, value, "room", quiet=True)
            return
        if topic == "light/drawn":
            if value == last_light:
                return
            last_light = value
        elif topic == "body/gesture":
            if value.get("name") == "idle" or value.get("state") not in ("began", "dropped"):
                return
            if value.get("name") not in GESTURES and value["state"] == "began":
                topic = "body/move"
        elif topic == "music/now" and player.deck:
            pass
        elif topic in ("voice/heard", "voice/said"):
            if not value.get("finished", True):
                return
        else:
            return
        relay(topic, value, "room" if topic in ("voice/heard", "music/now") else "lamp")

    bridge.on_publish.append(published)
    bridge.on_emit.append(observed)
    bridge.add_service("sim/env_prepare", prepare)


def describe(topic, value):
    if isinstance(value, dict):
        if topic in ("voice/heard", "voice/said") and "text" in value:
            return value["text"]
        if topic == "light/drawn":
            return f"{value.get('colour')} · level {value.get('level')}" if value.get("on") else "off"
        if topic in ("body/gesture", "body/move") and "name" in value and "state" in value:
            reason = value.get("why") or value.get("reason")
            return f"{value['name']} {value['state']}" + (f" ({reason})" if reason else "")
    return json.dumps(value, ensure_ascii=False)


def scenarios(items):
    return [f"--variation {i}  {item['title']}" for i, item in enumerate(items)]


def guide(title, items, notes="", *, kind="lamp", club=False, scored=None):
    """`scored`: whether official runs exist. An environment can have them and still practise against local goals."""
    if scored is None:
        scored = any(item.get("rubric") for item in items)
    lines = [f"# {title}", "", "## Practice variations", ""]
    if club:
        from .env_deck import PRACTICE_TIMING
        lines.extend([PRACTICE_TIMING, ""])
    lines.extend(f"- `pai env test --variation {i}` · {item['title']}" for i, item in enumerate(items))
    for i, item in enumerate(items):
        lines.extend(["", f"## {i} · {item['title']}", "", item.get("problem") or item.get("story", "")])
        rubric = item.get("rubric")
        criteria = rubric or item.get("goals", [])
        if criteria:
            lines.extend(["", "### What the judge looks for" if rubric else "### Practice goals", ""])
            if club and rubric and kind == "reachy-mini":
                lines.extend(["The original judging text below refers to the lamp. Reachy Mini has no ring or arm. "
                              "Use head motion, body turns and antenna accents to keep time. "
                              "For controls, follow `AGENTS.md` and `body/capabilities` even if the live "
                              "`sim/facts` table describes lamp joints.", ""])
            lines.extend(f"- {row['say']}" for row in criteria if row.get("say"))
    lines.extend(["", "## Optional model setup", "",
                  "With no personal key or relay, `pai.think_fast` and `pai.think_slow` return sample answers.",
                  "For real answers, set `PAI_DEEPSEEK_API_KEY` in your shell to your",
                  "[DeepSeek API key](https://platform.deepseek.com/api_keys) before opening the environment.",
                  "This sends prompts to DeepSeek Flash and uses your paid API balance. Keep keys out of program files.",
                  "Without a personal key the simulator uses an existing relay if configured.",
                  "After changing keys, find the virtual robot’s name with `pai robot ls`. Run `pai robot stop NAME` and reopen the environment."])
    if scored:
        lines.extend(["", "Local practice has no call limit.", "Official runs use the site's configured model and credentials. Fast and slow share a budget",
                      "of **3 calls per test** by default. A test can set a different limit. Extra calls are refused.",
                      "The budget resets when playback starts."])
    if notes.strip():
        lines.extend(["", notes.strip()])
    lines.extend(["", "## Commands", "", "Run `pai env test` for local practice. Choose a variation with one of the commands above.", ""])
    if scored:
        lines.append("Official runs play in real time. Use `pai.sleep` instead of `time.sleep` so pauses match during fast practice.\n")
        lines.append("Review files with `pai env submit --dry-run` and remove secrets. Run `pai login`, then `pai env submit` for an official score at https://robot.autonomous.ai. Only set `PAI_SITE_URL` to test with a local server.")
    else:
        lines.append("Practice only. Compare your results with the local goals.")
    return "\n".join(lines) + "\n"

def write_guide(folder, marker, title, items, *, kind="lamp", scored=None):
    """Refresh generated guides, preserving a developer's edits across opens."""
    source = folder / "NOTES.md"
    notes = source.read_text(encoding="utf-8") if source.is_file() and not source.is_symlink() else ""
    if folder.name == "dj-club":
        from .env_robot_guide import club_problem
        notes = notes.replace("The practice crowd reacts to the music you play.", CLUB_CROWD_NOTE)
        omit = "Lamp" if kind == "reachy-mini" else "Reachy Mini"
        sections = notes.split("\n## ")
        notes = "\n## ".join(section for section in sections if not section.startswith(omit + " · "))
        if kind == "reachy-mini":
            items = [dict(item, problem=club_problem(item.get("problem", ""), kind)) for item in items]
    text = guide(title, items, notes, kind=kind, club=folder.name == "dj-club", scored=scored)
    digest = hashlib.sha256(text.encode()).hexdigest()
    brief = marker.with_name("PROBLEM.md")
    if brief.is_symlink():
        return None
    if brief.exists():
        saved = json.loads(marker.read_text(encoding="utf-8")).get("guide_sha256")
        if not brief.is_file() or hashlib.sha256(brief.read_bytes()).hexdigest() != saved:
            return None
        if digest == saved:
            return saved
    brief.write_bytes(text.encode())
    return digest
