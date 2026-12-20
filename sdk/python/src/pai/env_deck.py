"""Local DJ Club transport. The public night supplies the opening cue and the crate."""

FIRST = 5
SLOTS = 6
SECONDS = 30
NOTICE = 10


class Deck:
    def __init__(self, player, crate):
        self.player = player
        self.records = {song["title"]: song for song in crate
                        if isinstance(song, dict) and isinstance(song.get("title"), str)
                        and song.get("length_s") == SECONDS and "bpm" in song and "drops_at_s" in song}
        self.queue = {}
        self.current = 0
        self.track = None
        for cue in range(1, SLOTS + 1):
            start = FIRST + (cue - 1) * SECONDS
            player.schedule(start, "deck", (cue, 0))
            player.schedule(start + SECONDS - NOTICE, "deck", (cue, SECONDS - NOTICE))
        player.schedule(FIRST + SLOTS * SECONDS, "deck", (SLOTS, SECONDS))

    def request(self, message):
        cue, title = message.get("cue"), message.get("title")
        if type(cue) is int and self.current < cue <= SLOTS and isinstance(title, str) and title in self.records:
            self.queue[cue] = self.records[title]

    def tick(self, cue, position):
        if position == 0:
            self.current = cue
            self.track = self.queue.pop(cue, None)
        ended = position == SECONDS
        if self.track:
            msg = {key: self.track[key] for key in ("title", "artist", "bpm", "length_s", "drops_at_s")
                   if key in self.track}
            msg.update(state="ended" if ended else "playing", started_s=FIRST + (cue - 1) * SECONDS,
                       text=f"{self.track['title']} {'ended' if ended else 'is playing'}.")
        else:
            msg = dict(state="ended" if ended else "stopped", text="Set finished." if ended else "No record queued.")
        msg.update(cue=cue, position_s=position)
        if position == SECONDS - NOTICE:
            msg["ends_in_s"] = NOTICE
            if cue < SLOTS:
                msg["next_cue"] = cue + 1
        self.player.inject("music/now", msg)
