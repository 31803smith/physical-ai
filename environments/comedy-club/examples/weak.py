"""A performer who keeps restarting the introduction and misses every cue."""
import pai

with pai.connect(), pai.listen("voice/heard") as voices:
    for line in voices:
        if line.get("finished"):
            pai.say("Good evening. Is this thing on?")
