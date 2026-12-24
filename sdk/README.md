# PhysicalAI SDK

Program a robot from your terminal, in Python or in JavaScript. No robot needed: practice with a virtual one in your browser.

<p><img src="media/get-started/dj-club.webp" alt="FILAMENT in the browser: a virtual lamp at the DJ booth, with a crowd dancing" width="100%"></p>

<a id="1-set-up"></a>
<a id="set-up-5-minutes"></a>

## Install

You need Python 3.10 to 3.13. Work in a [virtual environment](guide/python-setup.md).

```sh
pip install physical-ai-sdk==0.1.113rc14
```

Check it with `pai --version`.

<details>
<summary><b>Something not working?</b></summary>

- **An old version, or `invalid choice: env`:** run `hash -r`, then `pai --version` again. The commands here need 0.1.113rc10 or later.
- **Another package named `pai`:** install the SDK in a virtual environment of its own.
- **Working on the SDK itself:** run `python -m pip install -e sdk/python` from the repository root.

More in [Python setup](guide/python-setup.md).

</details>

## Practice, then get a score

Open an environment. FILAMENT is a packed club, and your robot is the DJ.

```sh
pai env open dj-club
cd dj-club
```

Read `PROBLEM.md`, then edit `main.py` yourself or ask your coding agent to. Try it as often as you like:

```sh
pai env test
```

When you're ready, send it in for an official run and a place on the leaderboard. This uploads the files in the folder, so keep secrets out of it.

```sh
pai login
pai env submit
```

You get a link. Watch your run there, and the site shows you its score.

See the other environments with `pai env ls`. [The full guide](guide/environments.md) covers replays, faster practice and other robots.

## Use a real robot

Put the robot and your computer on the same network. Use one you trust: anyone on it can control the robot.

Find your robot with `pai robot ls`, then pick it with `pai robot use NAME`. It nods. Now see what it can tell you:

<!-- checked: read-only -->
```sh
pai topic ls
```

[Connect a robot, step by step](guide/README.md#connect-a-real-robot)

<a id="part-2-physical-skills"></a>
<a id="part-4-build-full-programs"></a>

## Find your next step

| I want to | Read |
|---|---|
| Write my first program | [First program](guide/README.md#write-your-first-program) |
| Learn step by step | [Tutorials](guide/tutorials/README.md) |
| Copy something that works | [Examples](examples/README.md) |
| Get an idea for a project | [Project ideas](guide/ideas.md) |
| Let my coding agent do the work | [Guide for coding agents](AGENTS.md) |
| Make my own environment | [Create an environment](guide/create-environment.md) |
| Give a robot a skill, without code | [Physical Skills](../README.md#part-2-physical-skills) |
| Build a full program | [Full programs](../README.md#part-4-build-full-programs) |
| Run my program on the robot | [Deployment](../README.md#deploy-on-your-robot) |

**Look something up:** [`pai` commands](guide/cli.md), [Python](python/README.md), [JavaScript](js/README.md), [key concepts](guide/concepts.md), [topics and services](reference/README.md), [wire protocol](reference/wire.md), [what's new](CHANGELOG.md).
