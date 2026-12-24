# Create an environment

Choose a virtual robot from `pai robot ls`. After [installing Reachy Mini support](../python/README.md#local-practice-with-reachy-mini),
run `pai robot new reachy-mini pip` once and pass `--robot pip` to `pai env new`
and `pai env open`. The source lists model IDs under `robots`. New rooms use
local practice goals. Run `pai env parts` to see what you can add.

From a fresh project directory, run `pai env new porch-light` and then
`pai env open porch-light`. The SDK remembers the source in
`environments/porch-light/` and creates your working program in `porch-light/`.
Read the source folder’s `AGENTS.md` for room parts, people, steps and goals.

Try the program before editing the scenery. Run `(cd porch-light && pai env test --speed 4)`.
Maya rings the bell. The starter says “Hello!” and misses the welcome goal.
Change the line in `porch-light/main.py` to `pai.say("Welcome!")` and run it again.
Look for one goal met. This changes your working program. Edit the copy under
`environments/porch-light/starter/` to change what another developer starts with.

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

### Put it on the site

Run `pai env submit environments/porch-light --dry-run` to review the files, then
`pai login` and `pai env submit environments/porch-light`. The site checks the
files and that the room draws, which can take a few minutes, and says what to fix.
Then only you can see it, signed in, until the site's team approves it. After that anyone
can open it, practise in it and submit a program. The site's AI judge scores each run out
of 100: part for meeting your goals, the rest for how well it plays. Its
goals and starter are public then. Its examples are never handed out.
Submit it again to update it: everyone else keeps the approved version until the new
one is approved. `pai env submit porch-light --remove` takes it off.

The site plays new environments with the lamp, so keep `lamp` in `robots`. Stay within
60 files and 20 MB, 12 scenarios including variations, and 10 minutes for all of them together.
Give every scenario at least one goal. To say more on the environment's page, add these
optional lines to a scenario in `challenge.json`:

```json
"goal": "Make a tired guest feel expected.",
"happens": [["Maya walks in.", "It is late."], ["She rings the bell.", "That is your moment."]]
```

### Verify the room in a browser

With Chrome or Chromium installed, `pai env check environments/porch-light`
opens a temporary headless browser to check that the room and expected people
appear. If Chrome is missing, local checks report that rendering was skipped.
Add `--require-render` to fail in that case. The pull request workflow uses
this flag and rebuilds Mirror from the candidate sources first.

When working from a source checkout, run `npm ci && npm run build` in
`sdk/apps/mirror` before checking rooms. The installed wheel includes the viewer.

## Fork an existing environment

From the parent directory run `pai env fork dj-club moon-radio`. Change the
sign in `environments/moon-radio/room/moon-radio.ts` and open it with
`pai env open moon-radio`. Keep the original credit. Run
`pai env check environments/moon-radio --speed 4` to compare the examples
across supported models. Pass `--robot pip` to check only Pip.

## Choose a voice for local comedy practice

Run `pai env open comedy-club` and enable Sound for browser speech.
To choose a paid voice, in the working folder’s `facts.json` set `"voice": "talia"`. The choices are `baxter` (default),
`talia`, `elara` and `eldrin`. To switch during a run, call
`pai.publish("comedy/voice", {"voice": "elara"}, latest=True)` before speaking.

For optional paid audio, set `ELEVENLABS_API_KEY` in your shell before starting
the virtual robot. Restart an existing robot to pick up the key. Keep it out of
your project. When you enable Sound during practice, the simulator sends spoken
text directly to ElevenLabs using your account. Each run allows up to 20 distinct
voice and line combinations totaling 1,800 characters. If the key is absent, the provider fails or the budget runs out, the viewer
uses browser speech when available. Replays use browser speech.
