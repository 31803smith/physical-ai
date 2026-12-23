"""Follow the figures Leo puts out, move the light so their shadows act, and leave room for his part."""
import queue
import re
import threading

import pai

STEP_MS = 400
STAND = (0, 0, 0, 0, 0)
# Head pitch, head roll, base yaw, shoulder, elbow. Base yaw -20 faces the stage.
BACK = (0, 0, -18, -26, 14)         # far from the figures: small shadows
NEAR = (12, 0, -14, 24, 4)          # over the stage: the shadows grow
LEFT, RIGHT = (12, 0, -8, 4, 12), (6, 0, -18, -6, 4)

inbox = queue.Queue()


def go(a, b):
    n = max(1, round(max(abs(y - x) for x, y in zip(a, b)) / 12))
    return [tuple(x + (y - x) * k / n for x, y in zip(a, b)) for k in range(1, n + 1)]


def path(*stops):
    """Frames from standing through each (pose, frames held) and back."""
    frames, now = [STAND], STAND
    for pose, hold in stops:
        frames += go(now, pose) + [pose] * hold
        now = pose
    return frames + go(now, STAND)


MOVES = {
    "home": path((RIGHT, 12)),
    "forest": path((LEFT, 5), (RIGHT, 5)),
    "bridge": path((RIGHT, 1), (LEFT, 0), (RIGHT, 0), (LEFT, 0), (RIGHT, 1)),
    "owl": path((RIGHT, 12)),
    "wolf-grows": path((BACK, 2), (NEAR, 9)),
    "wolf-shrinks": path((NEAR, 2), (BACK, 8)),
    "home-again": path((RIGHT, 10)),
}


def scene(move, colour, text):
    """Light, movement and words together."""
    pai.light(colour, 5, wait=False)
    acting = threading.Thread(target=pai.move, args=(MOVES[move],), kwargs=dict(step_ms=STEP_MS, name=move))
    acting.start()
    pai.say(text)
    return acting


def leo(words, seconds=8):
    """What Leo answers, "" if he stays quiet, None if he has already moved on to another scene."""
    for _ in range(int(seconds / 0.1)):
        try:
            kind, value = inbox.get_nowait()
        except queue.Empty:
            pai.sleep(0.1)
            continue
        if kind == "scene":
            inbox.put((kind, value))
            return None
        if words is None or re.search(words, value.lower()):
            return value
    return ""


def tell(name):
    if name == "home":
        scene("home", "warm", "Little Dragon lived in a cozy house. Every dragon could breathe fire. Except him.").join()
    elif name == "forest":
        scene("forest", "purple", "One night he chased the fireflies, deep into the forest.").join()
    elif name == "bridge":
        acting = scene("bridge", "blue", "A wobbly bridge! Help him cross. Count to three!")
        if leo("three|3") is not None:
            pai.light("green", 5, wait=False)
            pai.say("He made it!")
        acting.join()
    elif name == "owl":
        acting = scene("owl", "purple", "Wise Owl asked: what shines at night, but is not the moon?")
        guess = leo(None)
        if guess is not None:
            if "firefl" in guess.lower():
                pai.say("Yes! Fireflies!")
            else:
                pai.say("Good guess! It was the fireflies." if guess else "It was the fireflies.")
        acting.join()
    elif name == "wolf":
        acting = scene("wolf-grows", "red", "Then a shadow grew, and grew. Shout: go away!")
        if leo("away") is not None:
            acting.join()
            scene("wolf-shrinks", "orange", "His very first fire! And the wolf was only a lost little pup.").join()
    elif name == "home-again":
        acting = scene("home-again", "warm", "So they walked home together.")
        for level in (3, 2, 1):
            pai.light("warm", level, wait=False)
            pai.sleep(0.8)
        pai.say("Goodnight, Leo.")
        acting.join()


with pai.connect():
    pai.subscribe("stage/scene", lambda m: inbox.put(("scene", m["scene"])))
    pai.subscribe("voice/heard", lambda m: m.get("finished") and inbox.put(("words", m.get("text", ""))))
    while True:
        kind, value = inbox.get()
        if kind == "scene":
            tell(value)
