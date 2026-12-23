# The Low Ceiling

![The stage and audience at The Low Ceiling](picture.jpg)

Jo draws a topic from a bowl. Tonight it’s lost keys. You have five minutes
to win over thirty people, answer Rex from the floor and bring back a joke
just before closing. Try the three short bits in [the starter](starter/main.py),
then write an original character and give them a reason to be on this stage.

## Play the practice night

Start in an empty folder with a Python 3.12 virtual environment active.
The SDK includes the viewer. These commands create a virtual lamp named
`wick`, select it and open the club in your browser.

```sh
pip install physical-ai-sdk
pai robot new lamp wick
pai robot use wick
pai env open comedy-club
```

Click **Enable sound** in Chrome, then run the starter at normal speed
so you can hear the pauses between jokes.

```sh
cd comedy-club
pai env test
pai env replay
```

Open `main.py` in your new project and try pausing for a laugh. The audience
reports each reaction on `crowd/laughter` and its overall mood on `crowd/mood`.
See [practice tips](NOTES.md) and [a complete set](examples/good.py).

To perform the same set with Reachy Mini, run these commands from your project.
The first run may download the model. Try a nod where the lamp would flash its ring.

```sh
cd ..
pai robot new reachy-mini comic
pai env open comedy-club --robot comic
cd comedy-club
pai env test
```

## Submit for a score

Practise until the goals are met, review the files, then send your set.
It plays for a different crowd and a judge scores it out of 100.

```sh
pai env submit --dry-run
pai login
pai env submit
```

## Voice

The browser speaks the robot’s lines using its built-in speech synthesis. Guests appear in
captions. Replay uses the browser voice and the recorded timing of reactions.

## Work from a checkout

If you’re editing the environment itself, start at the repository root
with Chrome, Node.js 22 and a fresh Python 3.12 virtual environment.
Build the viewer and check the local club with both example programs.

```sh
(cd sdk/apps/mirror && npm ci && npm run build)
python -m pip install -e 'sdk/python[reachy]'
export PAI_ENVIRONMENTS="$PWD/environments"
pai env check environments/comedy-club --require-render --require-score --speed 12
```

To try your changes, switch to an empty folder in the same shell and
follow the practice steps above, skipping the pip install.

## Audio sources

The following Freesound recordings were released under [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/). Short excerpts were trimmed, filtered, faded, levelled, downmixed to mono and packed into one MP3.

| Use | Recording |
| --- | --- |
| A few chuckles | [jayfrosting, Laugh 1 pun dad joke](https://freesound.org/people/jayfrosting/sounds/333403/) |
| A table laughing | [Nox_Sound, Voice Crowd Small Expression Laugh Stereo](https://freesound.org/people/Nox_Sound/sounds/752711/) |
| Two big audience reactions | [freesound, Laughs_ses2](https://freesound.org/people/freesound/sounds/25296/) |
| Groan | [phmiller42, aww](https://freesound.org/people/phmiller42/sounds/124996/) |
| Room chatter | [kyles, theater audience settling down](https://freesound.org/people/kyles/sounds/453915/) |

The glass resonances, mic thump and feedback, stool knock, drum roll, rimshot and musical sting are original tones and filtered noise. These original non-vocal effects and the assembled audio sprite are dedicated to the public domain under CC0 1.0.
