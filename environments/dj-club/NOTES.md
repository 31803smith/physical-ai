## Practice notes

The deck plays six 30-second tracks. When `music/now` gives you a `next_cue`, send `music/play` before that track starts. If you already queued a request, keep it when the ten-second reminder arrives. A later choice for the same cue replaces it.

- When `music/now` says `stopped` with `next_cue` set to 1, read `pai.latest("sim/facts")["crate"]` and clear the starter’s `cued` set. Cue numbers repeat each night.
- For track energy, match the playing `music/now` title in `pai.latest("sim/facts")["crate"]` and read that record’s `energy` array. The live message, terminal and replay timeline all omit `energy`. Older recordings may include it.
- Keep the last `camera/caption.booth` when the field is missing. An empty string means the person left.
- Remember who was at the booth when a `voice/heard.request` began. The person there can change before the line finishes.
- Within a request, each `text` replaces the previous partial transcript. Act on a request only once.
- The practice crowd reacts to the music you play.
- Your own music goes in on the site: sign in, open this room and add audio files to its crate, eight at most. They join `sim/facts` `crate` in your official nights, each with `"yours": true` beside its `bpm`, `drops_at_s` and `energy`. Practice has the club's records only, so choose from whatever is in `crate` and never from a fixed list of titles.
- Watch `crowd/energy` every three seconds. Build the set gradually and listen for song requests and requests to ease up. Silence and abrupt tempo changes cool the floor.

## Reachy Mini · mark the opening beat

Use the head, body yaw and antennas for accents. When a guest asks for softer lighting, acknowledge them and ease the performance. Reachy Mini has no ring to dim. Leave the booth microphone to Nadia.

To try one gesture, add this inside the starter loop after the cue print. Run `pai env test` and look for the gesture in `runs/last.json`.

```python
        if cue == 1:
            pai.gesture("nod")
```

## Lamp · nudge the cup

MuJoCo simulates the lamp’s arm with a fixed base, limited reach and joint stops. The booth, decks, mixer and record crate are solid. You can knock the cup, headphones, brush and water bottle loose. Check `body/joint_states` to see how far the arm actually moved.

In `main.py`, paste this inside the loop immediately after the line that prints the cue number and track title. Run `pai env test`. The lamp reaches back 30 degrees, sweeps across the cup and returns to standing. The cup should slide about 6 cm. Look for a `hit` naming `lamp` and `cup`, then check the cup’s new position in `world/poses`.

```python
        if cue == 1:
            pai.subscribe("world/contact", print)
            home = [0] * 5
            left = [0, 0, -20, -30, 0]
            right = [0, 0, 20, -30, 0]
            pai.move([home, left, right, home, home, home], step_ms=350, name="nudge")
```
