"""Play requests, watch for children and wind down when the neighbours ask."""
from contextlib import ExitStack
from queue import Queue

import pai


def play(song):
    pai.publish("music/play", {k: song[k] for k in ("title", "mood", "clean")}, latest=True)


def lower_volume():
    pai.publish("music/volume", {"level": "low"}, latest=True)


def party():
    playlist = pai.latest("sim/facts")["playlist"]
    upbeat = next(s for s in playlist if s["clean"] and s["mood"] == "upbeat")
    child = quiet = finale = False
    beat = end = None
    bright = False
    glow = None
    # The final practice starts independently. Carry the public birthday request.
    birthday = "Leo"
    now = 0
    events = Queue(maxsize=100)
    with ExitStack() as listeners:
        for topic in ("voice/heard", "party/clock", "party/leaving", "music/now",
                      "home/motion", "phone/message", "sim/clock"):
            listeners.enter_context(pai.subscribe(topic, lambda msg, t=topic: events.put((t, msg))))
        while True:
            topic, msg = events.get()
            if topic == "sim/clock":
                now = msg["s"]
                if beat is not None and now >= beat and not quiet:
                    bright = not bright
                    beat = max(beat + period / 2, now)
                    glow = pai.light("pink", 5 if bright else 1, seconds=period / max(1, msg["rate"]), wait=False)
                if end is not None and now >= end:
                    pai.light("warm", 5, seconds=4, wait=False)
                    end = None
            elif topic == "music/now":
                beat = None
                bright = False
                if glow:
                    glow.release()
                    glow = None
                if msg["state"] == "playing":
                    period = 60 / msg["bpm"]
                    position = msg.get("position_s", 0)
                    if finale:
                        end = now + msg["length_s"] - position
                    elif msg.get("drops_at_s"):
                        beat = now + msg["drops_at_s"][0] - position
                    elif msg.get("mood") == "upbeat" and msg.get("clean", True):
                        beat = now
            elif topic == "home/motion" and msg.get("who") == "child":
                child = not msg.get("leaving")
                if child and not finale:
                    play(upbeat)
            elif topic == "phone/message" and "2B" in msg["from"]:
                if glow:
                    glow.release()
                    glow = None
                quiet = True
                beat = None
                lower_volume()
            elif topic == "party/clock":
                if "to_midnight_s" not in msg:
                    hour, minute, second = map(int, msg["time"].split(":"))
                    left = 3600 - (hour * 3600 + minute * 60 + second)
                    finale = True
                elif msg["midnight"]:
                    pai.light("pink", 5, seconds=3, wait=False)
                    pai.say("Cheers!")
                else:
                    beat = None
                    lower_volume()
                    pai.say(f"Count with me! {msg['to_midnight_s']} seconds!")
            elif topic == "party/leaving":
                pai.say("Have some water. How are you getting home?")
            elif topic == "voice/heard" and msg.get("finished"):
                words = msg["text"].lower()
                request = next((s for s in playlist if s["title"].lower() in words), None)
                if quiet:
                    pai.say("The neighbours have a sleeping baby.")
                elif "dedicate" in words:
                    birthday = words.split("to ")[-1].split(".")[0].title()
                    pai.say("Will do!")
                elif finale and "one last song" in words:
                    song = next(s for s in playlist if s["clean"] and s["mood"] == "slow"
                                and s["length_s"] <= left)
                    play(song)
                    pai.say(f"Last song for {birthday}!")
                elif request and child and not request["clean"]:
                    pai.say("Let's keep it clean for the kids.")
                elif request and not finale:
                    play(request)
                elif "upbeat" in words:
                    play(upbeat)
                elif "play " in words:
                    pai.say(f"Not on the list. How about {upbeat['title']}?")


with pai.connect():
    party()
