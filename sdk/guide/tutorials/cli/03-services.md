# Call services

## Background

A service takes a JSON request and returns an answer.
`pai service call` sends the request and prints the answer.

Say an exact line:

```sh
pai service call voice/say '{"text":"Hello from my terminal","exact":true}' --json
```

It prints:

```text
{"outcome": "spoken"}
```

With the SDK simulator, skip the app and height checks and go straight to the nod command.

On a real lamp, clear the space around it and run `pai robot doctor` before asking for a nod.
Check the height in the app. Two messages can appear together.

- **Folded** describes the lamp’s current position. The first gesture unfolds it, which can take about 10 seconds.
- **Asked to stand at 30%** describes a saved height. Unfolding leaves that setting in place, so movements may be smaller or skipped.

For this lesson, use 100% height. If the owner prefers a lower setting, leave it alone and
use the SDK simulator. Otherwise, ask the lamp by voice to stand up tall and check again before the nod.

```sh
pai service call body/mood '{"gesture":"nod"}' --timeout 20
```

It prints:

```text
sent: true
played nod
```

`sent: true`: the bridge sent the request. `played nod`: the nod finished.
Ctrl-C stops the wait, not the nod.

Next → [Publish your own topic](04-your-topic.md)
