<p align="center">
  <a href="https://www.autonomous.ai/lamp-hackathon"><img src="robots/lamp/images/hackathon-banner.webp" alt="#1 Lamp Hackathon: win a real Lamp" width="100%"></a>
</p>

> **Hack a robot & win a real robot ($1,000 value).** We're launching an online hackathon for Lamp, our little robot. No Lamp needed. You'll build in the Lamp Simulator. **[Sign up](https://www.autonomous.ai/lamp-hackathon)**

---

https://github.com/user-attachments/assets/c3d3083c-ef1f-4012-be53-89b2b9959f87

AI agents have a mind but no body. Robots have a body but no mind.

**PhysicalAI** is the open-source operating system that brings them together. **Give any agent a body**: eyes, ears, voice, and joints. **Give any robot a mind**: it sees, hears, talks, thinks, and acts.

Welcome to the age of agentic robotics.

<p><b>Supported agents</b> · <a href="agents">Bring your own</a></p>
<p>
  <a href="https://claude.com/claude-code"><img src="sdk/media/cards/agent-claude-code.webp" alt="Claude Code" width="24%"></a>
  <a href="https://github.com/openai/codex"><img src="sdk/media/cards/agent-codex.webp" alt="Codex" width="24%"></a>
  <a href="https://github.com/openclaw/openclaw"><img src="sdk/media/cards/agent-openclaw.webp" alt="OpenClaw" width="24%"></a>
  <a href="https://nousresearch.com"><img src="sdk/media/cards/agent-hermes.webp" alt="Hermes" width="24%"></a>
</p>

<p><b>Supported robots</b> · <a href="robots/_template">Bring your own</a></p>
<p>
  <a href="robots/lamp"><img src="sdk/media/cards/robot-lamp.webp" alt="Lamp, a white desk lamp on a jointed arm" width="24%"></a>
  <a href="https://autonomous.ai/intern"><img src="sdk/media/cards/robot-intern.webp" alt="Intern, a black pyramid with a glowing tip" width="24%"></a>
  <a href="robots/reachy-mini"><img src="sdk/media/cards/robot-reachy-mini.webp" alt="Reachy Mini, a small white robot with two antennas" width="24%"></a>
  <a href="robots/unitree-go2w"><img src="sdk/media/cards/robot-go2-w.webp" alt="Unitree Go2-W, a four-legged robot on wheels" width="24%"></a>
</p>

<a id="1-set-up"></a>

## Get started

```sh
pip install physical-ai-sdk        # Python 3.10+, on macOS, Linux or Windows
```

**No robot needed.** Use a virtual [Lamp](robots/lamp) or [Reachy Mini](robots/reachy-mini) and drop it into [FILAMENT](environments/dj-club), a DJ club environment:

```sh
pai robot new lamp my-lamp         # a virtual lamp named my-lamp
pai robot use my-lamp              # make it the robot every command uses
pai env open dj-club               # the club opens in your browser
cd dj-club && pai env test         # your lamp DJs the night
```

<p><img src="sdk/media/get-started/dj-club.webp" alt="FILAMENT in the browser: the lamp at the DJ booth between two turntables, a crowd dancing, and panels for what the lamp sees, hears and says" width="100%"></p>

**Compete.** Stay in `dj-club/`. Read `PROBLEM.md` for the scoring rules and
`TOPICS.md` for beat timing. Edit `main.py` yourself or ask Claude Code or Codex
to improve the DJ. Test the set and check which files would be uploaded.

```sh
pai env test
pai env submit --dry-run
```

Remove any secrets or unrelated files. When you're ready to enter, sign in
and submit for an official score and rank on [the leaderboard](https://robot.autonomous.ai/dj-club?leaderboard).

```sh
pai login
pai env submit
```

**Make your own environment,** or fork one of the [existing environments](environments/):

```sh
cd ..                              # out of dj-club/
pai env new my-place
pai env fork dj-club my-club
```

**Have a real robot?** Use a trusted network: anyone on it can control the robot.

```sh
pai robot ls                       # robots on your network
pai robot use lamp-1a2b            # the name on its label; it nods
pai env open live                  # see what it sees and hears, live
```

## Write your first program

From the CLI:

```sh
pai say "Hello, world"
pai think "Say good morning"       # its quick mind answers
pai think --slow "Plan my evening" # its agent takes the task
```

In Python, save this as `hello.py` and run `python hello.py`:

```python
import pai

robot = pai.connect()              # the robot you chose; or pai.connect("my-lamp")
robot.say("Hello, world")
robot.gesture("nod")
```

In JavaScript (Node.js 22+): `npm install @autonomous-ai/physical-ai`, then:

```js
import * as pai from "@autonomous-ai/physical-ai";

const robot = await pai.connect();
await robot.say("Hello, world");
await robot.gesture("nod");
robot.close();
```

## Key concepts

| | What it is | Command |
|---|---|---|
| **Robot** | A body: a real one on your network, or a virtual one on your computer. | `pai robot` |
| **Environment** | A place to practice in, with physics, people and a score. | `pai env` |
| **Skill** | Two small files, no code: when it starts, what it says, how it moves and glows. | `pai skill` |
| **Program** | Your code, run from your laptop or deployed on the robot. | `pai program` |

On the robot, programs each do one job: `pai-eyes` sees, `pai-voice` listens and speaks, `pai-body` moves. Yours run beside them. They talk in two ways:

```text
  TOPICS    One program shares news with anyone listening. Nobody waits.

     pai-eyes ───▶ room/presence ──┬──▶ a skill
                                   └──▶ your program

  SERVICES  One program asks and waits for one answer.

     your program ───── voice/say  "Hi there" ──▶ pai-voice
     your program ◀──── spoken ────────────────── pai-voice
```

`pai topic` and `pai service` let you watch and try both from the terminal. [More on topics and services](sdk/guide/concepts.md#topics-tell-services-answer-requests)

## How you build for it

```text
  YOUR LAPTOP                                 YOUR ROBOT
 ┌────────────────────────────┐    Wi-Fi     ┌────────────────────────────┐
 │  your program  (Python)    │              │           ┌─▶ pai-eyes     │
 │  pai           (terminal)  │◀────────────▶│  bridge ──┼─▶ pai-voice    │
 │  live view     (browser)   │              │           └─▶ pai-body …   │
 └────────────────────────────┘              └────────────────────────────┘
               │                                            ▲
               └──────────── pai program deploy ────────────┘
                 your program then runs on the robot, no laptop needed
```

Python, JavaScript or [any language](sdk/reference/wire.md) over WebSocket.

## Tutorials

### Part 1: CLI

Control your robot from the terminal. No code.

1. [At a glance](sdk/guide/tutorials/cli/01-at-a-glance.md): run `pai robot ls`, say hello and open the live view.
2. [Topics](sdk/guide/tutorials/cli/02-topics.md): read what the robot senses, live.
3. [Services](sdk/guide/tutorials/cli/03-services.md): make it speak and nod.
4. [Your topic](sdk/guide/tutorials/cli/04-your-topic.md): publish your own messages.
5. [Move and light](sdk/guide/tutorials/cli/05-move-and-light.md): a move of your own, the ring's light.
6. [Think](sdk/guide/tutorials/cli/06-think.md): a quick line from your robot's chat model.
7. [Think slow](sdk/guide/tutorials/cli/07-think-slow.md): a task for your robot's agent, and the available models.
8. [Live view](sdk/guide/tutorials/cli/08-live-view.md): see what your robot sees and hears, in your browser.
9. [What your robot senses](sdk/guide/tutorials/cli/09-senses.md): pat the head for a nod.

### Part 2: Physical Skills

Make your robot move, light up and speak with two small files. No code. No robot? Use a virtual one: `pai robot new lamp my-lamp`.

1. [Physical Skills on your robot](sdk/guide/tutorials/skills/01-on-your-lamp.md): list them, run one, remove one.
2. [Your first Physical Skill](sdk/guide/tutorials/skills/02-first-skill.md): a pep talk with a nod and a warm light, when you ask.
3. [Proactive Skills](sdk/guide/tutorials/skills/03-proactive-skills.md): they start themselves when the robot notices something, like you arriving.
4. [Celebrate](sdk/guide/tutorials/skills/04-celebrate.md): say "I did it!" and it cheers, with a happy move and a bright light.
5. [Goodnight](sdk/guide/tutorials/skills/05-goodnight.md) (proactive): a late departure triggers a minute of warm light and a rest request.
6. [Plan my evening](sdk/guide/tutorials/skills/06-plan-my-evening.md) (think slow): its agent plans your evening while the light breathes.

### Part 3: Code your robot

The same steps in Python. [JavaScript](sdk/js/README.md) · [other languages](sdk/reference/wire.md).

1. [Connect](sdk/guide/tutorials/01-connect.md): your first program.
2. [Topics](sdk/guide/tutorials/02-topics.md): listen to the joints, read a kept value.
3. [Services](sdk/guide/tutorials/03-services.md): say one word, request one nod.
4. [Publish](sdk/guide/tutorials/04-publish.md): your own topic, read back.
5. [A reflex](sdk/guide/tutorials/05-reflex.md): a nod when someone sits down.
6. [A move](sdk/guide/tutorials/06-move.md): three poses, in degrees from standing.
7. [Camera and microphone](sdk/guide/tutorials/07-camera-and-mic.md): frames and sound, without recording.
8. [Think](sdk/guide/tutorials/08-think.md): a line from your robot's chat model.
9. [Think slow](sdk/guide/tutorials/09-think-slow.md): a task for your robot's agent, followed to its answer.
10. [What your robot senses](sdk/guide/tutorials/10-senses.md): speak when the air turns stuffy.

### Part 4: Build full programs

Complete programs in [examples/](sdk/examples/), simple to advanced.

1. [Hello nod](sdk/examples/hello-nod/README.md): back at your desk, a small nod and a warm glow.
2. [A curious look](sdk/examples/new_gesture.py): a gesture of your own.
3. [Clap twice for light](sdk/examples/clap-light/README.md): two claps switch the light, in your color.
4. [See you](sdk/examples/see-you/README.md) (think): you leave after a long sitting; it turns your way with one warm line.
5. [Light that listens](sdk/examples/sound_light.py): the room's loudness gently brightens the light.
6. [Stretch reminder](sdk/examples/sitting_nudge.py): one nudge after a long sitting.
7. [Look this way](sdk/examples/turn_to_face.py): it turns toward your face.
8. [Replay a minute](sdk/examples/record_replay.py): record a minute of topics, play it back.
9. [A little dance](sdk/examples/little-dance/README.md): music plays, it sways in time, then listens.
10. [Plan my evening](sdk/examples/plan-evening/README.md) (think slow): its agent plans your evening; you watch it think, then hear it.
11. [Focus buddy](sdk/examples/focus-buddy/README.md) (runs on the lamp all day): a quiet pomodoro of stretch, break and pride.

**Looking for an idea?** [20 things to build](sdk/guide/ideas.md), from a no-code Magic 8-ball to two lamps that call each other.

### Deploy on your robot

Run it on the robot, no laptop needed.

1. **A Physical Skill:** `pai skill deploy pep-talk` ([Part 2](#part-2-physical-skills)).
2. **A program:** `pai program deploy hello.py`. Then `pai program logs hello` and `pai program stop hello` ([guide](sdk/guide/cli.md#program-deploy--put-a-program-on-the-lamp)).
3. **No hardware:** the same on a virtual robot (programs only).

https://github.com/user-attachments/assets/08a8f109-a165-4604-be5f-39e5ec9e8d11

**More:** [Concepts](sdk/guide/concepts.md) · [The Python library](sdk/python/README.md) · [The `pai` command](sdk/guide/cli.md) · [For coding agents](sdk/AGENTS.md) · [Topics and services](sdk/reference/) · [On the robot](os/docs/bus.md) · [JavaScript SDK](sdk/js/README.md) · [Wire protocol](sdk/reference/wire.md) · [Repository layout](os/README.md#repository-layout) · [Build and test](os/README.md#build-and-test)
