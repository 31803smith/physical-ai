# Developer guide

Make a robot say hello and nod. Pick one setup, then run the same program
from the terminal, Python or JavaScript.

## Set up your robot

[Install the PhysicalAI SDK](../README.md#1-set-up) to get the `pai` command and the
Python package. Keep the same terminal open for the steps below.

### Use the simulator

Use the default virtual lamp or start one with an unused name. Select it to see a nod.

```sh
pai robot new lamp my-lamp
pai robot use my-lamp
pai robot doctor
```

Use `pai env open dj-club --robot my-lamp` to [practice a DJ set](environments.md).
When you finish, stop this robot with `pai robot stop my-lamp`. Start it again
with `pai robot start my-lamp`. Run `pai robot ls` to see names you can reuse.

### Connect a real robot

Put the robot and computer on the same trusted network. The SDK bridge is
on by default after setup. Anyone on that network can control the robot
and deploy programs without pairing. On a desk lamp, use **</> → Connect SDK**
in the app to turn access off or back on.

Substitute the host on your robot’s label. Check the space around its head
before selecting it. The robot nods when it connects.

```sh
pai robot add kitchen-lamp lamp-1a2b.local
pai robot use kitchen-lamp
pai robot doctor
pai env open live --robot kitchen-lamp
```

Check that the bridge answers at the address you chose. On macOS, allow
your terminal under **Privacy & Security → Local Network** if discovery fails.

## Write your first program

Choose one version. Expect “Hello, world” and one nod. If your robot has
no moving head, skip the nod. Use `pai service ls` to see what it can do.

### CLI

```sh
pai say "Hello, world"
pai service call body/mood '{"gesture":"nod"}'
```

Try [a quick answer](tutorials/cli/06-think.md) or
[send the robot's agent a task](tutorials/cli/07-think-slow.md).
The simulator returns sample answers.

### Python

Save this as `hello.py` and run `python hello.py` in the environment where you installed the PhysicalAI SDK.

```python
import pai

with pai.connect() as robot:
    robot.say("Hello, world")
    robot.gesture("nod")
```

### JavaScript

Use Node.js 22 or newer. For a virtual robot, set `ROBOT` to the address printed by `pai robot info my-lamp`. [Install the JavaScript package](../js/README.md#set-up)
in your project. Save this as `hello.mjs` and run `node hello.mjs` in the
terminal where you set up the robot.

```js
import * as pai from "@autonomous-ai/physical-ai";

const robot = await pai.connect();
try {
  await robot.call("voice/say", { text: "Hello, world" });
  await robot.call("body/mood", { gesture: "nod" });
} finally {
  robot.close();
}
```

## Next steps

Follow the [tutorials](tutorials/README.md), try the [examples](../examples/README.md)
or look up [Python setup](python-setup.md), [commands](cli.md), [concepts](concepts.md) and
[topics and services](../reference/README.md).
