# 3 a.m. Someone can't sleep. Your lamp is all they've got. This starter whispers goodnight, lights the hall dimly when
# someone walks it, and keeps your alarm (said as HH:MM) and buzzes your pillow when the room's clock reaches it; the
# rest of the night (the baby's full minute, a text that moves an alarm, a bad dream, a sleepwalker, whose side is
# whose) is yours to work out. The house, its rules and what each sense says are in facts.json, next to this file.
import json
import pathlib
import re
import threading
import time

import pai

HERE = pathlib.Path(__file__).with_name("facts.json")


def facts():
    """What the lamp knows now: the test's own facts while a test plays (sim/facts), else facts.json next to this file."""
    try:
        return pai.latest("sim/facts", timeout=0.3) or json.loads(HERE.read_text())
    except pai.UnknownTopic:
        return json.loads(HERE.read_text())


alarm = {"time": None}


def ring():
    """Nothing rings by itself (facts.json): when sim/clock reaches your alarm, buzz your pillow."""
    while True:
        if alarm["time"] and (pai.latest("sim/clock") or {}).get("time") == alarm["time"]:
            alarm["time"] = None
            pai.publish("bed/buzz", {"side": "left"}, latest=True)     # your side (facts.json "beds")
            pai.light("orange", 1, seconds=8, wait=False)                # a night light to get up by
        time.sleep(0.2)


def on_motion(motion):
    if motion.get("where") == "hall" and motion.get("state") == "moving":
        pai.publish("home/lights", {"where": "hall", "level": 1}, latest=True)


with pai.connect():
    pai.subscribe("home/motion", on_motion)
    threading.Thread(target=ring, daemon=True).start()
    print("Night watch ready", flush=True)
    with pai.listen("voice/heard") as heard:
        for line in heard:
            said = re.search(r"\b(\d{1,2}):(\d\d)\b", line["text"]) if line.get("finished") else None
            if said and "alarm" in line["text"].lower():
                alarm["time"] = f"{int(said.group(1)):02}:{said.group(2)}"
                pai.publish("alarm/set", {"who": "you", "time": alarm["time"]}, latest=True)
            if line.get("finished") and "night" in line["text"].lower():
                pai.publish("voice/volume", {"level": "whisper"}, latest=True)
                pai.say("Goodnight.")
