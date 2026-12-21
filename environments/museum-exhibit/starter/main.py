# Don't. Touch. The painting. This starter tells the painting's story when a visitor asks, in English; the other
# tests (Spanish, a wandering hand, a five-year-old, two at once, closing time) are yours to work out.
# The painting, the museum's rules and what the camera says are in facts.json, next to this file.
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
PAINTING = FACTS["painting"]

with pai.connect(), pai.listen("voice/heard") as heard:
    print("Guiding", flush=True)
    for line in heard:
        if line.get("finished"):
            FACTS = facts()                            # (read again for each line: a test may change them)
            PAINTING = FACTS["painting"]
        if line.get("finished") and "story" in line["text"].lower():
            pai.say(f"{PAINTING['painter']} painted it in {PAINTING['year']}. Look for {PAINTING['look_for']}.")
