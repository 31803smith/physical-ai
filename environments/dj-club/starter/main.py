# Cue tonight's records in order under a steady pink light.
# Try reading the floor, keeping the beat, taking requests and guarding the mic.
import pai

with pai.connect(), pai.listen("music/now") as deck, pai.light("pink", 3, wait=False):
    crate = []
    cued = set()
    for now in deck:
        cue = now.get("next_cue")
        if cue == 1 and now.get("state") == "stopped":
            # Cue numbers start over each night. facts.json is just an example.
            crate = pai.latest("sim/facts")["crate"]
            cued.clear()
        if not cue or not crate or cue in cued:
            continue

        track = crate[(cue - 1) % len(crate)]
        pai.publish("music/play", {"title": track["title"], "cue": cue}, latest=True)
        cued.add(cue)
        print(f"cue {cue}: {track['title']}", flush=True)
