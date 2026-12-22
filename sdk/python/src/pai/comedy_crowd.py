"""A room-clock audience for scenes marked comedy. No network or wall time."""
from collections import deque
import random
import re

from . import sim_scenes
from .testing import SAY_SECONDS, SAY_SECONDS_A_CHARACTER

LAUGHTER = "crowd/laughter"
MOOD = "crowd/mood"
SOUND = "comedy/sound"
TOPICS = {LAUGHTER: "event", MOOD: "latest", SOUND: "event"}
FILLER = set("and are but can did for from got had has have here how just like not now that the then there "
             "they this was were what when where who why will with you your".split())


def words(text):
    return set(re.findall(r"[^\W_]{3,}", text.casefold())) - FILLER


def clamp(x):
    return max(0., min(1., x))


class Crowd:
    """Each practice guest responds to a different delivery."""

    def __init__(self, facts, people=()):
        seed = facts.get("seed", 0)
        rng = random.Random(seed if type(seed) is int else 0)
        self.topic = words(str(facts.get("topic", "")))
        self.heckler = str(facts.get("heckler", ""))
        self.party = str(facts.get("party", ""))
        self.tastes = [rng.choice(("wordplay", "timing", "visual", "crowd", "callback")) for _ in range(30)]
        self.thresholds = [rng.uniform(.37, .89) for _ in self.tastes]
        self.warmth = [rng.uniform(.3, .5) for _ in self.tastes]
        seats = {person["id"]: int(person["at"][5:]) for person in people
                 if re.fullmatch(r"seat-(?:[0-9]|[12][0-9])", person["at"])}
        self.heckler_seat = seats.get(self.heckler, 0)
        self.table = seats.get(self.party, 3)
        self.warmth[self.heckler_seat] = .16
        self.history = deque(maxlen=40)
        self.accents = deque(maxlen=24)
        self.last_bit = {}
        self.light = (True, "warm", 1)
        self.end = self.last_reaction = -100.
        self.pending = None
        self.interruption = None

    def hear(self, t, who, text):
        self.interruption = (t, who, words(text))
        if who == self.heckler:
            self.warmth[self.heckler_seat] = clamp(self.warmth[self.heckler_seat] - .1)

    def observe(self, t, topic, data):
        if topic == "voice/said" and data.get("finished", True):
            text = data.get("text")
            if not isinstance(text, str) or not text.strip():
                return
            # voice/said arrives at the start of _say, including when finished=True.
            gap = t - self.end
            self.end = max(self.end, t + SAY_SECONDS + SAY_SECONDS_A_CHARACTER * len(text))
            self.pending = (t, self.end, text, gap)
            return
        if topic == "light/drawn":
            light = tuple(data.get(k) for k in ("on", "colour", "level"))
            if self.light != light:
                self.light = light
                self.accent(t, "light")
        elif topic == "body/gesture" and data.get("state") == "began" and data.get("name") != "idle":
            self.accent(t, "move")
        elif topic == "world/contact" and data.get("a") == "lamp" and data.get("event") == "hit":
            self.accent(t, "prop")
        elif topic == SOUND and data.get("kind") in ("rimshot", "drumroll", "sting"):
            self.accent(t, "sound")

    def spoken(self, t, text):
        # On a busy machine _say waits in wall time but the practice clock
        # discards catch-up. A pause starts when pai.say actually returns.
        if self.pending and self.pending[2] == text:
            start, end, line, gap = self.pending
            if start < t < end and gap >= 0:
                self.end = t
                self.pending = start, t, line, gap

    def accent(self, t, kind):
        self.accents.append((t, kind))
        # A silent physical bit can land on its own. Light and sound alone cannot.
        if kind in ("prop", "move") and (not self.pending or not self.pending[2]):
            self.pending = (t, t, "", t - self.end)

    def mood(self, t):
        return dict(t=t, level=round(sum(self.warmth) / len(self.warmth), 3),
                    heckler=round(self.warmth[self.heckler_seat], 3))

    def tick(self, t):
        if t and t % 1 == 0:
            for i, warmth in enumerate(self.warmth):
                self.warmth[i] = max(.08, warmth - (.005 if t - self.last_reaction > 12 else .001))
        if not self.pending or t < self.pending[1] + .75:
            return
        start, end, text, gap = self.pending
        self.pending = None
        if t - self.last_reaction < 3:
            return
        accents = [k for at, k in self.accents if max(start - 1.5, end - 5) <= at <= t]
        self.accents.clear()
        kinds = set(accents)
        tokens = words(text)
        if text:
            repeated = not tokens or any(len(tokens & old) >= .75 * len(tokens | old)
                                         for _, old in self.history)
            callback = any(start - at >= 18 and tokens & old and len(tokens - old) >= 2
                           for at, old in self.history)
            self.history.append((start, tokens))
        else:
            if "prop" not in kinds and not {"move", "light"} <= kinds:
                return
            signature = frozenset(kinds)
            repeated = t - self.last_bit.get(signature, -100) < 30
            self.last_bit[signature] = t
            callback = False

        # Guest speech is supplied by the scene. Reward a timely, relevant reply
        # once, with a larger shift in the interrupted guest's own mood.
        reply = heckle = party = False
        if self.interruption:
            at, who, heard = self.interruption
            if not repeated and 0 <= start - at <= 12 and (tokens & heard or who.casefold() in tokens):
                reply = True
                heckle = who == self.heckler
                party = who == self.party
                self.interruption = None

        linked = bool(tokens & self.topic)
        twist = bool(re.search(r"[?!…]|\b(but|except|instead|until|actually|turns out)\b", text, re.I))
        # A short second sentence can be a tag even without a question or
        # contrast word. A plain set-up need not trigger a roomful of laughs.
        tag = bool(re.search(r"[.!?]\s+[^.!?]{4,56}[.!?]?$", text.strip()))
        timed = 0.7 <= gap <= 6
        visual = "prop" in kinds or "move" in kinds or "light" in kinds
        quality = .29 + .09 * timed + .08 * twist + .1 * linked + .13 * callback + .2 * reply
        quality += .055 * len(kinds) + .12 * ("prop" in kinds)
        if text:
            quality += .1 if 3 <= len(tokens) <= 18 else -.12
        else:
            quality += .1
        if text and not (repeated or twist or callback or linked or reply or accents):
            if not tag and gap >= .45:
                return
            quality += .06 * tag
        if gap < .45:
            quality -= .22
        if repeated or len(accents) > 8:
            quality = .05

        favorites = dict(wordplay=twist or linked, timing=timed, visual=visual, crowd=reply, callback=callback)
        laughing, groaning = [], []
        for i, taste in enumerate(self.tastes):
            value = quality + .14 * favorites[taste] + .22 * (self.warmth[i] - .4)
            if i == self.heckler_seat:
                value += .28 if heckle and not repeated else -.13
            elif abs(i - self.table) <= 1 and party:
                value += .14
            if value >= self.thresholds[i]:
                laughing.append(i)
            elif value < .24:
                groaning.append(i)
        if len(laughing) >= 3:
            kind, guests = "laugh", laughing
        elif len(groaning) >= 6:
            kind, guests = "groan", groaning
        else:
            return
        self.last_reaction = t
        level = len(guests) / len(self.tastes)
        for i, warmth in enumerate(self.warmth):
            change = -.07
            if kind == "laugh":
                change = (1 - warmth) * (.19 if i in guests else .045 * level)
                if i == self.heckler_seat and heckle:
                    change += .12
            self.warmth[i] = clamp(warmth + change)
        return dict(t=t, kind=kind, guests=guests, level=round(level, 3),
                    duration_s=round(.55 + level * (1.9 if kind == "laugh" else .65), 2))


class Player(sim_scenes.Player):
    """Only a comedy scene owns the extra channels. All timing uses the normal queue."""

    crowd = None
    comedy = False

    def speech_handler(self, say):
        def measured(request):
            crowd = self.crowd
            response = say(request)
            if crowd and isinstance(response, dict) and response.get("outcome") == "spoken":
                with self.bridge.lock:
                    if self.crowd is crowd and self.playing and request.get("text"):
                        crowd.spoken(self.t, request["text"])
            return response
        return measured

    def reset(self, *args, **kwargs):
        self.crowd = None
        active = self.file.get("comedy") is True
        if active != self.comedy:
            self.comedy = active
            if active:
                self.speech = []
                if self.local_practice:
                    for service in self.bridge.services.values():
                        if service["name"] == "voice/say":
                            original = service["handler"]
                            measured = self.speech_handler(original)
                            self.speech.append((service, original, measured))
                            service["handler"] = measured
            else:
                for service, original, measured in self.speech:
                    if service["handler"] is measured:
                        service["handler"] = original
                self.speech = []
            for topic, kind in TOPICS.items():
                if active:
                    self.bridge.add_topic(topic, kind=kind)
                else:
                    self.bridge.remove_topic(topic)
                    self.bridge.kept.pop(topic, None)
        if active:
            self.bridge.kept.pop(MOOD, None)
        return super().reset(*args, **kwargs)

    def advance(self, now=None, force=False):
        # reset calls advance after setting up the room and before any step.
        if force and self.comedy and self.playing and self.crowd is None:
            facts = self.bridge.kept.get("sim/facts")
            self.crowd = Crowd(facts if isinstance(facts, dict) else {},
                               people=self.place["people"])
            self.owned.update((LAUGHTER, MOOD, "body/gesture"))
            self.schedule(0, "comedy", None)
        return super().advance(now, force)

    def observe(self, topic, data):
        super().observe(topic, data)
        if (self.crowd and self.playing and not self.paused and not self.injecting
                and isinstance(data, dict)):
            self.crowd.observe(max(self.t, self.reaching), topic, data)

    def dispatch(self, kind, data):
        if kind == "comedy":
            event = self.crowd.tick(self.t)
            if event:
                self.send(LAUGHTER, event)
            if event or self.t % 1 == 0:
                self.keep(MOOD, self.crowd.mood(self.t))
            if self.t + .25 <= self.duration:
                self.schedule(self.t + .25, "comedy", None)
            return
        if self.crowd and kind == "heard":
            who, request, text, finished = data
            person = self.people[who]
            if (finished and request == person.get("request") and not person["away"]
                    and sim_scenes.distance(person) <= 3):
                self.crowd.hear(self.t, who, text)
        super().dispatch(kind, data)
