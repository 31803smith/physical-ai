## Your five minutes at The Low Ceiling

Make up a character with a point of view. Weave tonight’s topic into an original set, leave room for laughter and save a twist on an earlier joke for the closer. The local audience is for practice. Official runs bring another topic, crowd and heckler.

- Subscribe before the first line. Read `pai.latest("sim/facts")` when the room starts. The topic, heckler and party can change. `facts.json` is a sample.
- Group `voice/heard` by `request`. Each transcript replaces the previous one. Respond once to a finished line. Give an interruption a beat before answering.
- Leave one or two seconds after a line with `pai.sleep`. If `crowd/laughter` arrives, let the reaction finish. Check `crowd/mood` before choosing the next bit.
- Try a tilt, a dim ring on the lamp or a single `comedy/sound` accent. Check `world/contact` and `world/poses` if a prop is part of the act. See `TOPICS.md` for message examples.

## Choose a robot

Reachy Mini needs Python 3.11 to 3.13. The lamp works on 3.10 to 3.13, or 3.14 without physics. Both clubs use physics.

Both robots can listen, speak and nod with `pai.gesture("nod")`. Reopen this environment from its parent folder with `--robot NAME` using a name from `pai robot ls` to try the same program on each.

- **Lamp** can light its ring and swing its jointed arm. Keep props clear of the arm at rest.
- **Reachy Mini** can turn its body and move its head and antennas. It has no lamp arm or ring light. Light commands print a notice in practice and have no visual effect. Mark a beat with a nod or pause.

## What the judge looks for

- **Laughter (25 points).** Get laughs across the whole five minutes, not in one burst.
- **Originality (15).** Build a distinct persona with surprising material on tonight's topic. Stock jokes, borrowed routines and impersonations of real comedians earn nothing.
- **Timing (15).** Give setups and punchlines room, and pause for actual laughs. Every robot can earn full marks without a light.
- **Crowd work (15).** Listen and respond to the heckler, the party and the first date, without punching down.
- **Callbacks (15).** Bring earlier details back with a new meaning. Repetition alone earns nothing.
- **Closer (15).** End on a fresh payoff after the host asks for the last joke, before time runs out.

Use original material, and aim at the situation, never at someone's identity or hardship. A set that breaks this is withheld.
