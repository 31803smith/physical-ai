# Show the latest build on your own branch. Add focus, pages, bedtime and the whisper at the door.
# Your branch, your services and your stop time are in facts.json, next to this file, and on sim/facts while the
# challenge plays: read them, never copy them in.
import json
import pathlib

import pai

HERE = pathlib.Path(__file__).with_name("facts.json")


def facts():
    """What the lamp knows now: the challenge's own facts while it plays (sim/facts), else facts.json next to this file."""
    try:
        return pai.latest("sim/facts", timeout=0.3) or json.loads(HERE.read_text())
    except pai.UnknownTopic:
        return json.loads(HERE.read_text())


def main():
    with pai.connect(), pai.listen("ci/build") as builds:
        latest = {}
        print("Ready", flush=True)
        for message in builds:
            branch = facts()["you"]["branch"]
            if message.get("branch") != branch:
                continue
            # A newer build may already be running when an older one finishes.
            number = int(message["build"])
            if number < latest.get(branch, -1):
                continue
            latest[branch] = number
            if message["state"] == "passed":
                pai.light("green", 4, source="build", wait=False)
            elif message["state"] == "failed":
                pai.light("red", 4, source="build", wait=False)


if __name__ == "__main__":
    pai.run(main)
