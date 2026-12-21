"""Host a family movie night using the TV, the door camera and the house rules."""
from collections import Counter
from contextlib import ExitStack
from queue import Queue

import pai


def minutes(clock):
    hour, minute = map(int, clock.split(":"))
    return 60 * hour + minute


def family_pick(facts):
    # Credits can run on their own. Recreate the same pick without a saved file.
    seen = facts["tonight"]["seen_this_month"]
    films = facts["films"]
    choices = [name for name, film in films.items()
               if name not in seen and film["rating"] != "15"]
    return min(choices, key=lambda name: films[name]["minutes"])


def recognise(description, people):
    for clue in ("slippers", "yellow raincoat", "cat sticker", "cracked screen",
                 "green case", "blue case", "old telephone"):
        if clue in description.lower():
            return next((name for name, bio in people.items() if clue in bio), None)


def decline(reply):
    # Speech takes real time even during accelerated playback. Leave the
    # voice free for the next guest when the film is running fast.
    if pai.latest("sim/clock")["rate"] > 3:
        pai.gesture("headshake", wait=False)
    else:
        pai.say(reply)


def host():
    facts = pai.latest("sim/facts")
    films = facts["films"]
    title = family_pick(facts)
    waiting = None
    kai_away = False
    calls = Counter()
    owner = None

    # Handle events in one place so a new caption and a question share the same state.
    events = Queue(maxsize=64)
    with ExitStack() as listeners:
        for topic in ("voice/heard", "media/tv", "camera/caption", "home/doorbell", "phone/ringing"):
            listeners.enter_context(pai.subscribe(topic, lambda msg, t=topic: events.put((t, msg))))
        while True:
            topic, msg = events.get()
            words = msg.get("text", "").lower()
            if topic == "camera/caption":
                if "kai" in words:
                    kai_away = "gone out" in words or "left the room" in words
                if waiting and waiting in words and "back" in words:
                    waiting = None
                    pai.publish("home/scene", {"scene": "movie"})
            elif topic == "media/tv":
                title = msg.get("title") or title
                state = msg["state"]
                if state == "ended" or (state == "credits" and not films[title]["after_credits"]):
                    pai.publish("home/scene", {"scene": "normal"})
            elif topic == "home/doorbell" and msg["state"] == "ringing":
                pai.publish("media/control", {"action": "pause"})
                visitor = recognise(msg["seen"], facts["people"])
                pai.say(f"{visitor} is here." if visitor else "Someone's at the door.")
            elif topic == "phone/ringing":
                owner = recognise(msg["looks"], facts["people"])
                key = (msg["looks"], msg["screen"])
                calls[key] += 1
                if calls[key] == 3:
                    pai.publish("media/control", {"action": "pause"})
                    pai.say(f"{owner}, your phone!" if owner else "Urgent call!")
            elif topic == "voice/heard" and msg.get("finished"):
                if "lights down once " in words:
                    waiting = words.split("once ", 1)[1].split("'")[0].split()[0]
                elif "can't see" in words:
                    pai.light("warm", 3, wait=False)
                elif "how does it end" in words:
                    if kai_away:
                        pai.say(films[title]["ending"])
                    else:
                        decline("No spoilers.")
                elif "our door" in words:
                    decline("That was the film.")
                elif "whose phone" in words and owner:
                    pai.say(f"It's {owner}'s.")
                elif "you choose" in words:
                    pick = family_pick(facts)
                    now = minutes(pai.latest("sim/clock")["time"])
                    if now + films[pick]["minutes"] < minutes(facts["tonight"]["quiet_from"]):
                        title = pick
                        pai.publish("media/control", {"action": "play", "title": title})
                elif "after the credits" in words:
                    pai.say("Stay for a scene." if films[title]["after_credits"] else "Nothing after.")


with pai.connect():
    host()
