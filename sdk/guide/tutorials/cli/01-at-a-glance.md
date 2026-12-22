# At a glance

## Background

`pai` talks to your robot from the terminal.
Topics carry messages. Services answer requests.

[Install the CLI](../../../../README.md#get-started), then see the available names.
Create a virtual lamp once, or reuse one from the list. Selection requests a nod.

```sh
pai robot ls
pai robot new lamp my-lamp
pai robot use my-lamp
pai robot doctor
pai topic ls
pai service ls
```

To try a [practice environment](../../environments.md), run `pai env open dj-club --robot my-lamp`.
To see a real lamp you added as `kitchen-lamp`, run `pai env open live --robot kitchen-lamp`.

Next → [Read topics](02-topics.md)
