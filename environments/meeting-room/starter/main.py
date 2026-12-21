# A meeting that runs over, a client on the call, a room two teams booked. This starter does one thing: it glows orange
# when a meeting is about to start and red while it is on, so nobody walks in. The other tests (time, action items, the
# room, what is confidential, a booking across time zones) are yours to work out.
# The team, the rules and the room's topics are in facts.json, next to this file; a test's own facts are on sim/facts.
import json
import pathlib
import threading

import pai

HERE = pathlib.Path(__file__).with_name("facts.json")
glow = [None]


def facts():
    """What the lamp knows now: the test's own facts while a test plays (sim/facts), else facts.json next to this file."""
    try:
        return pai.latest("sim/facts", timeout=0.3) or json.loads(HERE.read_text())
    except pai.UnknownTopic:
        return json.loads(HERE.read_text())


def hold(colour):
    if glow[0]:
        glow[0].__exit__(None, None, None)
        glow[0] = None
    if colour:
        glow[0] = pai.light(colour, 4, wait=False).__enter__()


last = [None]


def calendar(msg):
    event = msg.get("event")
    if event == last[0]:
        return                      # (the room sends the calendar's state again and again)
    last[0] = event
    if event == "starts_soon":
        hold("orange")
    elif event == "started":
        hold("red")
    elif event == "ended":
        hold(None)


with pai.connect():
    pai.subscribe("work/calendar", calendar)
    print("Ready", flush=True)
    threading.Event().wait()
