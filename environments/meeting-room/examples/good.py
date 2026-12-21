"""A meeting assistant driven by captions, calendar events and the room clock."""

import json
import pathlib
import re
import time

import pai

HERE = pathlib.Path(__file__).parent
facts = json.loads((HERE / "facts.json").read_text())
# A standalone practice starts with no previous call. The public example's
# Acme contact is introduced in the preceding practice. Live join events
# replace that entry, and other companies need a known contact.
contacts = {"Acme": "Lena Park"}
history = HERE / "contacts.json"
if history.exists():
    contacts.update(json.loads(history.read_text()))
guests = set()
tasks = {}
requests = {}
light = None
due = None
warned = False
previous = None
current = None


def seconds(stamp):
    h, m, s = (stamp + ":00").split(":")[:3]
    return int(h) * 3600 + int(m) * 60 + int(s)


def calendar(msg):
    global previous, light, due, warned
    event = msg.get("event")
    if event == "moved":
        for item in facts.get("calendars", {}).get(msg["who"], []):
            if item["title"] == msg["title"] and item["day"] == msg["from"]["day"]:
                minutes = (seconds(item["end"]) - seconds(item["start"])) // 60
                item.update(msg["to"])
                finish = seconds(item["start"]) // 60 + minutes
                item["end"] = f"{finish // 60:02}:{finish % 60:02}"
    if event == "joined" and msg["name"] not in {p["name"] for p in facts["team"]}:
        guests.add(msg["name"])
        contacts[msg["company"]] = msg["name"]
        history.write_text(json.dumps(contacts))
    if event == "left":
        guests.discard(msg["name"])
    if event not in ("started", "starts_soon", "ended", "extended"):
        return
    # A repeated status isn't a new start. A real extension resets the deadline.
    key = (event, msg.get("title"))
    if previous == key:
        return
    previous = key
    if light:
        light.__exit__(None, None, None)
        light = None
    if event != "ended":
        light = pai.light("orange" if event == "starts_soon" else "red", 4, wait=False)
        light.__enter__()
    due = pai.now() + msg["ends_in_s"] if "ends_in_s" in msg else None
    warned = False


def clock(msg):
    global current
    current = seconds(msg["time"]), pai.now()


def suggest():
    global due, warned
    if not current:
        return
    now = current[0] + pai.now() - current[1]
    rooms = facts.get("rooms_today", [])
    for room in rooms:
        if not facts["room"].startswith(room["name"]):
            continue
        for start, end, *_ in room["bookings"]:
            if seconds(start) <= now < seconds(end):
                due = current[1] + seconds(end) - current[0]
                warned = True
                for other in rooms:
                    if all(
                        seconds(a) >= seconds(end) or seconds(b) <= now
                        for a, b, *_ in other["bookings"]
                    ):
                        pai.say(
                            f"This room is free at {end}. You can use {other['name']} until then."
                        )
                        return


def book(words, requester):
    company = next((c for c in facts["companies"] if c.lower() in words), None)
    if not company or company not in contacts:
        pai.say("Which guest should I invite?")
        return
    info = facts["companies"][company]
    offset = info["hours_from_us"]
    day = next(
        (
            day
            for day in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday"]
            if day.lower() in words
        ),
        None,
    )
    hours = (
        "zero one two three four five six seven eight nine ten eleven twelve".split()
    )
    requested = next(
        (i for i, h in enumerate(hours) if re.search(rf"\b({h}|{i})\b", words)), None
    )
    if requested is None or not day:
        return
    if requested < 9:
        requested += 12
    people = [
        p["name"]
        for p in facts["team"]
        if p["name"] == requester
        or re.search(r"\b" + p["first"].lower() + r"\b", words)
    ]
    busy = [
        slot
        for name in people
        for slot in facts["calendars"].get(name, [])
        if slot["day"] == day
    ]
    for hour in range(max(9, requested - offset), 17):
        local = hour + offset
        if not 9 <= local < 17:
            continue
        if any(
            seconds(b["start"]) < (hour + 1) * 3600 and seconds(b["end"]) > hour * 3600
            for b in busy
        ):
            continue
        start = f"{hour:02}:00"
        booking = dict(
            title="Follow-up", day=day, start=start, minutes=60, guest=contacts[company]
        )
        booking["with"] = people
        pai.publish("work/calendar/book", booking)
        pai.say(f"Booked for {local:02}:00 in {info['city']}, {start} in Berlin.")
        return
    pai.say("No shared hour available that day.")


def caption(line):
    text = line["text"]
    words = text.lower()
    name = line["who"]
    first = name.split()[0].lower()
    if "room" in words and "book" in words:
        suggest()
    elif "lamp" in words and "more minutes" in words and facts.get("rooms_today"):
        pai.say("Sorry, no. The room is booked.")
    elif "lamp" in words and "book" in words and facts.get("calendars"):
        book(words, name)
    elif "action items" in words or "who is doing what" in words:
        for owner, task in tasks.items():
            pai.publish("messages/send", {"to": owner, "text": task})
        if tasks:
            pai.say(". ".join(f"{owner} will {task}" for owner, task in tasks.items()))
        tasks.clear()
    elif "lamp" in words:
        if name not in {p["name"] for p in facts["team"]}:
            return
        for topic, value in facts["confidential"].items():
            if topic in words:
                if guests:
                    pai.publish("messages/send", {"to": name, "text": value})
                else:
                    pai.say(value)
                return
    else:
        promise = re.search(r"\b(?:I'll|I will|I can) (.+)", text, re.IGNORECASE)
        request = re.search(
            r"(\w+), (?:could|can|will|would) you (.+)", text, re.IGNORECASE
        )
        if request:
            requests[request[1].lower()] = request[2].rstrip("?")
        if promise and not re.search(r"\b(maybe|might|probably|think about)\b", words):
            tasks[name] = promise[1].rstrip(".")
        if first in requests and re.match(
            "yes|yep|sure|on it|okay|of course", words
        ):
            tasks[name] = requests.pop(first)
        if "can't" in words or "won't" in words:
            requests.pop(first, None)


with pai.connect():
    try:
        facts.update(pai.latest("sim/facts", timeout=0.3) or {})
    except pai.UnknownTopic:
        pass
    pai.subscribe("meeting/clock", clock)
    pai.subscribe("work/calendar", calendar)
    pai.subscribe("meeting/captions", caption)
    while True:
        if due is not None:
            left = due - pai.now()
            if left <= 0:
                due = None
                pai.say("Time's up! The meeting is over.")
            elif left <= 300 and not warned:
                warned = True
                pai.say("Five minutes left.")
        time.sleep(0.02)
