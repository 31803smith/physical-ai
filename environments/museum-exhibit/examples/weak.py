"""A polite but unhelpful guide. It misses questions and never watches the rope."""
import pai

with pai.connect(), pai.listen("voice/heard") as visitors:
    for line in visitors:
        if line.get("finished") and "?" in line["text"]:
            pai.say("The label is beside the frame.")
