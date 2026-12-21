"""Robot-specific notes shared by the author and program guides."""
from .client import COLOURS, GESTURES


def robot_note(kind):
    shared = ("Reachy Mini needs Python 3.11 to 3.13. The lamp works on 3.10 to 3.13, or 3.14 without physics. "
              "Use `pai robot ls` for names. Pass a name to `--robot`. "
              "Read `pai.latest('body/capabilities')` after connecting. "
              "Use speech, listening, looking and `pai.gesture('nod')` on either robot.")
    if kind == "reachy-mini":
        return f"""**Reachy Mini** · {shared}

- Turn the body, tilt the head or move the antennas. In `pai.move`, each frame
  is [pitch, roll, yaw, right antenna, left antenna] in degrees.
  Choose `nod`, `headshake`, `greeting`, `laugh`, `shy` or `stretching` for `pai.gesture`.
- There is no lamp arm or ring light. A light command prints a practice notice
  and has no visual effect. Use a gesture or pause to mark a beat.
- Read `body/joint_states` by name. Positions are in radians for `yaw_body`,
  `stewart_1` through `stewart_6`, `right_antenna` and `left_antenna`.
  Read `pai.latest("body/limits")` for joint ranges in radians.
  These nine positions are different from the five move inputs."""
    if kind != "lamp":
        return f"**{kind}** · Check the robot’s capabilities before choosing actions."
    return f"""**Lamp** · {shared}

- The base stays fixed. In `pai.move`, each frame is
  [head pitch, head roll, base yaw, shoulder, elbow] in degrees.
  Stay inside about ±17.6°, ±17.6°, ±22°, ±30.8° and ±30.8° respectively.
  Leave a margin. Try 20° for a turn and check `pai.latest("body/limits")`.
  Positive yaw turns right. Use `pai.gesture(name)` with {", ".join(GESTURES)}.
- `glow = pai.light("warm", 3, seconds=2, wait=False)` uses an **integer level from 1 to 5**. Call `glow.release()` to end early.
  For simulation timing, omit seconds and call glow.release() at the target simulation time.
  Available colours include {", ".join(COLOURS)}."""


def club_sample(facts):
    """Keep a shared sample usable when reopening on a different robot."""
    table = facts.get("table")
    if not isinstance(table, dict) or "your body" not in table:
        return facts
    table = dict(table)
    table["your body"] = (
        "Read pai.latest('body/capabilities') to identify the robot. See AGENTS.md for its "
        "five pai.move columns in degrees. On Reachy Mini use pitch, roll, yaw, right antenna "
        "and left antenna. Only use a ring when ring_light is true."
    )
    for key in ("camera/caption", "voice/heard"):
        if isinstance(table.get(key), str):
            table[key] = table[key].replace("the lamp", "the DJ")
    sample = {**facts, "table": table}
    if isinstance(sample.get("club"), str):
        sample["club"] = sample["club"].replace("the lamp", "the robot")
    return sample


def club_problem(text, kind):
    if kind != "reachy-mini" or not text:
        return text
    return text.replace("A lamp is the DJ", "Reachy Mini is the DJ").replace(
        "has its light, its body and its voice", "can use its head, antennas, body yaw and voice")
