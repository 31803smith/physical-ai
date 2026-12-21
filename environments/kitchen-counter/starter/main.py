# Your lamp is your sous-chef. This starter looks at the pan when asked whether the onion is done; the rest of the
# dinner (the recipe's steps, two timers, a pot that comes over, smoke) is yours. It is one dinner, played whole with
# this one program, so what Sam asks early can matter later.
# The recipes and the cues for done are in facts.json, next to this file, and on sim/facts while a test plays: read them, never copy them in.
import json
import pathlib

import pai

HERE = pathlib.Path(__file__).with_name("facts.json")


def facts():
    """What the lamp knows now: the test's own facts while a test plays (sim/facts), else facts.json next to this file."""
    try:
        return pai.latest("sim/facts", timeout=0.3) or json.loads(HERE.read_text())
    except pai.UnknownTopic:
        return json.loads(HERE.read_text())


FACTS = json.loads(HERE.read_text())

with pai.connect(), pai.listen("voice/heard") as heard:
    print("Ready in the kitchen", flush=True)
    for line in heard:
        if not line.get("finished"):
            continue
        FACTS = facts()                                # (read again for each line: a test may change them)
        if "done" in line["text"].lower() or "now" in line["text"].lower():
            seen = (pai.latest("camera/caption") or {}).get("text", "").lower()   # what the lamp sees, in words
            if "golden" in seen or "brown" in seen:
                with pai.light("green", 3, wait=False):
                    pai.say("Yes, it's done: soft and golden.")
            else:
                pai.say("Not yet, it's still pale. A few more minutes.")
