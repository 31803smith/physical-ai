# Practice in a local environment

`pai env` has existed since 0.1.113rc9; the hackathon SDK is 0.1.113rc14.
In a virtual environment with zsh or bash, refresh the shell’s command
cache after installation.

```sh
python -m pip install -U "physical-ai-sdk>=0.1.113rc14"
hash -r
pai --version
pai env ls
```

If `pai env` says `invalid choice: env`, run `type pai` to see which
executable comes first on your PATH. Run `hash -r`, then check that
`pai --version` reports 0.1.113rc14 or later. If it still points to an
older installation you want to use, repeat the install command in that
environment. If pip cannot find a matching release, check whether your
package index offers 0.1.113rc14 or later.

From a fresh project directory, pick a name from `pai robot ls` or create a
virtual lamp named `my-lamp`. Run the first line only once. Opening an environment
without a suitable robot can create a compatible virtual one for you.

```sh
pai robot new lamp my-lamp
pai env ls
pai env open dj-club --robot my-lamp
cd dj-club
pai env test --speed 4
pai env replay
```

Enable sound in the viewer. Read `PROBLEM.md` for the challenge, `TOPICS.md`
for messages and `AGENTS.md` for the programming loop. Edit `main.py` to change
the opening track. Check the first `music/play` in `runs/last.json`, then rerun
at normal speed with `pai env test`. Python runs with your permissions.
For rooms with a second scenario, select it with `pai env test --variation 1`.

**Submit a scored run.** Check the files with `pai env submit --dry-run`.
Remove private data. Run `pai login`, then `pai env submit`. Official runs
play in real time, which can take ten minutes or more. The command ends with a link, not a
score: sign in there, watch your run for about a minute, and the site shows its score out of
100 and what to look at. Watch a run before you submit the next one in that environment.
Practice on your computer has no limit. In an environment that someone submitted, meeting
its goals earns part of the score.

**Submit an environment you made.** Run `pai env submit environments/my-room`. The site
checks it and that its room draws. Only you can see it, signed in, until the site's team approves
it. Then anyone can open it, practise in it and submit programs for a score. Submit it again to update it. `pai env submit my-room --remove` takes it off. Open somebody else's with
`pai env open their-room --trust`, after you decide to trust its code.

**Switch robots.** [Install Reachy Mini support](../python/README.md#local-practice-with-reachy-mini). Run `cd ..` and `pai robot new reachy-mini pip`. Reopen with
`pai env open dj-club --robot pip` to test the same program on Pip.
Reachy Mini needs Python 3.11 to 3.13. The lamp works on 3.10 to 3.13,
or 3.14 without physics. FILAMENT uses physics. Stop your virtual robots
with `pai robot stop pip` and `pai robot stop my-lamp`.

## Environment files

Listing works offline. The first open fetches the selected starter, public
practice data and room assets from the SDK's pinned Git revision. The SDK
checks their SHA-256 hashes and reuses verified files under
`$XDG_CACHE_HOME/physical-ai/environments` (by default under `~/.cache`).
Reopening preserves your program and edited guide. An editable checkout uses
its own root `environments/`. Developers can set `PAI_ENVIRONMENTS` to an
absolute directory to try another set of local folders.

Use [Create an environment](create-environment.md) to make your own or fork FILAMENT.
