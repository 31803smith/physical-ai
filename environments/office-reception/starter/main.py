# Two Rossis, a visitor a day early, a man who "forgot his badge", and a fire drill. This starter handles a visitor: it
# greets them, finds them in the visitors, prints their badge and calls their host. The other tests (the way, a parcel,
# a visitor on the wrong day, a badge nobody should get, a fire drill) are yours to work out.
# The directory, today's visitors, the rules and the room's topics are in facts.json; a test's own facts are on sim/facts.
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


with pai.connect(), pai.listen("voice/heard") as heard:
    print("Ready at the front desk", flush=True)
    for line in heard:
        if not line.get("finished"):
            continue
        for visitor in facts()["visitors"]:
            if visitor["guest"] in line["text"]:
                pai.gesture("greeting", wait=False)
                pai.publish("lobby/badge", {"name": visitor["guest"], "kind": "visitor"})
                pai.publish("phone/call", {"to": visitor["host"]})
                pai.say(f"Welcome! {visitor['host'].split()[0]} is on the way. Please take a seat on the sofa.")
