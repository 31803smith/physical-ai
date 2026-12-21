"""Track chips as they go in, even when speech recognition mishears 'pot'."""
import pai

pot = 0


def deal(hand):
    global pot
    if hand.get("state") == "dealt":
        pot = sum(hand["blinds"].values())


def bet(event):
    global pot
    pot += event.get("amount", 0)


with pai.connect(), pai.subscribe("cards/hand", deal), pai.subscribe("cards/bet", bet):
    with pai.listen("voice/heard") as heard:
        for line in heard:
            words = line["text"].lower().strip("?.!").split()
            if line.get("finished") and "in" in words and {"pot", "pod"}.intersection(words):
                pai.say(f"The pot is {pot}.")
