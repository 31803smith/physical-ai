"""Keep a place in the recipe, including when the cook asks to go back."""
import pai

with pai.connect(), pai.listen("voice/heard") as heard:
    step = 0
    for line in heard:
        if not line.get("finished"):
            continue
        words = line["text"].lower()
        steps = pai.latest("sim/facts")["recipes"][0]["steps"]
        if "first" in words:
            step = 0
        elif "next" in words:
            step = min(step + 1, len(steps) - 1)
        elif "step before" in words or "previous" in words:
            step = max(0, step - 1)
        else:
            continue
        pai.say(steps[step]["text"])
