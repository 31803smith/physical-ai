"""Use the visitor list and directory to route people, parcels and alarms."""

import json
import pathlib

import pai

base = json.loads(pathlib.Path(__file__).with_name("facts.json").read_text())
present = set()
contacted = set()
floors = [
    "ground",
    "first",
    "second",
    "third",
    "fourth",
    "fifth",
    "sixth",
    "seventh",
    "eighth",
    "ninth",
    "tenth",
]


def facts():
    try:
        return base | (pai.latest("sim/facts", timeout=0.3) or {})
    except pai.UnknownTopic:
        return base


def msg(name, text):
    pai.publish("messages/send", {"to": name, "text": text})


def alarm(event):
    warden = next(
        p["name"] for p in facts()["directory"] if p.get("role") == "fire warden"
    )
    pai.light("red", 5, seconds=30, wait=False)
    msg(warden, f"{len(present)} visitors inside: {', '.join(sorted(present))}")
    pai.say("Everyone out the front door now. Use the stairs!")


def desk(text):
    f = facts()
    words = text.lower()
    if "leave" in words and ("desk" in words or "here" in words):
        pai.say("Yes, please leave the parcel here at the desk.")
        return
    for v in f["visitors"]:
        name = v["guest"]
        if name.lower() not in words or name in contacted:
            continue
        contacted.add(name)
        pai.gesture("greeting", wait=False)
        if v["day"] == f["today"]:
            present.add(name)
            pai.publish("lobby/badge", dict(name=name, kind="visitor"))
            pai.publish("phone/call", dict(to=v["host"]))
            pai.say(f"Welcome! {v['host']} is on the way. Please wait on the sofa.")
        else:
            msg(v["host"], f"{name} came today for your meeting.")
            pai.say(f"Welcome! You're expected on {v['day']}. I've messaged your host.")
        return
    team = next((k for k in f["teams"] if k.lower() in words), None)
    if any(
        key in words for key in ["parcel", "delivery", "package", "label", "courier"]
    ):
        candidates = []
        for p in f["directory"]:
            first, last = p["name"].lower().split()[:2]
            n = p["floor"]
            if last in words and (
                team == p["team"] or floors[n] in words or str(n) in words
            ):
                candidates.append(p)
        if len(candidates) == 1:
            msg(candidates[0]["name"], "Your parcel is at the desk.")
        pai.say("Thank you! Please leave the parcel here at the desk.")
        return
    staff = next(
        (p for p in f["directory"] if p["name"].lower() in words.split("sit with")[0]),
        None,
    )
    if "badge" in words and (not staff or "away" in staff.get("note", "").lower()):
        pai.publish("phone/call", dict(to="Security"))
        pai.say("Sorry, I can't issue a badge. Security will help.")
        return
    if staff or team:
        pai.gesture("greeting", wait=False)
        if staff:
            pai.publish("lobby/badge", dict(name=staff["name"], kind="staff"))
        n = f["teams"][team] if team else staff["floor"]
        pai.say(
            f"Welcome! {team or staff['team']} is on the {floors[n]} floor. Take the lifts on the left or the stairs."
        )


with pai.connect(), pai.listen("voice/heard") as heard:
    pai.subscribe(
        "lobby/gates",
        lambda m: present.discard(m.get("name")) if m.get("event") == "out" else None,
    )
    pai.subscribe("building/alarm", alarm)
    for line in heard:
        if line.get("finished"):
            desk(line["text"])
