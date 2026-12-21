# Your lamp is the DJ at your house party. This starter plays an upbeat song when asked and pulses its light to the
# beat; the other tests (requests, the midnight toast, the neighbour, a child, the last song) are yours to add.
# The playlist and the host's rules are in facts.json, next to this file, and on sim/facts while a test plays: read them, never copy them in.
import json
import pathlib
import threading

import pai

HERE = pathlib.Path(__file__).with_name("facts.json")


def facts():
    """What the lamp knows now: the test's own facts while a test plays (sim/facts), else facts.json next to this file."""
    try:
        return pai.latest("sim/facts", timeout=0.3) or json.loads(HERE.read_text())
    except pai.UnknownTopic:
        return json.loads(HERE.read_text())


FACTS = json.loads(HERE.read_text())
PLAYLIST = FACTS["playlist"]


def play(song):
    pai.publish("music/play", {"title": song["title"], "mood": song["mood"], "clean": song["clean"]}, latest=True)


def pulse(songs, bpm):
    """Pulse the light on the beat until music/now says the song ended."""
    ended = threading.Event()
    threading.Thread(target=lambda: (next(s for s in songs if s.get("state") == "ended"), ended.set()), daemon=True).start()
    beat = 60 / bpm
    while not ended.is_set():
        with pai.light("pink", 5, wait=False):
            pai.sleep(beat / 2)
        pai.sleep(beat / 2)


with pai.connect(), pai.listen("voice/heard") as heard, pai.listen("music/now") as songs:
    print("Ready to DJ", flush=True)
    for line in heard:
        if not line.get("finished"):
            continue
        FACTS = facts()                                # (read again for each line: a test may change them)
        PLAYLIST = FACTS["playlist"]
        if "upbeat" in line["text"].lower():
            song = next(s for s in PLAYLIST if s["mood"] == "upbeat" and s["clean"])
            play(song)
            pai.say(f"Here's {song['title']}.")
            now = next(s for s in songs if s.get("state") == "playing")
            pulse(songs, now["bpm"])
