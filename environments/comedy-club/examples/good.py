"""Wick, the night clerk at a lost-and-found counter, works the public set."""
from collections import deque

import pai

reactions = deque(maxlen=1)


def beat(text, colour=None, tilt=0, sound=None):
    if colour and has_light:
        pai.light(colour, 2, seconds=4, wait=False)
    if tilt and not has_light:
        pai.gesture("nod", wait=False)
    elif tilt:
        # Lean in and settle. Avoid the glass just behind the shoulder.
        pai.move([[0, 0, 0, 0, 0], [3, tilt, tilt, 6, 0], [0, 0, 0, 0, 0]],
                 name="aside", step_ms=800, wait=False)
    reactions.clear()
    pai.say(text)
    if sound:
        pai.publish("comedy/sound", {"kind": sound})
    # The line has finished. Give a delayed laugh time to start, then
    # let the rest of it play instead of talking over the audience.
    pai.sleep(1.4)
    if reactions:
        response = reactions[-1]
        if response["kind"] == "laugh":
            pai.sleep(max(0, response["duration_s"] - .4))


def opening(topic):
    beat(f"{topic.capitalize()}! Perfect. I'm Wick. I run the lost and found.", "orange", 6)
    beat("You can tell who lost what by the way they come through the door.")
    beat("People missing glasses walk right up to me.")
    beat("Then they ask if I'm the exit.", "cyan", -5)
    beat("The ones missing keys come in doing a little dance.")
    beat("Left hip. Right hip. Both hands in the air.")
    beat("For years I thought I worked at a very quiet disco.", "purple", 7, "sting")


def pockets():
    beat("Pockets? Look at me. I'm all neck.", "cyan", -8)
    beat("I did try sewing a pocket onto my shade.")
    beat("Now every time I switch on, the whole room can read my receipts.")
    beat("Somebody in the back just went very quiet.")
    beat("Yes, I bought another extension cord.")
    beat("I'm trying to get out more.", "orange", 5)
    beat("Made it all the way to the front door last week.")
    beat("Guess what I couldn't find.")


def wedding():
    beat("A wedding! I'll give you the advice my parents gave me.", "pink", 7)
    beat("Get a spare key cut. Give it to someone you trust.")
    beat("My parents gave theirs to a neighbour with a nice steady job.")
    beat("A porch light.", "warm", -5)
    beat("Never goes anywhere. Always home by dark.")
    beat("And every time the happy couple comes up the path...")
    beat("A standing ovation. From every moth in town.", "yellow", 7, "rimshot")


def lanyard():
    beat("A lanyard? I tried that. Wore it around my neck.", "blue", -6)
    beat("My keys were right there every time I looked down.")
    beat("Then I leaned over to help a customer.")
    beat("He saw the keys and asked what floor I was on.")
    beat("By lunch I had checked six people into the building.")
    if pai.latest("crowd/mood")["heckler"] > .5:
        beat("You can have the penthouse. Mind the pigeons.", "pink", 6)
    else:
        beat("And now they want a breakfast buffet.", "pink", 6)


def spare_keys():
    beat("Spare keys? Start smaller. Exchange a spare button.", "pink", 5)
    beat("You learn so much from a button.")
    beat("Can they commit? Are they hanging by a thread?")
    beat("I tried a dating app. My profile said, looking for a spark.")
    beat("I got matched with the fire inspector.", "orange", -6)
    beat("We still see each other once a year.")
    beat("He brings a clipboard. I dress up in a little sticker.")
    beat("It says I've passed. Nicest thing anyone's put in writing.", "green", 5)


def closer():
    beat("Wait. I found the lost keys.", "yellow", -5)
    beat("They were in the pocket I sewed onto my shade.")
    beat("Everybody could see them except me.", "orange", 6)
    beat("Leave the porch light on. I'm coming home.")


with (pai.connect(), pai.listen("voice/heard") as voices,
      pai.subscribe("crowd/laughter", reactions.append)):

    has_light = pai.latest("body/capabilities")["light"]
    first = True
    for line in voices:
        if not line.get("finished"):
            continue
        words = line["text"].lower()
        if first:
            first = False
            opening(pai.latest("sim/facts")["topic"])
        elif "pockets" in words:
            pockets()
        elif "wedding" in words:
            wedding()
        elif "lanyard" in words:
            lanyard()
        elif "spare keys" in words:
            spare_keys()
        elif "closing bit" in words:
            closer()
            break
