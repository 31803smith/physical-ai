# Create an environment

Use `pai env new porch-light --kind lamp` to specify the robot folder ID.
The default is `lamp`, currently the only kind the SDK can simulate.
The generated `environment.json` sets `robot` to the selected kind and
`scored_by` to `goals`.

From a fresh project directory, run `pai env new porch-light` and then
`pai env open porch-light`. The SDK remembers the source in
`environments/porch-light/` and creates your working program in `porch-light/`.
Read the source folder’s `AGENTS.md` for room parts, people, steps and goals.

Change the wood colour in `environments/porch-light/room/porch-light.ts`.
Save to refresh Mirror. Scene and challenge changes reload too, after any
active practice finishes. The room runs in your browser as JavaScript with
Three.js supplied by Mirror. Keep the .ts file free of TypeScript-only syntax.
You need no Node installation or viewer rebuild. Reopen to copy new assets.

Run `pai env check environments/porch-light --require-score` to validate the
folder and compare the examples in every variation. This runs Python with
your permissions. Only open and check code you trust. Rubrics without a judge
get playback checks only unless you request a score, in which case check fails.

Review each room builder as executable code. It runs in Mirror with access
to the simulator connection. The environment workflow runs Python examples
from pull requests on GitHub-hosted runners. Keep unreviewed contributions
off self-hosted runners.

### Verify the room in a browser

With Chrome or Chromium installed, `pai env check environments/porch-light`
opens a temporary headless browser to check that the room and expected people
appear. If Chrome is missing, local checks report that rendering was skipped.
Add `--require-render` to fail in that case. The pull request workflow uses
this flag and rebuilds Mirror from the candidate sources first.

When working from a source checkout, run `npm ci && npm run build` in
`sdk/apps/mirror` before checking rooms. The installed wheel includes the viewer.
