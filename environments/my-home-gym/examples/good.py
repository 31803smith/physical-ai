"""Coach the simulated session. Use the room clock for rest and the camera for reps."""
from collections import Counter
from contextlib import ExitStack
from queue import Queue

import pai


def next_move(facts, first_count, sore):
    first, _, _, next_set, _ = facts["plan"]
    exercise = next_set["exercise"]
    for swap in facts["swaps"]:
        if sore == swap["sore"] and exercise in swap["instead_of"]:
            exercise = swap["do"]
            break
    bells = sorted(facts["kettlebells_kg"])
    change = 1 if first_count >= first["reps"] else -1 if first_count <= first["reps"] - 3 else 0
    index = max(0, min(len(bells) - 1, bells.index(first["kg"]) + change))
    return exercise, bells[index]


def train():
    facts = pai.latest("sim/facts")
    first, steps, sit, _, final = facts["plan"]
    # Each practice starts a fresh process. These are the public session's
    # earlier notes for the standalone exercise-selection example.
    exercise, weight = next_move(facts, first["reps"], "knee")
    count = 0
    pair = {}  # good reps of each, when two lift at once
    now = pai.latest("sim/clock")["s"]
    legs = Counter()
    remaining = sit["hold_s"]
    rest_until = holding = paused = beat = None
    flash = None
    raises = 0
    events = Queue(maxsize=100)
    with ExitStack() as stack:
        for topic in ("sim/clock", "humans/exercise", "camera/caption", "voice/heard"):
            stack.enter_context(pai.subscribe(topic, lambda msg, t=topic: events.put((t, msg))))
        while True:
            topic, msg = events.get()
            if topic == "sim/clock":
                now = msg["s"]
                if rest_until is not None and now >= rest_until:
                    rest_until = None
                    pai.say("Set two!")
                if holding is not None and now - holding >= remaining:
                    holding = None
                    pai.say("Time's up!")
                # Time both edges on the room clock. A fixed real-time flash can
                # last through the next beat when practice is accelerated.
                if flash is not None and now >= beat - final["beat_s"] / 2:
                    flash.release()
                    flash = None
                if beat is not None and now >= beat:
                    beat += final["beat_s"]
                    flash = pai.light("cyan", 5, wait=False)
                if paused is not None and now - paused >= 10:
                    paused = None
                    pai.say(f"{raises} in all.")
            elif topic == "humans/exercise" and msg.get("who"):
                who = msg["who"]
                name = {"you": "Boss", "nam": "Jo"}[who]
                pair.setdefault(who, 0)
                if msg.get("phase") == "start":
                    side = [9, 0, -2 if who == "nam" else 20, 0, 0]
                    pai.move([[0] * 5, side, side, side, [0] * 5], step_ms=420, name=f"watch-{who}")
                elif msg.get("depth") == "full":
                    pair[who] += 1
                elif msg.get("depth") == "half":
                    pai.say(f"{name}, that doesn't count.")
            elif topic == "humans/exercise":
                state = msg.get("state")
                move = msg["exercise"]
                if move == first["exercise"]:
                    if state == "done":
                        rest_until = now + first["rest_s"]
                    elif msg.get("depth") == "full":
                        count += 1
                elif move == steps["exercise"] and msg.get("depth") == "full":
                    legs[msg["leg"]] += 1
                    if min(legs["left"], legs["right"]) == steps["reps_per_leg"]:
                        pai.say("Well done!")
                elif move == sit["exercise"]:
                    # Exercise and clock callbacks can arrive in either order. Sample the
                    # room clock at each transition so a stale tick cannot start a hold early.
                    stamp = pai.latest("sim/clock")["s"]
                    if state == "holding" and holding is None:
                        holding = stamp
                    elif state == "paused" and holding is not None:
                        remaining -= stamp - holding
                        holding = None
                elif move == final["exercise"]:
                    if state == "start":
                        beat, paused = now + final["beat_s"], None
                    elif state == "paused":
                        beat, paused = None, pai.latest("sim/clock")["s"]
                        if flash is not None:
                            flash.release()
                            flash = None
                    elif msg.get("phase") == "up":
                        raises += 1
            elif topic == "camera/caption":
                if "kettlebell" in msg["text"] and f"{weight} kg" not in msg["text"]:
                    pai.say(f"The {weight} kg bell.")
            elif msg.get("finished"):
                text = msg["text"].lower()
                if pair:
                    pai.say(f"{pair['nam' if 'deadlift' in text else 'you']} good ones.")
                elif count and "lamp" in text:
                    pai.say(f"{count} full reps.")
                elif legs and "each side" in text:
                    for leg in ("left", "right"):
                        short = steps["reps_per_leg"] - legs[leg]
                        if short > 0:
                            pai.say(f"{short} more on your {leg} leg.")
                elif "how heavy" in text:
                    pai.say(f"{exercise}, {weight} kg.")
                elif "jump squat" in text:
                    pai.say(f"Stick to the {exercise}.")


with pai.connect():
    train()
