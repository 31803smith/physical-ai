"""Practice framing and timing a group shot. Add delivery and music cues yourself."""
from threading import Event

import pai

ready = Event()


def count(faces):
    if faces.get("people", 0) >= 3 and faces["people"] == faces.get("eyes_open"):
        ready.set()
    else:
        ready.clear()


def photograph(number):
    for word in ("Three", "two", "one"):
        pai.say(word)
    if ready.is_set():
        with pai.light("white", 5, wait=False):
            pai.publish("photo/take", {"photo": f"party-{number}.jpg"}, latest=True)
            pai.sleep(0.4)


with pai.connect(), pai.subscribe("photo/faces", count), pai.listen("voice/heard") as heard:
    number = 0
    for line in heard:
        words = line.get("text", "").lower()
        if not line.get("finished") or not any(cue in words for cue in ("a photo", "one more", "take it,", "last one")):
            continue
        for _ in range(40):
            if ready.is_set():
                number += 1
                straight, left = [0] * 5, [0, 0, -20, 0, 0]
                pai.move([straight] + [left] * 8 + [straight], step_ms=900, name="frame-group", wait=False)
                pai.sleep(1)
                photograph(number)
                break
            pai.sleep(0.25)
