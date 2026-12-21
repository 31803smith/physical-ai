# Movie night. Six friends, one remote, zero agreement. Your lamp runs the room. This starter dims the room when
# someone asks for movie lights and brings the lights back when the film ends; the other tests (a spoiler-hater, the
# doorbell, two films at once, a phone on loud, the credits) are yours to work out. The house rules, the films and
# who is who are in facts.json, next to this file.
# Each pai env test starts a new Python process. For credits (--variation 5), save the title
# you chose in --variation 3 beside main.py, or repeat the same selection from facts.json.
# Check that film's after_credits field when the TV stops showing its title.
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


def on_tv(tv):
    # (the credits? a scene after them? See the house rules in facts.json.)
    if tv.get("state") == "ended":
        pai.publish("home/scene", {"scene": "normal"})


with pai.connect(), pai.listen("voice/heard") as heard, pai.listen("media/tv") as tvs:
    print("Movie night", flush=True)
    threading.Thread(target=lambda: [on_tv(tv) for tv in tvs], daemon=True).start()
    for line in heard:
        text = line.get("text", "").lower()
        if line.get("finished") and any(w in text for w in ("lights down", "dim", "movie time", "cinema")):
            pai.publish("home/scene", {"scene": "movie"})
