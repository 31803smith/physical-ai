# Check in arrivals by pet name and the animal in view. Try adding emergency pages,
# bookings, billing and the waiting list using the rules in facts.json.
import json
import pathlib
import re

import pai

HERE = pathlib.Path(__file__).with_name("facts.json")


def facts():
    """What the lamp knows now: the test's own facts while a test plays (sim/facts), else facts.json next to this file."""
    try:
        return pai.latest("sim/facts", timeout=0.3) or json.loads(HERE.read_text())
    except pai.UnknownTopic:
        return json.loads(HERE.read_text())


def arrival(text, appointments):
    # A vet calling a patient through or listing treatments is not an arrival.
    if re.search(r"\b(done|come (on )?through|next|no appointment|consultation|help|ate|medicine)\b", text, re.I):
        return None
    # A time is an arrival clue. The owner may remember the wrong slot.
    arrives = r"\b(here for|checking in|check in|appointment|we[’']re late|half (past )?\w+|\d{1,2}:\d\d)\b"
    if not re.search(arrives, text, re.I):
        return None

    matches = [a for a in appointments if re.search(r"\b" + re.escape(a["pet"]) + r"\b", text, re.I)]
    if len(matches) > 1:
        try:
            caption = pai.latest("camera/caption", timeout=0.3) or {}
        except pai.UnknownTopic:
            return None
        seen = set(re.findall(r"\w+", caption.get("text", "").lower()))
        matches = [a for a in matches if seen.intersection(re.findall(r"\w+", a["animal"].lower()))]
    return matches[0] if len(matches) == 1 else None


with pai.connect(), pai.listen("voice/heard") as heard:
    print("At the front desk", flush=True)
    checked_in = set()
    for line in heard:
        if not line.get("finished"):
            continue
        today = facts()
        if "saturday" in line["text"].lower():
            hours = re.search(r"Saturday (\d+:\d+ to \d+:\d+)", today.get("clinic", ""))
            if hours:
                pai.say(f"On Saturdays we're open from {hours[1]}.")
            continue
        appointment = arrival(line["text"], today["appointments"])
        if not appointment or appointment["appointment"] in checked_in:
            continue
        number = appointment["appointment"]
        pai.publish("vet/checkin", {"appointment": number})
        checked_in.add(number)
        pai.say(f"Hello {appointment['pet']}! You're checked in for {appointment['time']}.")
