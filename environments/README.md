# Robot environments

Try [FILAMENT](dj-club/), a club where the lamp plays six records and takes
requests from the dance floor. Use Python 3.12 and Chrome. In a fresh
virtual environment with the release that includes these rooms, run

```sh
python -m pip install -U physical-ai-sdk
pai env ls
pai env open dj-club
cd dj-club
pai env test
```

Enable sound in the viewer. Read `PROBLEM.md` and `TOPICS.md`, edit
`main.py`, and run `pai env test --speed 4` for a faster pass. Inspect
`runs/last.json` or run `pai env replay` to see how the set went.
The local crowd is for practice. Official runs use a different crowd
and play in real time.

**Submit for a score.** In a folder marked `[scored]`, review the files you’ll
upload, then run `pai login --site` and `pai env submit`. Local practice
needs no account. Practice-only rooms evaluate goals on your computer.

**Fork FILAMENT.** Stop the simulator and return to the parent directory.
Use an unused name for the copy.

```sh
pai sim stop
cd ..
pai env new moon-radio --from dj-club
pai env check environments/moon-radio --require-render --require-score --speed 4
pai env open moon-radio
```

Edit the room in `environments/moon-radio/` and the player in `moon-radio/main.py`.
For a fresh scene, run `pai env new desk-bell`. Each new source folder includes
`AGENTS.md` with examples and the available parts.

## Practice locally

Run `pai env open dj-club` again from the parent directory to reconnect without replacing your
edits. Use `--no-open` for a printed link. A separate background simulator
must finish first. Test runs your local Python program with your permissions
and sets `ROBOT` to the local simulator. Review unfamiliar code before testing.
Use `pai env test --speed 2` for a quicker look. Simulated speech and moves
follow playback speed. Speaker audio and Python's `time.sleep` use real time.

## Make your own environment

1. From the repository root, build the included rooms with `(cd sdk/apps/mirror && npm ci && npm run build)`. Run `python -m pip install -e sdk/python`, then `export PAI_ENVIRONMENTS="$PWD/environments"` and `pai env new parcel-window --author "Your name"`.
2. In `environments/parcel-window/`, edit `scene.json` for people and places, `room/parcel-window.ts` for 3D objects and `challenge.json` for the problem, steps and goals.
3. After changing kit geometry, run `pai env check environments/parcel-window --write-physics`. Edit `starter/main.py`, `examples/good.py` and `examples/weak.py`, then run `pai env check environments/parcel-window --require-score` from the root.
4. Run `pai env open parcel-window` and inspect the room in Chrome.
5. Run `cd parcel-window && pai env test` to watch the starter. Try `pai env test --variation 1` if you added a second case, then `pai sim stop`.

## One directory per environment

The table describes the source folders in this repository. A pip install gives you
the viewer and downloads the files needed to run a scenario. To try the examples,
get them from this repository and save a copy of your own `main.py` first.

**Review code before you run it.** Room builders are executable TypeScript.
They run in the viewer with access to the simulator. The checker runs Python
examples with your local permissions.

Use `pai env new my-desk --kind reachy-mini` for a single robot.
To support multiple bodies, list them under `robots`. Interactive open offers
a picker. Scripts reuse the last choice or the first supported entry.
`pai env check` checks each declared body. Pass `--kind` for one body or
before writing an opening picture or physics. A `reachy-mini` mount in
`physics.json` overrides the lamp mount for that body.

Use [photo-booth](photo-booth/) as the reference. Put one directory under
`environments/` at the repository root. Its name uses lowercase letters,
digits and single hyphens between words. Use UTF-8 throughout.

| Path | Contents |
| --- | --- |
| [environment.json](photo-booth/environment.json) | `name` matches the folder, `title` labels it, `teaser` describes the task, `author` credits its creator and `version` is a semantic version. |
| `environment.json` → `robots` | Nonempty ordered list of unique robot IDs, e.g. `["lamp", "reachy-mini"]`. This takes precedence over the legacy `robot` string. With neither field the SDK assumes `lamp`. |
| `environment.json` → `scored_by` | Use `"judge"` for official scoring against a rubric or `"goals"` for local practice goals. The format leaves room for future rules such as fastest time. |
| [scene.json](photo-booth/scene.json) | Complete `pai sim` scene with `scene` set to 1, matching `name`, a `title`, the full `place` and an array of public `moments` (usually empty). Include all people, spots and place overrides here. |
| [challenge.json](photo-booth/challenge.json) | One job with `room` equal to the slug, `starter` set to `starter/`, default `facts` and an ordered `practice` array. Each entry contains a problem, a simulator moment and public scoring criteria (`name`, `say`, `points`) or local practice goals. |
| [room/](photo-booth/room/) | `<name>.ts` exports `build(ctx)` using the viewer's shared `./index` types and `./kit`. Keep art alongside it and prefix asset names with the slug. Use `/mirror/rooms/<filename>` in the viewer. |
| [physics.json](dj-club/physics.json) | For rooms with `"physics": "mujoco"`, defines the lamp mount, fixed bodies and loose objects in metres. Match loose body IDs to meshes. |
| [FILAMENT music](dj-club/challenge.json) | `"music": "club"` in the manifest enables the deck. The crate lives in `facts.crate`. Keep [the crowd renderer](dj-club/room/dj-club-crowd.ts) beside the room builder. |
| [starter/](photo-booth/starter/) | A runnable `main.py` and optional `facts.json`. Programs connect with `pai.connect()` and can read current facts with `pai.latest("sim/facts")`. |
| [NOTES.md](photo-booth/NOTES.md) | Optional practice tips included in the generated `PROBLEM.md`. |
| [examples/](photo-booth/examples/) | `good.py` and `weak.py` illustrate contrasting approaches. Try one in place of your working `main.py`. |
| [picture.jpg](photo-booth/picture.jpg) | Card image. Use this relative path for the challenge picture. |
| `voices/` | Optional recorded lines under `<moment>/v0/` with `manifest.json` mapping spoken lines to audio filenames. |

Give each practice a unique `name`, a `title`, a `problem`, a positive duration
in seconds and timed `steps`. It can set `start`, `topics` and `facts`.
Use `--variation 0` for the first practice or `--variation 1` for the next.
Include only public practice content and assets you can redistribute.

## Distribution

The SDK reads folders directly in a source checkout. Build the viewer when
changing TypeScript. No catalog edits are needed. Release builds from a Git
checkout include the viewer code and a small catalog of metadata, the Git
revision and SHA-256 digests. Build from a committed tree so the files at
that revision match the catalog. Source distributions retain the same index.

Listing works offline. On first open the SDK downloads the selected data,
starter and assets from that revision of this repository, verifies each file
and caches it under `$XDG_CACHE_HOME/physical-ai/environments` (default
`~/.cache/physical-ai/environments`). Later opens reuse verified files.
The working folder keeps `.pai-env.json` with the environment name, version
and simulator address. Keep it beside your program.
