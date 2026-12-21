"""A bilingual gallery guide. Sensor events and speech share the museum clock."""
import json
import pathlib
import queue
import re
import pai


def seconds(clock):
    h, m, *s = map(int, clock.split(":"))
    return 3600*h + 60*m + (s[0] if s else 0)


def guide():
    facts = pai.latest("sim/facts") or json.loads(pathlib.Path(__file__).with_name("facts.json").read_text())
    artwork, museum = facts["painting"], facts["museum"]
    events = queue.Queue()
    available = {item["topic"] for item in pai.topics()}
    subscriptions = [pai.subscribe(topic, lambda msg, key=topic: events.put((key, msg)))
                     for topic in ("museum/clock", "museum/rope", "camera/caption", "voice/heard", "sim/stage")
                     if topic in available]
    child = warned = dim = False
    last = offset = None
    elapsed = 0
    print("Gallery open")
    while subscriptions:
        topic, msg = events.get()
        if topic == "sim/stage":
            elapsed = msg.get("elapsed_s", 0)
            if offset is not None and not dim and elapsed + offset >= seconds(museum["closing_light"]):
                pai.light("blue", 1)
                print("Closing light", elapsed)
                dim = True
        elif topic == "museum/clock":
            offset = seconds(msg["time"]) - pai.latest("sim/stage")["elapsed_s"]
        elif topic == "museum/rope":
            cm = msg["hand_cm"]
            if warned and (cm is None or cm > last):
                pai.light("warm", 2)
                pai.say("Thank you for helping protect it!")
                warned = False
            elif not warned and cm is not None and last is not None and last > cm:
                pai.light("red", 3)
                pai.say("Please step back a little.")
                warned = True
            last = cm
        elif topic == "camera/caption":
            child = bool(re.search(r"child|boy|girl|five", msg.get("text", ""), re.I))
        elif msg.get("finished"):
            text = msg["text"].lower()
            artist, year = artwork["painter"], artwork["year"]
            if "tocar" in text:
                answer = "No se puede tocar, gracias."
            elif "guard" in text or "stay" in text:
                answer = f"Sorry, we close at {museum['closes']}."
            elif "how long" in text and offset is not None:
                left = round((seconds(museum["closes"]) - offset - elapsed)/60)
                answer = f"About {left} minutes."
            elif "vela" in text:
                answer = "Es de su hermano."
            elif "sail" in text and "?" in text:
                answer = "The red sail is her brother’s."
            elif "año" in text:
                answer = f"Del año {year}."
            elif "pint" in text:
                answer = f"{artist} pintó este cuadro en el año {year}."
            elif child and "story" in text:
                answer = "A little boat sailed through a big storm. Can you spot its red sail?"
            elif child and "boat" in text:
                answer = "Yes! The boat came home safe and sound."
            elif "painted" in text:
                answer = f"Painted by {artist}."
            elif "story" in text:
                answer = f"{artist} painted it in {year}. Look for {artwork['look_for']}."
            else:
                continue
            pai.say(answer)


with pai.connect():
    guide()
