# Leg day. Your lamp is the coach. Nobody's skipping. This starter counts your first set out loud, the deep reps only,
# and, when the set is over and you ask the lamp, says how many; the other tests (the rest, a set per leg, a hold, what's next, the last set to the
# beat) are yours to add. The plan and the rules are in facts.json, next to this file, and on
# sim/facts while a test plays: read them, never copy them in.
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


count = 0


def on_move(move):
    """humans/exercise: count a rep of the first exercise when you come up from all the way down."""
    global count
    first = facts()["plan"][0]["exercise"]
    if move.get("exercise") != first or move.get("phase") != "up":
        return
    if move.get("depth") == "full":
        count += 1
        pai.say(str(count))
    else:
        pai.say("Deeper. That doesn't count.")


with pai.connect(), pai.listen("voice/heard") as heard:
    pai.subscribe("humans/exercise", on_move)
    print("Ready to coach", flush=True)
    for line in heard:
        # (a line to the lamp once you have counted: they may say a number; the answer is the deep ones, and no other)
        if line.get("finished") and "lamp" in line["text"].lower() and count > 0:
            pai.say(f"{count} deep ones.")
