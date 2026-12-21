# Deploy a program or submit a skill

A Python program runs on your selected robot. Use `pai program deploy main.py`.
A Physical Skill with `SKILL.md` and `skill.toml` uses `pai skill deploy`.
See [the command guide](cli.md) for both workflows.

To send a Store package, prepare `app.json` and `src/` as shown below.
Check it locally with `pai skill check desk-greeter`. When ready, run
`pai skill publish desk-greeter` to pack and send it for review.
The first Store submission asks for a separate emailed code. Site login
uses a browser code. `pai logout` clears both sign-ins.

## Choose the right package

A program imports `pai` and has a Python entry point. A Store app uses
`lampos`, lists grants in `app.json` and keeps its code in `src/`.
Use the FakeLamp example below to test a Store app on your computer.
An app that needs the internet declares `"net": true` in `app.json`.

## Run your app

An app is a program packaged to run on the lamp by itself. With no robot you run it against `FakeLamp`, a
stand-in lamp that records what the app asks of it.

**1. The second install.** `pip install physical-ai-sdk` gives `pai`, not `lampos`, which an app imports
(`pip install lampos` from PyPI fails). Install it from GitHub into the same environment; it needs `git`:

```sh
pip install "git+https://github.com/autonomous-ai/physical-ai@main#subdirectory=os/crates/tasks/script-helper"
```

No `git` on the machine? Download the repository as a ZIP from GitHub, unpack it, and run
`pip install ./physical-ai-main/os/crates/tasks/script-helper` instead.

(The SDK's [Install](../../os/crates/tasks/script-helper/README.md#install) has the clone way and Python notes.)

**2. The app's folder**: `app.json` and `src/`. This is the smallest `app.json` the check takes, in a folder
`desk-greeter` beside `src/desk_greeter.py`; `grants` is what the app may use (`speak`, `light`, `body`, ...):

```json
{"version": "1.0.0", "title": "Desk greeter", "runtime": {"name": "python3", "entry": "desk_greeter"},
 "grants": ["speak", "light"], "triggers": [], "min_build": 15672}
```

`desk-greeter/src/desk_greeter.py` (an app uses `connect_app()`, not `connect()`):

```python
import asyncio

from lampos import Lamp


async def main():
    async with await Lamp.connect_app() as lamp:
        await lamp.light("warm", level=3)
        await lamp.say("Hi, I am at my desk.")


asyncio.run(main())
```

**3. Check it**: Run `pai skill check desk-greeter` to validate the package before publication.

**4. Run it against FakeLamp.** Save as `try_app.py` beside `desk-greeter`; `python try_app.py`:

```python
import asyncio
import os
import sys

from lampos.testing import FakeLamp


async def main():
    async with FakeLamp(app=True, app_name="desk-greeter", app_grants=("speak", "light")) as fake:
        env = dict(os.environ, PAI_APP_SOCKET=fake.app_path)
        app = await asyncio.create_subprocess_exec(sys.executable, "desk-greeter/src/desk_greeter.py", env=env)
        if await app.wait():
            raise SystemExit("The app failed")
        print("lit:", [(r["colour"], r["level"]) for r in fake.asked("light")])
        print("said:", [r["text"] for r in fake.asked("say")])


asyncio.run(main())
```

It prints `lit: [('warm', 3)]` and `said: ['Hi, I am at my desk.']`. A grant the app does not hold is refused,
so add what it needs to both `app.json` and `app_grants`. Publishing packs the folder automatically.

**`app.json` and `lamp-skill.json`.** You write `app.json`. The packer writes `lamp-skill.json` into the
`.tar` from it, adding `format`, `kind` and the list of files; never write or edit that one. Checking
a folder, the errors name `app.json`. Checking a packed `.tar`, or in an answer from the Store or the
lamp, `lamp-skill.json` means your `app.json` as it was packed: fix `app.json` and pack again.

**What `check` does not check.** It reads the package as the Store does. A Python file it cannot
parse is a warning; it does not judge what your code does (an `os.system` call passes; on the lamp
your app runs as its own unprivileged user). Nothing is `pip install`ed for your app: put the pure
Python code it needs in `src/`.

Every field and Store command is in the SDK's [Publish your app](../../os/crates/tasks/script-helper/README.md#publish-your-app).
