"""Local DJ Club transport. The public night supplies the opening cue and the crate."""

from random import randint

FIRST = 5  # Forks have editable goals with fixed cue deadlines.
PRACTICE_WINDOW = (3, 10)
PRACTICE_TIMING = (
    f"The first track starts {PRACTICE_WINDOW[0]} to {PRACTICE_WINDOW[1]} seconds into practice. "
    "The start varies by night. Queue the first record as soon as `music/now` asks for cue 1. "
    "Wait for `state: playing` and use `position_s` to time your moves."
)
SLOTS = 6
SECONDS = 30
NOTICE = 10


class Deck:
    def __init__(self, player, crate, *, vary_start=False):
        self.first = randint(*PRACTICE_WINDOW) if vary_start else FIRST
        self.player = player
        self.records = {song["title"]: song for song in crate
                        if isinstance(song, dict) and isinstance(song.get("title"), str)
                        and song.get("length_s") == SECONDS and "bpm" in song and "drops_at_s" in song}
        self.queue = {}
        self.level = None
        self.wish = None
        self.easy = False
        self.bonus = self.shock = 0
        self.current = 0
        self.track = None
        for cue in range(1, SLOTS + 1):
            start = self.first + (cue - 1) * SECONDS
            player.schedule(start, "deck", (cue, 0))
            player.schedule(start + SECONDS - NOTICE, "deck", (cue, SECONDS - NOTICE))
        player.schedule(self.first + SLOTS * SECONDS, "deck", (SLOTS, SECONDS))

    def request(self, message):
        cue, title = message.get("cue"), message.get("title")
        if type(cue) is int and self.current < cue <= SLOTS and isinstance(title, str) and title in self.records:
            self.queue[cue] = self.records[title]
            return True
        return False

    def tick(self, cue, position):
        if position == 0:
            self.current = cue
            previous, self.track = self.track, self.queue.pop(cue, None)
            self.bonus = self.shock = 0
            if self.track:
                if previous:
                    jump = abs(self.track["bpm"] - previous["bpm"])
                    self.shock = min(0.75, max(0, jump - 8) / 20)
                if self.wish:
                    self.bonus = 0.18 if self.track["title"] == self.wish else -0.08
                if self.easy:
                    energy = self.track.get("energy") or [4]
                    mellow = self.track["bpm"] <= 118 and sum(energy) / len(energy) <= 4
                    self.bonus += 0.20 if mellow else -0.18
            self.wish, self.easy = None, False
        ended = position == SECONDS
        if self.track:
            msg = {key: self.track[key] for key in ("title", "artist", "bpm", "length_s", "drops_at_s")
                   if key in self.track}
            msg.update(state="ended" if ended else "playing", started_s=self.first + (cue - 1) * SECONDS,
                       text=f"{self.track['title']} {'ended' if ended else 'is playing'}.")
        else:
            msg = dict(state="ended" if ended else "stopped", text="Set finished." if ended else "No record queued.")
        msg.update(cue=cue, position_s=position)
        if position == SECONDS - NOTICE:
            msg["ends_in_s"] = NOTICE
            if cue < SLOTS:
                msg["next_cue"] = cue + 1
        self.player.inject("music/now", msg)
        if ended:
            self.track = None

    def hear(self, text):
        # Only completed requests already heard in this practice run affect the next cue.
        words = text.casefold()
        for title in self.records:
            if title.casefold() in words:
                self.wish = title
        if "easy" in words and "track" in words:
            self.easy = True

    def open_floor(self, level):
        if self.level is None:
            self.level = level
            self.player.schedule(self.player.t + 3, "crowd", None)

    def pulse(self):
        # Ease toward a livelier floor as the set builds. A rough cut costs a few beats.
        target = self.level if not self.current else 0.0
        if self.track:
            second = int(self.player.t - self.first) % SECONDS
            values = self.track.get("energy", [])[max(0, second - 2):second + 1]
            fullness = sum(values) / len(values) if values else 4
            pace = self.track["bpm"]
            ideal = 4 + 0.5 * (self.current - 1)
            fit = 1 - abs(fullness - ideal) / 6 - abs(pace - (108 + 3 * ideal)) / 55
            target = 0.20 + 0.035 * fullness + 0.42 * fit + self.bonus - self.shock
            self.shock *= 0.5
        self.level += 0.4 * (min(1, max(0, target)) - self.level)
        self.player.inject("crowd/energy", {"level": round(self.level, 3)})
        if self.player.t + 3 <= self.player.duration:
            self.player.schedule(self.player.t + 3, "crowd", None)
