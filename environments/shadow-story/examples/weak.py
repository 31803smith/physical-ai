"""Read the whole story aloud under one light, without watching the stage or listening to Leo."""
import pai

STORY = (
    "Little Dragon lived in a cozy house. Every dragon could breathe fire. Except him.",
    "One night he chased the fireflies, deep into the forest.",
    "He crossed a wobbly bridge. One, two, three. He made it!",
    "Wise Owl asked: what shines at night, but is not the moon? Fireflies!",
    "Then a shadow grew, and grew. He breathed fire, and the wolf was only a lost little pup.",
    "So they walked home together. Goodnight, Leo.",
)

with pai.connect(), pai.listen("stage/scene") as scenes:
    next(iter(scenes))
    with pai.light("white", 3, wait=False):
        for line in STORY:
            pai.say(line)
