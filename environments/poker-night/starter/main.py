# Someone's bluffing. Someone's cheating. Your lamp is watching. This starter keeps the pot and says it when asked;
# the rest of Friday night (the clock, the host's silent read, chips slid out of the pot, the side pot) is yours.
# The table's rules and everyone's tells are in facts.json, next to this file.
# A dealt cards/hand event can include "blinds": {"Maya": 5, "Leo": 10}. Start the pot at
# the sum of those amounts. See PROBLEM.md for the five scoring criteria.
import json
import pathlib
import re
import threading

import pai

HERE = pathlib.Path(__file__).with_name("facts.json")


def facts():
    """What the lamp knows now: the test's own facts while a test plays (sim/facts), else facts.json next to this file."""
    try:
        return pai.latest("sim/facts", timeout=0.3) or json.loads(HERE.read_text())
    except pai.UnknownTopic:
        return json.loads(HERE.read_text())


FACTS = json.loads(HERE.read_text())
pot = 0


def asks_for_pot(text):
    """Listen for a chip count, allowing for speech recognition errors."""
    words = text.lower()
    if re.search(r"\b(pot|pod|in the middle|how many chips)\b", words):
        return True
    # Other people are talking too. Only take a general amount question addressed to the lamp.
    return "lamp" in words and any(
        phrase in words for phrase in ("how much", "the total", "playing for", "the plot")
    )


def keep_the_pot(hands, bets):
    """A new hand starts the pot at its blinds; every bet adds its amount."""
    global pot
    def on_hands():
        global pot
        for hand in hands:
            if hand.get("state") == "dealt":
                pot = sum((hand.get("blinds") or {}).values())
    threading.Thread(target=on_hands, daemon=True).start()
    for bet in bets:
        pot += bet.get("amount", 0)


with pai.connect(), pai.listen("voice/heard") as heard, pai.listen("cards/hand") as hands, pai.listen("cards/bet") as bets:
    print("At the table", flush=True)
    threading.Thread(target=keep_the_pot, args=(hands, bets), daemon=True).start()
    for line in heard:
        if line.get("finished"):
            FACTS = facts()                            # (read again for each line: a test may change them)
            if pot and asks_for_pot(line["text"]):  # Ignore the instructions before the first deal.
                pai.say(f"The pot is {pot}.")
