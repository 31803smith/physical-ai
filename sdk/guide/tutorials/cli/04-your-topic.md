# Publish your own topic

## Background

Add your own topics under a prefix of yours, such as `demo/team`.
`--latest` keeps the last value for late listeners. Without it, a message is a one-time event.

Use the same selected robot in both terminals. Publish a value, then read it back.

```sh
pai topic pub demo/team '{"ready":true}' --latest
```

It prints:

```text
sent on demo/team
```

```sh
pai topic sub demo/team --once --timeout 2 --json
```

It prints:

```text
{"ready": true}
```

In Mirror, open **Tools** and find `demo/team` under **Topics**.

For an event, open another client terminal. Activate the same environment,
check the selected name with `pai robot ls` and run
`pai topic sub demo/team_event`. Leave it waiting for the topic. Return to the first client terminal.
Publish twice: the first publish makes the topic, and the listener may miss it.

```sh
pai topic pub demo/team_event '{"button":"pressed"}'
```

It prints:

```text
sent on demo/team_event
```

```sh
pai topic pub demo/team_event '{"button":"pressed"}'
```

It prints:

```text
sent on demo/team_event
```

The listener prints `button: pressed`, then `---`. Ctrl-C stops it.

Next → [Move and light](05-move-and-light.md)
