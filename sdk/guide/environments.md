# Practice in a local environment

Run `pai env ls` for the catalog that ships with your SDK. Choose a name, then
run `pai env open photo-booth` from a directory where you want a new folder.
Read `photo-booth/PROBLEM.md`, edit `main.py` there and run `pai env test`
inside that folder. This runs your program with your local permissions.
Use `--variation 1` to select the second scenario where available, or
`--speed 4` for faster practice. Stop the simulator with `pai sim stop`.

Listing works offline. The first open fetches the selected starter, public
practice data and room assets from the SDK's pinned Git revision. The SDK
checks their SHA-256 hashes and reuses verified files under
`$XDG_CACHE_HOME/physical-ai/environments` (by default under `~/.cache`).
Reopening preserves your program and edited guide. An editable checkout uses
its own root `environments/`. Developers can set `PAI_ENVIRONMENTS` to an
absolute directory to try another set of local folders.

Each environment names a robot by its folder ID under `robots/`. Use
`pai env ls --kind lamp` to filter the catalog. The SDK lists all robot
types and currently simulates `lamp`. The JSON listing includes `robot`
and `scored_by`. The latter identifies the scoring rule, currently `judge`
for official scoring or `goals` for local practice.
