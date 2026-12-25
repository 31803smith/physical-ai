# The `pai` command

Run `pai --version` first. These commands require 0.1.113rc10 or later. If you have an earlier one, [install the current release](../README.md#1-set-up).
Use `pai COMMAND --help` for options. Start with `pai robot ls` to see your robots.

## Choose a robot

A model describes the body. A name selects a particular robot. For example,
`lamp` is a model and `my-lamp` is the name of the virtual lamp below.
The default virtual lamp is ready to use. The walkthrough creates a separate lamp called `my-lamp`.

```sh
pai robot new lamp my-lamp
pai robot use my-lamp
pai robot info my-lamp
pai robot doctor
pai say "Hello" --robot my-lamp
```

Creating a virtual robot starts it immediately. Selecting a robot asks it to nod.
Pass `--robot my-lamp` to target one command. To create a robot with a different model,
[install Reachy Mini support](../python/README.md#local-practice-with-reachy-mini)
and run `pai robot new reachy-mini pip`.

| Task | Command |
| --- | --- |
| List names | `pai robot ls` |
| Restart a virtual robot | `pai robot stop my-lamp` then `pai robot start my-lamp` |
| Change its name | `pai robot rename desk study` |
| Remove a robot you no longer need | `pai robot rm study` |
| Forward a connection | `pai robot forward kitchen-lamp` |

### View a real robot

On a trusted network, replace the host with the address on your robot.
Anyone on that network can control it after setup. Leave space for the nod.

```sh
pai robot add kitchen-lamp lamp-1a2b.local
pai robot use kitchen-lamp
pai robot doctor
pai env open live --robot kitchen-lamp
```

On macOS allow Local Network access for your terminal and browser.
Switch back with `pai robot use my-lamp` before trying simulated inputs.

<a id="sim--a-simulated-lamp-with-no-lamp"></a>

## Practice and build environments

[Practice a DJ set](environments.md) without an account. Run from a fresh folder.

```sh
pai env ls
pai env open dj-club --robot my-lamp
cd dj-club
pai env test --speed 4
pai env replay
cd ..
```

With `pai env test --json`, stdout contains one JSON event per line and stderr
carries the program's own output. Run `pai env test` in the working folder.
Run `pai env check` on the source folder containing `environment.json`.

Read `dj-club/PROBLEM.md`, edit `dj-club/main.py` and rerun at normal speed.
To [build a room](create-environment.md), start fresh or fork one you like.

```sh
pai env parts
pai env new night-desk --robot my-lamp
pai env fork dj-club moon-radio
pai env check environments/moon-radio --robot my-lamp --speed 4
```

Inspect unfamiliar sources first. Room code can use the simulator connection
and the checker runs Python with your permissions. To open a trusted external
source in place, run `pai env open ./shared/my-room --trust`.

## Topics and services

```sh
pai topic ls
pai service ls
```

Topics carry events and retained state. Services accept a request and return a reply.

## `topic info` · What a topic or service is

Says its type, its fields and an example, from the reference that comes with the PhysicalAI SDK: no lamp
needed. `--json` prints the whole entry.

```sh
pai topic info light/state
```

An unknown name exits 1 and names the closest ones.

## `topic sub` · Read a topic

Prints each message as it comes, until Ctrl-C. `--once` prints one and ends; it waits 5 seconds,
or `--timeout`. `--count N` ends after N messages. `--seconds` ends it after that long. A latest topic gives its kept value at once;
an event topic only what comes next.

```sh
pai topic sub light/state --once
```

It prints:

```text
on: true
colour: blue
level: 2
---
```

## `topic hz` · Measure the arrival rate

Counts the messages that reach this computer, a line a second, until Ctrl-C or `--seconds`.
`--window` sets how many messages the rate is taken over.

```sh
pai topic hz body/joint_states --seconds 3
```

It prints:

```text
average rate: 11.38 a second (window: 13)
average rate: 11.54 a second (window: 24)
average rate: 11.48 a second (window: 36)
```

## `topic pub` · Publish one JSON message

Sends one message on your own topic. It is an event: only who already listens gets it.
`--latest` keeps it for whoever listens later.

Both `pub` and `call` check JSON before connecting. Quote the whole value, use double
quotes inside it, and use finite numbers or `null`; `NaN` and `Infinity` are not JSON.

```sh
pai topic pub demo/hello '{"n":1}' --latest
```

It prints:

```text
sent on demo/hello
```

## `service call` · Request one service result

Sends one JSON request and prints the answer. For a gesture or move on `body/mood` it prints
`sent: true`, then waits for the body: `played`, or why it was dropped. `--no-wait` skips that
wait. `--timeout` (default 30 s) ends your wait, not the request.
An answer with `ok: false` is printed and `pai service call` exits 1.

```sh
pai service call body/mood '{"gesture":"nod"}'
```

It prints:

```text
sent: true
played nod
```

Stand the lamp fully first: a folded lamp answers `sent: true` to `body/gaze` and doesn't move.
A group's name, such as `pai service call skills`, lists the services in it and how to call one.

## `say` · Have the robot say a sentence

```sh
pai say 'Time for a short walk.'
```

The words are said as written (`voice/say`). It prints the robot's answer, and fails when the lamp
didn't say them (muted, dropped or refused), saying why.

## `think` · Ask the voice model

Think: one line from the robot's chat model, as the lamp, in about a second. `--system` adds
your own instructions; `--no-persona` makes it a plain model call. It only prints the answer;
`--say` has the lamp say it too, once it is printed.

```sh
pai think 'Give me one short desk-break tip.'
```

It prints:

```text
This is a stand-in answer: no model runs on the simulated lamp.
```

## `think --slow` · Follow an agent task

Think slow: hands a task to the robot's agent and prints its states, its steps where the lamp sends
them (the SDK simulator does, a lamp as shipped doesn't), then its answer.
A state that lasts repeats every 10 seconds with the time so far. Ctrl-C or `--timeout`
(default 600 s) ends your wait, not the task: don't send it again.

```sh
pai think --slow "Check tomorrow's weather."
```

It prints:

```text
queued
starting
working
step 0: Reading the request
step 1: Looking it up
step 2: Writing the answer
Here is a stand-in plan, as no agent runs here. Tomorrow looks sunny, 24 C. This evening, first take a short walk while it is still light. Then cook something simple and eat it away from your desk. Last, read for twenty minutes with the lamp dimmed warm, and go to bed early.
```

`--say` has the lamp say the finished answer, as its task news says things: at a quiet moment,
with someone there. Without it the lamp says nothing, except a lamp from before the 3 Dec
evening build, which says every answer: then the first line is a `note:` saying so, before the
task starts (with `--json`, a `{"note": ...}` line).

## `move` · Play your own poses

Each frame starts with head pitch, head roll and yaw in degrees from standing.
The final two angles are shoulder and elbow for the lamp, or right and left antenna
for Reachy Mini. A move starts and ends at zero and lasts 1.5 to 10 seconds; `--step-ms` is the
time between frames. It waits for the body, then prints `played` and the name, or fails with why
the body dropped it. `--no-wait` only sends it.

`body/joint_states` lists the joints in another order, `base_yaw`, `shoulder`, `elbow`,
`head_roll`, `head_pitch` (radians): read them by name, not by a frame's place.

```sh
pai move '[[0,0,0,0,0],[0,0,15,0,0],[0,0,0,0,0]]' --step-ms 1000 --name team-turn
```

It prints:

```text
played team-turn
```

- **The name** works like a filename: new frames under it replace the move. The body keeps 64
  names until it restarts.
- **Reach:** the base turns about ±22°; head pitch goes about 13° up and 1° down; roll is fixed.
  Other lamps may differ. A move past it is refused, saying the joint and both angles.
- **A folded lamp** takes 5 to 7 seconds to stand and may drop its first move. Stand it fully
  first, and don't send a dropped move again by itself.

## `mcp` · Your robot as tools for an agent (0.1.58)

An MCP server on stdio: an agent on your computer, such as Claude Code, starts it and uses your
lamp. It needs PhysicalAI SDK 0.1.58 or later (`pai --version`). In Claude Code:

```sh
claude mcp add lamp -- pai mcp --robot kitchen-lamp
```

Claude Desktop (`claude_desktop_config.json`), Cursor (`.cursor/mcp.json`) and other clients take the
same as JSON. Give `pai`'s whole path (`command -v pai` says it): an app does not see your terminal's
PATH. Add `"--allow-actions"` to `args` for what the table below says it adds.

```json
{
  "mcpServers": {
    "lamp": { "command": "/home/you/.local/bin/pai", "args": ["mcp", "--robot", "kitchen-lamp"] }
  }
}
```

No agent to try it with? Call a tool yourself, on a lamp or the SDK simulator, with `ROBOT` set (PhysicalAI SDK
0.1.80). With no tool named it lists them:

```sh
pai mcp --try --allow-actions
pai mcp --try voice_say '{"text": "Hello"}' --allow-actions    # "outcome": "spoken"
```

With no flag the agent can only look: `lamp_topics`, `lamp_describe`, `lamp_read`,
`actions_tools`, `apps_list`, `skills_list`, `skills_tools` and `skills_check`. Two flags give it
more:

| Flag | Adds |
|---|---|
| `--allow-actions` | What moves, speaks, lights, deploys, removes, spends a model call or writes: `voice_say`, `body_mood`, `actions_call`, `apps_deploy`, `lamp_publish` and the rest. Each says what it does at the head of its description. A `body_mood` gesture or move the body drops is the tool's error, with the body's reason. |
| `--allow-private` | What holds people's words, pictures or faces, which your agent would send to its model: topics such as `voice/heard`, `camera/jpeg` and `humans/faces/tracked`, app logs, and reminders. A topic this PhysicalAI SDK doesn't know, a program's own included, counts as private. Publishing on `privacy/…` or `voice/permission` needs it too. |

`eyes_who`, `schedule_call`, `tasks_call` and `lamp_socket` need both. There is one tool for each
[service](../reference/services.md), with its fields; `lamp_read` gives up to 20 messages of one
[topic](../reference/topics.md) within 30 s. A picture or sound inside a message is given as its
size, with `--allow-private` too: the agent gets `camera/jpeg`'s picture itself only when its call
says `"picture": true` (4 at most). Without `--allow-private`, `actions_call` runs the light,
volume, `set_timer` and `set_reminder` functions only. The flags keep an agent from acting or reading by accident. They are not a
lock: the robot's door asks no password, and a program you let the agent deploy can read all of it.

`pai mcp --help` lists the flags. Ctrl-C or the agent closing its input ends it.

<a id="deploy--put-a-program-on-the-lamp"></a>

## `program deploy` · Put a program on the lamp

Deploy a single Python file or a folder with `main.py` (up to 5 MiB) to your robot or
to a virtual lamp. Run `pai robot use my-lamp` to select the virtual lamp created above.
The separate full virtual lamp bundle does not host programs.

On the robot, your program can use Python’s standard library and `pai`.
Packages installed on your laptop are not copied.
To call a web API, use `urllib.request`.
For a [Store package](ship.md) with `app.json` and `src/`, run `pai skill check FOLDER` before `pai skill publish FOLDER`.
`--name` and `--entry` change its name and the file to run. Save this as `heartbeat.py`:

```python
import time

import pai


def main():
    while True:
        print("Heartbeat", flush=True)
        time.sleep(1)


pai.run(main)  # Ctrl-C ends it quietly; pai program stop ends it on the lamp
```

If it crashes, `pai program logs NAME` shows the error and `pai program stop NAME` stops the restarts; fix the file
and deploy it again. If you interrupt a deploy, start, stop or removal, check `pai program ls` before
retrying: Ctrl-C stops your wait, and the lamp may still finish the request.

```sh
pai program deploy heartbeat.py
```

It prints:

```text
deployed heartbeat: 1 file, 195 bytes, runs heartbeat.py
started heartbeat. Follow its output with pai program logs heartbeat -f.
```

A program that fails starts again, after 1 second, then 2, 4, up to 30. One that ends with
exit 0 is finished, until `pai program start` or the next deploy; `--always` starts it again after any
exit. In a deployed program, `pai.deployed()` gives its name. A lamp whose library is older than
yours gets yours with the program, about 1 MB, and `pai program deploy` says so in one line: `shipped
physical-ai-sdk 0.1.46 with the program; the robot has 0.1.23`.

## `program ls` · List deployed programs

Each program's name, state, pid, restarts and last exit. A state is `starting`, `running`,
`restarting`, `stopping`, `finished` or `stopped`.

```sh
pai program ls
```

It prints:

```text
name       state        pid    restarts  last exit
heartbeat  running 0 s  84333  0
```

## `program logs` · Read program output

Prints a program's last lines, up to 200, and ends. `-f` goes on with each new line until
Ctrl-C; `--seconds` goes on for that long.
Long lines come in chunks of at most 16 KiB; only the latest 200 lines or chunks are kept.

```sh
pai program logs heartbeat
```

It prints:

```text
[bridge] deployed
[bridge] started, pid 84333
Heartbeat
```

## `program stop` · Stop a program

Stops the program; it stays on the lamp.
If the reply still says `stopping` or `running`, it exits 1: check `pai program ls` and `pai program logs NAME`.

```sh
pai program stop heartbeat
```

It prints:

```text
stopped heartbeat
```

## `program start` · Start a saved program

Starts a stopped or finished program again.

```sh
pai program start heartbeat
```

It prints:

```text
started heartbeat
```

## `program rm` · Remove a program

Stops the program and removes it from the lamp.

```sh
pai program rm heartbeat
```

It prints:

```text
removed heartbeat
```

## Deploy a Physical Skill

A Physical Skill contains `SKILL.md` and `skill.toml`. Build [Pep talk](tutorials/skills/02-first-skill.md),
then run these commands from the folder containing `pep-talk/`.

```sh
pai skill deploy pep-talk
pai skill ls
pai service call skills/tools
```

Wait for `pep_talk` to appear before calling it. A lightweight virtual robot
can store a skill without executing it. Use a supported robot to try the
behaviour. Remove your deployment with `pai skill rm pep-talk`.

## Publish to the Skill Store

The Store takes a [package with app.json](ship.md) and a `src/` directory.
For package schema validation, install the check extra with
`pip install 'physical-ai-sdk[check]==0.1.113rc15'`. Use the same version as your SDK.
Run `pai skill check desk-greeter` locally. When ready to send it for review,
run `pai skill publish desk-greeter`. Publishing packs the folder and asks for
an emailed code on first use. Keep credentials out of the package.

## Submit a program or an environment

In a scored working folder, run `pai env submit --dry-run` and inspect every
file. Keep the upload within 60 files and 5,000,000 bytes before compression.
Remove secrets. `pai login` signs in to robot.autonomous.ai with a browser code.
Run `pai env submit` to send the program. It plays on the site in real time, which can take
ten minutes or more, and the command ends with a link. Sign in there and watch your run: the
site then shows its score and what to look at. The next run in that environment can start once
you have watched the last one. Ctrl-C stops the wait, not the run.

To [submit an environment you made](create-environment.md#put-it-on-the-site), give its source
folder. Add `--dry-run` to review the files first. `--remove` takes it off the site.

```sh
pai env submit environments/night-desk
pai env submit night-desk --remove
```

`pai logout` forgets both the site and Store sign-ins.

## Output and exit status

`--json` prints JSON Lines: one document a line, a failure too. A waited `pai service call body/mood`
prints two: the answer, then the body's word on whether it played.

| Exit | Meaning |
|---|---|
| 0 | done; also Ctrl-C on a stream (`topic sub`, `topic hz`, `program logs -f`) |
| 1 | the command failed |
| 2 | wrong usage |
| 3 | the robot can't be reached |
| 4 | `pai env submit`: the run played and is kept, but the judge gave no score; open the link it prints to ask again |
| 130 | Ctrl-C before a one-shot command ended (`service call`, `move`, `think --slow`, `topic sub --once`) |

Ctrl-C ends your wait only: a move, a line or a task the lamp already has goes on.

More: [the Python library](../python/README.md), [Concepts](concepts.md), and whole programs in
[Part 4](../README.md#part-4-build-full-programs).
