"""Count down and flash once per request. Try adding framing, retakes, delivery and music timing.

See PROBLEM.md for practice notes and facts.json for the booth's rules and contacts.
During a run, pai.latest("sim/facts") gives you that party's current facts.
"""
import re

import pai


def wants_photo(text):
    words = " ".join(re.findall(r"[a-z']+", text.lower().replace("’", "'")))
    # A request to share an existing shot or to wait isn't a shutter cue.
    if re.search(r"\b(send|share|show|post|delete|wait|stop|don't|do not|not yet|no more|no photos|no pictures|hold on)\b", words):
        return False
    return bool(re.search(
        r"\b(take (it|one|another)|snap (it|one|us)|get (one of|all of us)|"
        r"one more(?! (person|minute|second))|another one|last one|count us (in|down)|say cheese|"
        r"(a|another|group|our|one more) (photo|picture|pic|shot|selfie)(?! booth)|"
        r"(photo|picture|pic|selfie) (please|of us)|take (my|the) (picture|photo|shot))\b", words
    )) or words in {"photo", "picture", "pic", "selfie", "cheese"}


def main():
    number = 0
    with pai.connect(), pai.listen("voice/heard") as heard:
        print("Booth ready", flush=True)
        for line in heard:
            if not line.get("finished") or not wants_photo(line["text"]):
                continue
            number += 1
            for word in ("Three", "two", "one"):
                pai.say(word)
            with pai.light("white", 5, wait=False):
                pai.publish("photo/take", {"photo": f"booth-{number}.jpg"}, latest=True)
                pai.sleep(0.4)


if __name__ == "__main__":
    main()
