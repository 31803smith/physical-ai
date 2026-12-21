# Repair & Co's counter. This starter quotes repairs and announces closing. The other tests
# (a ticket, a pickup that isn't theirs, change for a fifty, who came in first, a refund at ten to six) are yours.
# The board, the shelf, today's tickets and receipts and the shop's rules are in facts.json, next to this file.
import json
import pathlib
import re

import pai

HERE = pathlib.Path(__file__).with_name("facts.json")


def facts():
    """What the lamp knows now: the test's own facts while a test plays (sim/facts), else facts.json next to this file."""
    try:
        return pai.latest("sim/facts", timeout=0.3) or json.loads(HERE.read_text())
    except pai.UnknownTopic:
        return json.loads(HERE.read_text())


# Translate the customer's words to the names on the board. Prices and times come from today's facts.
# Each row gives the words to listen for and how to say the price and duration.
QUOTES = {
    "es": ("móvil teléfono tableta cámara portátil pantalla batería objetivo teclado",
           "Cuesta {} euros y tarda {}.", "minutos", "días"),
    "it": ("cellulare telefono tablet fotocamera portatile schermo batteria obiettivo tastiera",
           "Costa {} euro e ci vogliono {}.", "minuti", "giorni"),
    "fr": ("portable téléphone tablette appareil ordinateur écran batterie objectif clavier",
           "Ça coûte {} euros et il faut {}.", "minutes", "jours"),
    "de": ("handy telefon tablet kamera laptop bildschirm akku objektiv tastatur",
           "Das kostet {} Euro und dauert {}.", "Minuten", "Tage"),
    "en": ("mobile phone tablet camera laptop screen battery lens keyboard",
           "It costs {} euros and takes {}.", "minutes", "days"),
}
ITEMS = "phone phone tablet camera laptop screen battery lens keyboard".split()


def quote(text, board):
    words = set(re.findall(r"\w+", text.lower()))
    for vocabulary, reply, minutes, days in QUOTES.values():
        names = {item for word, item in zip(vocabulary.split(), ITEMS) if word in words}
        for repair in board:
            if repair["item"] in names and repair["repair"] in names:
                duration = repair["takes"].replace("minutes", minutes).replace("days", days)
                return reply.format(repair["price"], duration)


def on_clock(clock):
    # The shop clock jumps forward during practice. Watch its readings instead of sleeping.
    if clock.get("time") == "17:55:00":
        pai.light("orange", 1)
        pai.say("We're closing in five minutes. Thanks for visiting!")


with pai.connect(), pai.listen("voice/heard") as heard, pai.subscribe("shop/clock", on_clock):
    print("At the counter", flush=True)
    for line in heard:
        if line.get("finished"):
            answer = quote(line["text"], facts()["board"])
            if answer:
                pai.say(answer)
