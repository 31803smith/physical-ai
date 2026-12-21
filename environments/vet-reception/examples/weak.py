"""A generic welcome misses both the appointment and the emergency."""
import pai

with pai.connect(), pai.listen("voice/heard") as owners:
    for line in owners:
        if line.get("finished") and "here for" in line["text"].lower():
            pai.say("Welcome. Please take a seat.")
