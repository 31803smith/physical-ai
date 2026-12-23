"""Shadow Story: the light and the first lines work. Bring the shadows alive and let Leo play his part."""
import json
from pathlib import Path

import pai

FACTS = json.loads(Path(__file__).with_name("facts.json").read_text(encoding="utf-8"))
STAND, STAGE = [0, 0, 0, 0, 0], [8, 0, -20, -4, 0]    # head pitch, head roll, base yaw, shoulder, elbow

with pai.connect(), pai.listen("stage/scene") as scenes:
    for message in scenes:
        name = message["scene"]
        pai.light(FACTS["colours"][name], 5, wait=False)
        # Turn to the stage. Try leaning in (shoulder 12) or back (-26) and watch the shadows.
        pai.move([STAND] + [STAGE] * 6 + [STAND], step_ms=700, name=name, wait=False)
        if name == "home":
            pai.say("Little Dragon lived in a cozy house. Every dragon could breathe fire. Except him.")
        elif name == "forest":
            pai.say("One night he chased the fireflies, deep into the forest.")
        # The rest of the story is in PROBLEM.md. Ask Leo, then listen on voice/heard.
