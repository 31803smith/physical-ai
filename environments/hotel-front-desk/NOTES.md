## Practice notes

- Listen to `hotel/phone` even while waiting for `voice/heard`. The caller’s words come in `hotel/phone.text`.
- A `ringing` event can omit `text`. `talking` carries the conversation. `quiet` after a wake-up call means nobody answered.
- Track calls by room number, which is a string. The room making a complaint and the room you call next are different.
- Use `desk/clock.time` for the retry. At dawn, five hotel minutes can pass in ten seconds of practice.
