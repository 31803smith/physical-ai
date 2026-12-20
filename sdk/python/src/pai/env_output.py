"""Practice-only simulator events and the developer's local problem guide."""
from __future__ import annotations

import hashlib
import json

from .client import GESTURES

ACTIONS = "sim/env_actions"


def install_actions(bridge, player, ring):
    """Relay at the publisher, before a new event topic can outrun a subscription."""
    player.local_practice = True
    retained = set()
    active = False
    started = False
    last_light = None
    bridge.add_topic(ACTIONS, kind="event")

    def prepare(scene):
        nonlocal active, started, last_light
        with bridge.lock:
            if player.playing:
                raise ValueError("Finish the current practice first.")
            active = started = False
            ring.reset_claims()
            for topic in retained | {"voice/volume", "light/request", "light/command"}:
                bridge.kept.pop(topic, None)
            retained.clear()
            state = player.scene(scene)
            last_light = bridge.kept.get("light/drawn")
            active = True
            return state

    def published(topic, value):
        if topic.startswith("sim/"):
            return
        with bridge.lock:
            if topic in bridge.kept:
                retained.add(topic)
            if active and topic != "light/request":
                bridge.emit(ACTIONS, {"event": topic, "value": value})

    def observed(topic, value):
        nonlocal active, started, last_light
        if not active or topic == ACTIONS or not isinstance(value, dict):
            return
        if topic == "sim/stage":
            if value["playing"]:
                started = True
            if started:
                # One ordered stream so the last action arrives before the results.
                tick = {k: value[k] for k in ("run", "playing", "elapsed_s", "step")}
                if not value["playing"]:
                    active = False
                    tick["goals"] = value["goals"]
                bridge.emit(ACTIONS, {"stage": tick})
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
        elif topic == "music/now" and getattr(player, "deck", None):
            pass
        elif topic in ("voice/heard", "voice/said"):
            if not value.get("finished", True):
                return
        else:
            return
        bridge.emit(ACTIONS, {"event": topic, "value": value})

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


def guide(title, items, notes=""):
    scored = any(item.get("rubric") for item in items)
    lines = [f"# {title}", "", "## Scenarios", ""]
    lines.extend(f"- `pai env test --variation {i}` · {item['title']}" for i, item in enumerate(items))
    for i, item in enumerate(items):
        lines.extend(["", f"## {i} · {item['title']}", "", item.get("problem") or item.get("story", "")])
        rubric = item.get("rubric")
        criteria = rubric or item.get("goals", [])
        if criteria:
            lines.extend(["", "### What the judge looks for" if rubric else "### Practice goals", ""])
            lines.extend(f"- {row['say']}" for row in criteria if row.get("say"))
    if notes.strip():
        lines.extend(["", notes.strip()])
    lines.extend(["", "## Commands", "", "Run `pai env test` for local practice. Add `--variation N` to select a scenario.", ""])
    if scored:
        lines.append("Official runs play in real time. Use `pai.sleep` instead of `time.sleep` so pauses match during fast practice.\n")
        lines.append("Run `pai login --site` to sign in, then `pai env submit` for an official score.")
    else:
        lines.append("Practice only. This environment has no official score. "
                     "`pai login --site` and `pai env submit` are for scored environments.")
    return "\n".join(lines) + "\n"

def write_guide(folder, marker, title, items):
    """Refresh generated guides, preserving a developer's edits across opens."""
    source = folder / "NOTES.md"
    notes = source.read_text(encoding="utf-8") if source.is_file() and not source.is_symlink() else ""
    text = guide(title, items, notes)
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
