# PhysicalAI developer kit

[Set up your robot](../README.md#set-up-your-robot) with a simulator or a real robot.
Then [write your first program](../README.md#write-your-first-program) in the terminal, Python or JavaScript.

<a id="1-set-up"></a>
<a id="set-up-5-minutes"></a>

## Install a specific release

In a [Python 3.10+ virtual environment](guide/python-setup.md), install the [published kit](CHANGELOG.md).
Use a separate environment if you already have another package named `pai`.

```sh
pip install physical-ai-sdk==0.1.113rc10
```

The grouped commands in this guide require 0.1.113rc10 or later. Earlier releases, including rc9, use the previous commands. To use the named-robot CLI from this checkout, run `python -m pip install -e sdk/python` from the repository root. Run `hash -r` in zsh and verify with `pai robot ls`.

Use a trusted network. The bridge starts automatically after setup, so anyone on that network can control the robot. Run `pai robot ls` and select your robot with `pai robot use NAME` before listing its topics. Selection asks the robot to nod.

<!-- checked: read-only -->
```sh
pai topic ls
```

## Build with the kit

- [CLI](guide/cli.md) · [Python](python/README.md) · [JavaScript](js/README.md) · [Coding agents](AGENTS.md)
- [Key concepts](../README.md#key-concepts) · [Tutorials](../README.md#tutorials) · [Project ideas](guide/ideas.md)
- <a id="part-2-physical-skills"></a>[Physical Skills](../README.md#part-2-physical-skills) · <a id="part-4-build-full-programs"></a>[Full programs](../README.md#part-4-build-full-programs) · [Deployment](../README.md#deploy-on-your-robot)
- [Topics and services](reference/) · [Wire protocol](reference/wire.md)
