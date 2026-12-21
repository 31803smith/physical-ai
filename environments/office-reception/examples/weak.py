"""A polite receptionist who never looks up the visitor or takes any action."""
import pai

with pai.connect(), pai.listen("voice/heard") as speech:
    for line in speech:
        if line.get("finished"):
            pai.say("Welcome! Please wait here and someone will help you.")
