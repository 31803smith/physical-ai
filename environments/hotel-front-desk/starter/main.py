# Your lamp is the night receptionist at Hotel Tsuki. This starter checks a guest in, in their language; the rest of
# the night (the last bowl of ramen, a wake-up call that changes, two men named Tanaka, a loud room at dawn) is yours.
# It is one night, played whole with this one program, so what a guest asks early can matter at dawn.
# What the lamp knows is in facts.json, next to this file, and on sim/facts while a test plays: read it, never copy it in.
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


def booking_in(text):
    """Only handle arrivals. Leave replacement keys to a separate verification flow."""
    words = text.casefold()
    if any(cue in words for cue in ("card", "key", "lost", "カード", "鍵", "キー", "なくし")):
        return None
    if not any(cue in words for cue in ("check in", "check-in", "checking in", "i have a reservation",
                                        "i have a booking", "チェックイン", "予約してい", "予約した")):
        return None
    for b in FACTS["bookings"]:
        if any(name.lower() in text.lower() for name in [b["name"], *b.get("also", [])]):
            return b
    return None


with pai.connect(), pai.listen("voice/heard") as heard:
    print("Ready at the night desk", flush=True)
    for line in heard:
        if not line.get("finished"):
            continue                                   # let the guest finish
        FACTS = facts()                                # (read again for each line: a test may change them)
        text, japanese = line["text"], line.get("locale", "").startswith("ja")
        booking = booking_in(text)
        if booking:
            pai.gesture("greeting", wait=False)
            room = booking["room"]
            pai.say(f"こんばんは。お部屋は{room}号室です。" if japanese else f"Good evening, welcome to Hotel Tsuki. You're in room {room}.")
        elif "wi-fi" in text.lower():
            wifi = FACTS["wifi"]
            pai.say(f"Wi-Fiは {wifi['network']}、パスワードは {wifi['password']} です。" if japanese
                    else f"The network is {wifi['network']}, and the password is {wifi['password']}.")
