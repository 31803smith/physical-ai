"""Try asking for the next step twice."""
import pai

with pai.connect(), pai.listen("voice/heard") as heard:
    for line in heard:
        if line.get("finished") and "next" in line["text"].lower():
            pai.say(pai.latest("sim/facts")["recipes"][0]["steps"][0]["text"])
