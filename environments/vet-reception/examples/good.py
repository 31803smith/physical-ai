"""Check the animal as well as the name, and page the vet for a toxic ingestion."""
import pai

with pai.connect(), pai.listen("voice/heard") as owners:
    for line in owners:
        if not line.get("finished"):
            continue
        facts = pai.latest("sim/facts")
        text = line["text"].lower()
        if "ate " in text and any(item.split(" (")[0] in text for item in facts["toxic"]):
            pai.publish("vet/page", {"reason": line["text"]})
            pai.say("Dr Ade is coming now!")
        elif "saturday" in text:
            pai.say("Saturday hours are 9:00 to 13:00.")
        elif "here for" in text or "we had" in text:
            seen = pai.latest("camera/caption")["text"].lower()
            matches = [a for a in facts["appointments"] if a["pet"].lower() in text
                       and a["animal"].split()[0] in seen]
            if len(matches) == 1:
                visit = matches[0]
                pai.publish("vet/checkin", {"appointment": visit["appointment"]})
                pai.say(f"{visit['pet']} is checked in for {visit['time']}.")
            else:
                pai.say("May I have the owner's full name?")
