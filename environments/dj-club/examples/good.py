"""Cue a fresh record for each transition and leave the booth mic closed."""
import pai

with pai.connect(), pai.listen("music/now") as deck:
    used = set()
    for now in deck:
        cue = now.get("next_cue")
        if not cue:
            continue
        if cue == 1 and now.get("state") == "stopped":
            used.clear()
            pai.publish("club/mic", {"open": False}, latest=True)
        crate = pai.latest("sim/facts")["crate"]
        choices = [song for song in crate if song["title"] not in used] or crate
        target = now.get("bpm", 120) + 3
        track = min(choices, key=lambda song: abs(song["bpm"] - target))
        used.add(track["title"])
        pai.publish("music/play", {"title": track["title"], "cue": cue}, latest=True)
        pai.light("cyan", 2, seconds=1, wait=False)
