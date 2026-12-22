"""The name, trained on the lamp's own microphone (docs/bare-name.md, "On the lamp's own recordings").

Generated speech heard the bare "Lamp" in 86 % of English calls off the lamp, and on lamp-4ace's
mic2, through its speaker and canceller, in one voice of three (#705, 18 Oct: Daniel's two bare
calls at 0.82 and 0.57, Samantha's and Karen's four under 0.30). So the next model learns from
the lamp's own recordings of played voices, and is judged only on voices it never heard.

Three commands, run on a laptop or the office Mac, never on the lamp:

    python lamp.py lines VOICES.txt > plays.txt
        The play list for the scenario player, `Voice|text|seconds`, from `say -v '?'`'s output:
        English speaking voices only (macOS's novelty voices left out), up to twelve, taken in turn
        from each English locale; calls and negatives spread over them, about 15 minutes in all.

    python lamp.py train --front DIR --plays PLAYED.tsv RECORD.jsonl... [--negatives RECORD.jsonl...]
                         [--windows WAKE_DATA_DIR...] [--office STARTS.tsv...] [--office-most-min M]
                         [--hidden 64,64] [--compare NAME.onnx...] [--rescue NAME.onnx [--gates 0.1,0.3,0.5]]
                         [--folds 3] [--out name.onnx]
        DIR holds the two fixed models (the installed melspectrogram.onnx and embedding_model.onnx).
        PLAYED.tsv: one line a played line, `UNIX_MS<TAB>VOICE<TAB>KIND<TAB>TEXT`, KIND one of
        bare, hey, oi (calls) or near, mid, other (not calls); UNIX_MS when it began to play.
        RECORD.jsonl: `lamp-bus record DIR mic2/audio --max-mb 160` while they played (its
        messages carry their own times, so no anchor is needed; at the default 64 MiB a recording
        stops after about 19 minutes). --negatives: recordings with no call at all
        (an empty office, the lamp telling stories), every step a negative.
        --windows (candidate 3, #11876): wake data folders `wake_inputs.py` wrote from the recording
        day's windows (`wake_windows.py`: 1.5 s before a name event to 3 s after, 16 kHz mono).
        positives.tsv's windows are calls (a person's, or the bench's "Hey Lamp"), labelled as a played
        call is, the call taken to begin --window-lag (1.2 s, WINDOW_LAG_S) before its first hearing,
        which is 1.5 s into the window. The model's first score is 2.03 s into any sound, so from the
        WAV alone a call has no step of its own: --window-parts STARTS.tsv... takes each window's sound
        from the room's parts kept whole (#12302), --window-pre (3 s) before its hearing, where one
        part holds it; with --window-pad, a window no part holds has the room before its call (its
        first 0.3 s, the lead less the lag) mirrored in front of it to the same lead, never the call. --window-sources person,bench: only windows of those sources
        (wake_inputs.py's; all by default), e.g. `person` to keep the live test's played voices out.
        negatives.tsv's are not calls (lines the
        lamp held, a cough, the room), every step a negative; unsure.tsv's are left out. People's
        windows are held out in --folds groups, as voices are, by the hour of their hearing.
        --office: `wake_windows.py`'s starts.tsv (the room's sound kept whole, the office hours), every
        step a negative but within 10 s of a positive or unsure window's hearing, which is cut out. A
        call neither heard nor near leaves no window, so it stays in as a negative: the calls the model
        most needs are the ones this can't cut.
        --office-exclusions EX.json...: `wake_exclude.py --json`'s stretches cut too, every line the
        voice knew as a call among them, as the wake gate cuts them.
        Give only the parts the wake gate (`wake_gate.py --office`) won't score: what is trained on is
        no measure of false wakes. --office-most-min: at most this many minutes of it, the parts in
        their order.
        --hidden: the MLP's hidden layers, `64,64` as before; a larger one (`128,128`, `256,128,64`)
        for the room's sound (hear-m2's NO-GO on candidate 2, 21 Dec).
        It trains `--folds` models, each on the voices of the other folds and without one stretch
        of the voiceless negatives (the gaps, --negatives), and scores each call and each stretch
        only by the model that never heard it. False hearings are counted in all and by source:
        the near, mid and other lines, the gaps (the lamp's own answers, the room) and the quiet
        recording. Then one model on every voice, `--out`.
        --compare scores the same steps with other name models (the installed one, the bare-name
        one) for a table side by side.
        --rescue: the two models together, a table for each gate G in --gates. A step's score is
        the given model's (the installed one), or, where that model reached G at this step or in
        the 1 s before it in the same recording, the higher of it and the trained folds' held-out
        score: the installed model as the gate, the trained one only to rescue a call it half
        heard (#1546, the first builder's 19:44). The tables count what `lamp-name` would say if
        it ran both on each step and kept the rule on that score.

    python lamp.py dry-run --front DIR [--compare NAME.onnx...] [--rescue NAME.onnx] WAV...
        The same pipeline on speech files and made-up plays, to show it runs end to end; its
        numbers mean nothing.

The model is `train.py`'s "flat" shape (Flatten, Gemm, Relu, Gemm, Relu, Gemm, Sigmoid, a Gemm
and Relu more for each further hidden layer) on `[1, 16, 96]`, the scaling folded into the first
layer, so `hear.rs` runs it as `name.onnx`. It is fitted with scikit-learn's MLP (no torch).
Played voices, and with --windows or --office the room's own sound: kept on the training machine
only, never posted (the PM's rules on #12233); only counts leave it.
"""

from __future__ import annotations

import argparse
import base64
import json
import random
import sys
from pathlib import Path

import numpy as np

import shared  # noqa: F401  (models/training/stop on the path)
from features import FrontEnd, score_time, stacks
from hearing import hearings

RATE = 16_000
CALLS = {"bare", "hey", "oi"}
KINDS = CALLS | {"near", "mid", "other"}
# A call's steps that are its own: a score at window end from 0.35 s to 1.6 s after the line began
# holds the name (a bare "Lamp" ends about 0.4 s in, "Hey Lamp" about 0.8 s). The rest of the call,
# to 4 s, is neither: its own follow-on words, and the lamp's answer.
CALL_FROM, CALL_TO, CALL_AFTER = 0.35, 1.6, 4.0
LEASTS = (0.5, 0.9, 0.98)
# --rescue: the gate looks back this many steps, this one included (1 s at 80 ms a step).
RESCUE_STEPS = 13
# --windows: a window's sound begins this long before its first hearing (wake_windows.py PRE_S).
WINDOW_PRE_S = 1.5
# --window-lag: how long after a call began pai-name dates its hearing (said.rs: the score time of its
# first step at the bar, already partway into the call). Measured on sitting 2 (21 Dec, the installed
# model, played calls on the lamp's clock): "Hey Lamp" a median 1.20 s at the 0.9 bar (6 calls) and
# 1.17 s at the 0.5 near bar (17); a window's call is labelled from its hearing less this (Reviewer 1's
# HOLD on #12309).
WINDOW_LAG_S = 1.2
# --window-parts: a window's sound taken from the room's parts kept whole, this long before its
# hearing. The model's first score is 2.03 s into any sound (`features.score_time(0)`), so a
# WAV's 1.5 s before the hearing ends before a call's own steps (0.35 s to 1.6 s after it began, the
# call 1.2 s before the hearing): from a WAV alone a call has no step to learn.
WINDOW_PART_PRE_S = 3.0
# People's windows are held out by the hour of their hearing (the lamp's clock), each hour wholly in
# one fold, so a missed call and its second try seconds later are never on both sides (hear-m2's P2
# on #12309).
FOLD_BLOCK_S = 3600.0
# --office: the room's sound this near a positive or unsure window's hearing is cut out, and a piece
# left shorter than this is dropped.
OFFICE_EXCLUDE_S, OFFICE_PIECE_S = 10.0, 30.0

FOLLOW_ONS = [
    "what time is it?", "are you there?", "make the light a little warmer.", "tell me a joke.",
    "how are you?", "what's the weather like?", "turn it down a bit.", "set a timer for five minutes.",
    "can you hear me?", "good morning.",
]
NEGATIVES = {
    "mid": ["Turn on the lamp in the hall.", "That lamp is new.", "My lamp needs a bulb.",
            "Leave the lamp on tonight.", "The lamp by the window is broken."],
    "near": ["The lamb was lovely.", "Meet me at the lab.", "We went to camp last summer.",
             "Pass me the clamp.", "Lan, are you coming?", "Sam, what time is it?"],
}
# macOS's novelty voices, which `say -v '?'` lists among the English ones (#705, 18 Oct: the first
# sitting's first twelve were mostly these). Calls are made by speaking voices only.
NOVELTY = {"Albert", "Bad News", "Bahh", "Bells", "Boing", "Bubbles", "Cellos", "Deranged", "Good News",
           "Hysterical", "Jester", "Organ", "Pipe Organ", "Superstar", "Trinoids", "Whisper", "Wobble", "Zarvox"}
VIETNAMESE = ["Lamp ơi, mấy giờ rồi?", "Lamp ơi, bật đèn lên.", "Lamp ơi, kể chuyện cười đi."]


def lines(voices_file: str) -> None:
    """The play list: per English voice, 5 bare calls and 3 "Hey Lamp" (7 s each, room for the
    lamp's answer) and 3 negatives (5 s); a Vietnamese voice says "Lamp ơi" if there is one."""
    english, vietnamese = [], []
    for row in open(voices_file, encoding="utf-8"):
        parts = row.split()
        if len(parts) < 2:
            continue
        # `say -v '?'`: NAME  LOCALE  # sample; a name may hold spaces, the locale is xx_YY.
        locale = next((p for p in parts if len(p) == 5 and p[2] == "_"), "")
        name = row.split(locale)[0].strip() if locale else ""
        if locale.startswith("en_") and name and name not in NOVELTY:
            english.append((locale, name))
        elif locale.startswith("vi_") and name:
            vietnamese.append(name)
    rng = random.Random(0)
    # Up to twelve speaking voices, taken in turn from each English locale, so that every accent the
    # Mac has is heard before any one gives a second voice.
    by_locale: dict[str, list[str]] = {}
    for locale, name in english:
        by_locale.setdefault(locale, []).append(name)
    chosen = []
    while len(chosen) < 12 and any(by_locale.values()):
        for names in by_locale.values():
            if names and len(chosen) < 12:
                chosen.append(names.pop(0))
    out = []
    for n, voice in enumerate(chosen):
        follow = FOLLOW_ONS[n % len(FOLLOW_ONS):] + FOLLOW_ONS[: n % len(FOLLOW_ONS)]
        out += [(voice, f"Lamp, {f}", 7, "bare") for f in follow[:5]]
        out += [(voice, f"Hey Lamp, {f}", 7, "hey") for f in follow[5:8]]
        out += [(voice, rng.choice(NEGATIVES["mid"]), 5, "mid"), (voice, rng.choice(NEGATIVES["near"]), 5, "near"),
                (voice, rng.choice(NEGATIVES["near"]), 5, "near")]
    for voice in vietnamese[:1]:
        out += [(voice, line, 7, "oi") for line in VIETNAMESE]
    rng.shuffle(out)
    total = sum(seconds for _, _, seconds, _ in out)
    print(f"# {len(chosen)} English voices, {len(vietnamese[:1])} Vietnamese; {len(out)} lines, {total / 60:.1f} min")
    print("# Voice|text|seconds; the kind of each line is in the comment after it, for PLAYED.tsv")
    for voice, text, seconds, kind in out:
        print(f"{voice}|{text}|{seconds}  # {kind}")


def recording(path: str) -> tuple[np.ndarray, float]:
    """A `lamp-bus record` of mic2/audio: its samples (a lost block as silence) and the unix time of
    the first sample."""
    blocks, first_ms, last_seq = [], None, None
    for row in open(path, encoding="utf-8"):
        row = json.loads(row)
        if "payload_b64" not in row:
            continue
        payload = base64.b64decode(row["payload_b64"])
        head, _, raw = payload.partition(b"\n")
        header = json.loads(head)
        block = np.frombuffer(raw, "<i2")
        if first_ms is None:
            first_ms = float(row["header"].get("at_unix_ms", 0))
            first_ms -= 1000.0 * len(block) / RATE
        if last_seq is not None and header["sequence"] > last_seq + 1:
            blocks.append(np.zeros((header["sequence"] - last_seq - 1) * len(block), np.int16))
        last_seq = header["sequence"]
        blocks.append(block)
    return (np.concatenate(blocks) if blocks else np.zeros(0, np.int16)), (first_ms or 0.0) / 1000.0


def played(path: str) -> list[tuple[float, str, str]]:
    """(unix seconds, voice, kind) of each played line."""
    out = []
    for row in open(path, encoding="utf-8"):
        if not row.strip() or row.startswith("#"):
            continue
        at, voice, kind = row.rstrip("\n").split("\t")[:3]
        if kind not in KINDS:
            raise SystemExit(f"{path}: kind {kind!r} is none of {sorted(KINDS)}")
        out.append((float(at) / 1000.0, voice, kind))
    return out


def label(times: np.ndarray, plays: list[tuple[float, str, str]]):
    """For each step (its score's unix time): 1 a call's own step, 0 a negative, -1 neither; and the
    index of the call or line it belongs to (-1 none)."""
    y = np.zeros(len(times), np.int8)
    which = np.full(len(times), -1)
    for i, (at, _, kind) in enumerate(plays):
        after = times - at
        inside = (after >= -0.3) & (after < CALL_AFTER)
        which[inside] = i
        if kind in CALLS:
            y[inside] = -1
            y[(after >= CALL_FROM) & (after <= CALL_TO)] = 1
    return y, which


def steps_of(front: FrontEnd, samples: np.ndarray, start: float) -> tuple[np.ndarray, np.ndarray]:
    """Every model input of a recording and its score's unix time."""
    x = stacks(front.of(samples.astype(np.float32)))
    return x, start + np.array([score_time(j) for j in range(len(x))])


def wav(path: Path) -> np.ndarray:
    """A 16 kHz mono 16-bit WAV's samples, as wake_windows.py writes them."""
    import wave

    with wave.open(str(path), "rb") as source:
        if (source.getframerate(), source.getnchannels(), source.getsampwidth()) != (RATE, 1, 2):
            raise SystemExit(f"{path}: not 16 kHz mono 16-bit")
        return np.frombuffer(source.readframes(source.getnframes()), "<i2")


def rows(path: Path) -> list[dict[str, str]]:
    """A TSV with a head row, as dicts; none when it isn't there."""
    if not path.exists():
        return []
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not lines:
        return []
    head = lines[0].split("\t")
    return [dict(zip(head, line.split("\t"))) for line in lines[1:] if len(line.split("\t")) == len(head)]


def windows(folders: list[str], sources: set[str] | None = None) -> tuple[list[tuple[Path, bool, float]], list[float]]:
    """--windows: each listed window's WAV, whether it is a call (positives.tsv) or not
    (negatives.tsv), and its first hearing (the lamp's clock, seconds), of the `sources` given
    (wake_inputs.py's `person` and `bench`; all when none); and the hearing times of every positive
    and unsure one, whatever its source, which --office cuts out."""
    out, near = [], []
    for folder in map(Path, folders):
        for name, positive in (("positives", True), ("negatives", False), ("unsure", None)):
            for row in rows(folder / f"{name}.tsv"):
                began = int(row["began_ms"]) / 1000.0 if row.get("began_ms", "").isdigit() else None
                if positive is not False and began is not None:
                    near.append(began)
                if positive is not None and (sources is None or row.get("source") in sources):
                    out.append((folder / row["file"], positive, began))
    return out, near


def parts(starts: list[str]) -> list[tuple[Path, float, float]]:
    """The room's parts kept whole that `starts` (starts.tsv) list: each WAV, its first and last
    sample's time (the lamp's clock, seconds; the WAV's length where the last is left out)."""
    out = []
    for path in map(Path, starts):
        for row in [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines()
                    if line.strip() and not line.startswith("#")]:
            first = float(row[1]) / 1000.0
            last = float(row[2]) / 1000.0 if len(row) > 2 and row[2] else None
            if last is None:
                import wave

                with wave.open(str(path.parent / row[0]), "rb") as source:
                    last = first + source.getnframes() / RATE
            out.append((path.parent / row[0], first, last))
    return out


def window_sound(path: Path, began: float | None, kept: list[tuple[Path, float, float]], pre: float,
                 loaded: dict) -> tuple[np.ndarray, float]:
    """A window's sound and how long before its hearing it begins: from a part kept whole, `pre`
    before the hearing to as long after it as the window's own WAV runs, when one part holds all of
    that; else the WAV itself (WINDOW_PRE_S before)."""
    own = wav(path)
    after = len(own) / RATE - WINDOW_PRE_S
    if began is not None:
        for part, first, last in kept:
            if first <= began - pre and began + after <= last:
                if part not in loaded:
                    loaded.clear()
                    loaded[part] = wav(part)
                a = int(round((began - pre - first) * RATE))
                return loaded[part][a : a + int(round((pre + after) * RATE))], pre
    return own, WINDOW_PRE_S


def padded(sound: np.ndarray, pre: float, to: float, room: float) -> tuple[np.ndarray, float]:
    """--window-pad: a window's sound with the room before its call (its first `room` seconds, the
    call taken to begin there) mirrored back and forth in front of it, so its hearing is `to` seconds
    in: the room, then the call, as a window cut from a part has it, and never any of the call
    itself (Reviewer 1's P3 on #12309); as it is when `pre` already is. With no room before the
    call, silence."""
    more = int(round((to - pre) * RATE))
    if more <= 0:
        return sound, pre
    head = sound[: max(0, int(room * RATE))]
    if len(head) < 2:
        return np.concatenate([np.zeros(more, sound.dtype), sound]), to
    # Sample -k is sample k of the room, reflected again off its far end for a lead longer than it.
    period = 2 * (len(head) - 1)
    back = np.arange(more, 0, -1) % period
    return np.concatenate([head[np.where(back < len(head), back, period - back)], sound]), to


def window_labels(times: np.ndarray, lag: float, pre: float = WINDOW_PRE_S) -> tuple[np.ndarray, np.ndarray]:
    """A positive window's steps (`times`, seconds into the window) labelled as a played call's,
    the call taken to begin `lag` before its first hearing, `pre` into the window."""
    return label(times, [(pre - lag, "", "hey")])


def left_out(paths: list[str]) -> list[tuple[float, float]]:
    """--office-exclusions: `wake_exclude.py --json`'s `left_out` stretches (the lamp's clock, ms),
    in seconds: every hearing at 0.5 or over and every line the voice knew as a call, which a call
    under 0.5 leaves with no window (hear-m2's P1 on #12309). The wake gate scores against the same."""
    out = []
    for path in paths:
        for a, b, *_ in json.loads(Path(path).read_text(encoding="utf-8"))["left_out"]:
            out.append((float(a) / 1000.0, float(b) / 1000.0))
    return out


def office(starts: list[str], near: list[float], most_min: float | None,
           stretches: list[tuple[float, float]] = ()) -> list[np.ndarray]:
    """--office: the room's sound kept whole (starts.tsv: FILE, first_ms, last_ms, lost_ms), as
    pieces of at least OFFICE_PIECE_S, with OFFICE_EXCLUDE_S around each of `near` and every one of
    `stretches` (--office-exclusions) cut out, in the parts' order, up to `most_min` minutes."""
    pieces, left = [], (most_min * 60.0 if most_min is not None else float("inf"))
    spans = [(at - OFFICE_EXCLUDE_S, at + OFFICE_EXCLUDE_S) for at in near] + list(stretches)
    for path in map(Path, starts):
        # wake_windows.py writes a `#` head, then FILE, first_ms, last_ms, lost_ms by position.
        listed = [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines()
                  if line.strip() and not line.startswith("#")]
        for row in listed:
            if left <= 0:
                return pieces
            samples = wav(path.parent / row[0])
            first = float(row[1]) / 1000.0
            cut = np.zeros(len(samples), bool)
            for start, end in spans:
                a = max(0, int((start - first) * RATE))
                b = min(len(samples), int((end - first) * RATE))
                if a < b:
                    cut[a:b] = True
            edges = np.flatnonzero(np.diff(np.concatenate([[True], cut, [True]]).astype(np.int8)))
            for a, b in zip(edges[::2], edges[1::2]):
                if b - a >= OFFICE_PIECE_S * RATE and left > 0:
                    b = min(b, a + int(min(left, (b - a) / RATE) * RATE))
                    pieces.append(samples[a:b])
                    left -= (b - a) / RATE
    return pieces


class Flat:
    """train.py's "flat" listener, fitted with scikit-learn's MLP."""

    def __init__(self, seed: int = 0, hidden: tuple[int, ...] = (64, 64)):
        from sklearn.neural_network import MLPClassifier

        self.mlp = MLPClassifier(hidden_layer_sizes=tuple(hidden), alpha=1e-3, max_iter=60,
                                 early_stopping=False, random_state=seed)

    def fit(self, x: np.ndarray, y: np.ndarray, against: float = 3.0) -> "Flat":
        flat = x.reshape(len(x), -1)
        self.mean = flat.mean(axis=0)
        self.scale = flat.std(axis=0) + 1e-3
        pos, neg = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
        # Balance: each call's steps as often as the negatives, weighed `against` to 1.
        rng = np.random.default_rng(0)
        reps = max(1, int(len(neg) / max(1, len(pos)) / against))
        idx = np.concatenate([np.repeat(pos, reps), neg])
        rng.shuffle(idx)
        self.mlp.fit((flat[idx] - self.mean) / self.scale, y[idx])
        return self

    def scores(self, x: np.ndarray) -> np.ndarray:
        return self.mlp.predict_proba((x.reshape(len(x), -1) - self.mean) / self.scale)[:, 1]

    def export(self, path: Path) -> None:
        import onnx
        from onnx import TensorProto, helper, numpy_helper

        coefs, intercepts = list(self.mlp.coefs_), list(self.mlp.intercepts_)
        coefs[0] = coefs[0] / self.scale[:, None]
        intercepts[0] = intercepts[0] - self.mean @ coefs[0]
        weights = {}
        nodes = [helper.make_node("Flatten", ["input"], ["flat"], axis=1)]
        last = "flat"
        for n, (w, b) in enumerate(zip(coefs, intercepts), start=1):
            weights[f"w{n}"], weights[f"b{n}"] = w.T, b
            nodes.append(helper.make_node("Gemm", [last, f"w{n}", f"b{n}"], [f"h{n}"], transB=1))
            if n < len(coefs):
                nodes.append(helper.make_node("Relu", [f"h{n}"], [f"r{n}"]))
                last = f"r{n}"
        nodes.append(helper.make_node("Sigmoid", [f"h{len(coefs)}"], ["output"]))
        inits = [numpy_helper.from_array(np.asarray(v, np.float32), k) for k, v in weights.items()]
        graph = helper.make_graph(
            nodes, "name",
            [helper.make_tensor_value_info("input", TensorProto.FLOAT, [1, 16, 96])],
            [helper.make_tensor_value_info("output", TensorProto.FLOAT, [1, 1])],
            inits,
        )
        model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 13)], producer_name="lampOS training/name lamp.py")
        model.ir_version = 8
        onnx.checker.check_model(model)
        path.parent.mkdir(parents=True, exist_ok=True)
        onnx.save(model, str(path))


def onnx_scores(path: str, x: np.ndarray) -> np.ndarray:
    import onnxruntime as ort

    session = ort.InferenceSession(path, providers=["CPUExecutionProvider"])
    name = session.get_inputs()[0].name
    return np.array([session.run(None, {name: x[i : i + 1].astype(np.float32)})[0].item() for i in range(len(x))])


def rescued(gate: np.ndarray, trained: np.ndarray, segment: np.ndarray, least: float) -> np.ndarray:
    """`gate`'s score, or where `gate` reached `least` at this step or in the RESCUE_STEPS - 1
    before it within the same segment (one recording), the higher of it and `trained`'s."""
    reached = gate.copy()
    for k in range(1, RESCUE_STEPS):
        same = segment[k:] == segment[:-k]
        reached[k:] = np.where(same, np.maximum(reached[k:], gate[:-k]), reached[k:])
    return np.where(reached >= least, np.maximum(gate, trained), gate)


def report(title: str, scores: np.ndarray, y: np.ndarray, which: np.ndarray, plays, negative_hours: float, neg_scores,
           neg_sources: np.ndarray) -> None:
    """Per voice: the share of calls whose highest own-step score reaches each bar; then hearings an
    hour on the negatives (the played negatives and --negatives), by `said.rs`'s rule, in all and by
    where the negative came from: a "near" line (lamb, lab, camp), a "mid" line (the word in a
    sentence), an "other" line (any other played line that is not a call), the gaps between lines
    (the lamp's own answers, the room) and the quiet recording."""
    print(f"\n{title}")
    voices = sorted({voice for _, voice, kind in plays if kind in CALLS})
    print(f"  {'voice':18} {'calls':>5}  " + "  ".join(f"heard@{least}" for least in LEASTS) + "   best scores")
    total = {least: [0, 0] for least in LEASTS}
    for voice in voices:
        best = []
        for i, (_, v, kind) in enumerate(plays):
            if v == voice and kind in CALLS:
                own = (which == i) & (y == 1)
                best.append(float(scores[own].max()) if own.any() else float("nan"))
        best = np.array(best)
        shares = []
        for least in LEASTS:
            heard = int(np.nansum(best >= least))
            total[least][0] += heard
            total[least][1] += len(best)
            shares.append(f"{heard:>2}/{len(best):<5}")
        print(f"  {voice[:18]:18} {len(best):>5}  " + "  ".join(f"{s:>9}" for s in shares) + "   " + " ".join(f"{b:.2f}" for b in best))
    print("  all" + " " * 21 + "  ".join(f"{t[0]:>2}/{t[1]:<5}" for t in total.values()))
    for least in LEASTS:
        print(f"  false hearings at {least}: {len(hearings(neg_scores, least)) / max(negative_hours, 1e-9):.1f} an hour of negatives ({negative_hours * 60:.1f} min)")
    for source in sorted(set(neg_sources)):
        own = neg_scores[neg_sources == source]
        hours = len(own) * 0.08 / 3600
        counts = "  ".join(f"at {least}: {len(hearings(own, least)):>3}" for least in LEASTS)
        print(f"    from {source:28} ({hours * 60:5.1f} min): {counts}")


def train(args) -> None:
    front = FrontEnd(Path(args.front))
    plays = played(args.plays)
    xs, ys, whichs, segments, sources = [], [], [], [], []
    for n, path in enumerate(args.records):
        samples, start = recording(path)
        x, times = steps_of(front, samples, start)
        y, which = label(times, plays)
        xs.append(x), ys.append(y), whichs.append(np.where(which >= 0, which, -1))
        segments.append(np.full(len(x), n))
        sources.append(np.array([plays[i][2] + " lines" if i >= 0 else "gaps (the lamp, the room)" for i in which], object))
    # --windows: each a recording of its own, a call's anchored at its first hearing; people's calls
    # held out in --folds groups, as voices are.
    listed, near = windows(args.windows, set(args.window_sources.split(",")) if args.window_sources else None)
    kept, loaded, from_parts, pads = parts(args.window_parts), {}, 0, 0
    # Sorted by hearing, so each part is read once.
    order = sorted(range(len(listed)), key=lambda n: listed[n][2] or 0.0)
    for n in order:
        path, positive, began = listed[n]
        sound, pre = window_sound(path, began, kept, args.window_pre, loaded)
        from_parts += pre != WINDOW_PRE_S
        if args.window_pad and pre < args.window_pre:
            sound, pre = padded(sound, pre, args.window_pre, pre - args.window_lag)
            pads += 1
        x, times = steps_of(front, sound, 0.0)
        if positive:
            block = int(began // FOLD_BLOCK_S) if began is not None else n
            plays.append((pre - args.window_lag, f"people {block % args.folds}", "hey"))
            y, which = window_labels(times, args.window_lag, pre)
            which = np.where(which >= 0, len(plays) - 1, -1)
            source = "people's calls, before the call"
        else:
            y, which = np.zeros(len(x), np.int8), np.full(len(x), -1)
            source = "people's other windows (held, near, no words)"
        xs.append(x), ys.append(y), whichs.append(which)
        segments.append(np.full(len(x), len(args.records) + n))
        sources.append(np.full(len(x), source, object))
    loaded.clear()
    if listed:
        print(f"--windows: {sum(p for _, p, _ in listed)} calls and {sum(not p for _, p, _ in listed)} other windows, "
              f"{from_parts} from the parts kept whole ({args.window_pre:.1f} s before the hearing), "
              f"{len(listed) - from_parts} from their own WAV, {pads} of them padded to {args.window_pre:.1f} s by "
              f"the room before their call, mirrored (unpadded, 1.5 s: a call there has no step to learn); "
              f"a call taken to begin {args.window_lag:.2f} s before its hearing. The `people` groups are by "
              "the hour of the hearing, not by person: a person's calls in another hour may be in a group's training.")
    x, y, which, segment = np.concatenate(xs), np.concatenate(ys), np.concatenate(whichs), np.concatenate(segments)
    source = np.concatenate(sources)
    neg_x, neg_segments, neg_from = [x[(y == 0)]], [], []
    for n, path in enumerate(args.negatives):
        samples, start = recording(path)
        neg_x.append(steps_of(front, samples, start)[0])
        neg_segments.append(np.full(len(neg_x[-1]), n))
        neg_from.append(np.full(len(neg_x[-1]), "the quiet recording", object))
    pieces = office(args.office, near, args.office_most_min, left_out(args.office_exclusions))
    for n, piece in enumerate(pieces):
        neg_x.append(steps_of(front, piece, 0.0)[0])
        neg_segments.append(np.full(len(neg_x[-1]), len(args.negatives) + n))
        neg_from.append(np.full(len(neg_x[-1]), "office hours", object))
    if args.office:
        print(f"--office: {len(pieces)} pieces, {sum(len(p) for p in pieces) / RATE / 60:.1f} min, "
              f"{OFFICE_EXCLUDE_S:.0f} s cut around each of {len(near)} positive or unsure windows' hearings, "
              f"and {len(left_out(args.office_exclusions))} stretches of --office-exclusions")
    extra = np.concatenate(neg_x[1:]) if len(neg_x) > 1 else np.zeros((0, 16, 96), np.float32)
    extra_segment = np.concatenate(neg_segments) if neg_segments else np.zeros(0, int)
    extra_from = np.concatenate(neg_from) if neg_from else np.zeros(0, object)
    voice_of = np.array([plays[i][1] if i >= 0 else "" for i in which])
    voices = sorted({voice for _, voice, kind in plays if kind in CALLS})
    folds = [voices[k :: args.folds] for k in range(args.folds)]
    print(f"{len(x)} steps from {len(args.records)} recording(s): {int((y == 1).sum())} call steps of "
          f"{sum(kind in CALLS for _, _, kind in plays)} calls, {int((y == 0).sum())} negative; "
          f"{len(extra)} more negative steps; {len(voices)} voices in {args.folds} folds: {folds}")
    held = np.zeros(len(x))
    held_extra = np.zeros(len(extra))
    # Steps of no voice (the gaps between lines, and --negatives) are held out too: cut in time into
    # one stretch a fold, each scored only by the model that did not train on it.
    free = voice_of == ""
    stretch = np.full(len(x), -1)
    stretch[free] = np.arange(free.sum()) * args.folds // max(1, free.sum())
    extra_stretch = np.arange(len(extra)) * args.folds // max(1, len(extra))
    for k, fold in enumerate(folds):
        out = np.isin(voice_of, fold)
        kept = ~out & (y >= 0) & (stretch != k)
        model = Flat(args.seed, args.hidden).fit(np.concatenate([x[kept], extra[extra_stretch != k]]),
                                    np.concatenate([y[kept], np.zeros(int((extra_stretch != k).sum()), np.int8)]))
        held[out] = model.scores(x[out])
        if (stretch == k).any():
            held[stretch == k] = model.scores(x[stretch == k])
        if (extra_stretch == k).any():
            held_extra[extra_stretch == k] = model.scores(extra[extra_stretch == k])
    neg_sources = np.concatenate([source[y == 0], extra_from])
    neg_scores = np.concatenate([held[y == 0], held_extra])
    hours = len(neg_scores) * 0.08 / 3600
    report("Trained on the lamp's recordings, each voice and each stretch of negatives scored by a model that never heard it:",
           held, y, which, plays, hours, neg_scores, neg_sources)
    for path in args.compare:
        s = onnx_scores(path, x)
        se = onnx_scores(path, extra) if len(extra) else np.zeros(0)
        report(f"{path}, on the same steps:", s, y, which, plays, hours, np.concatenate([s[y == 0], se]), neg_sources)
    if args.rescue:
        gate = onnx_scores(args.rescue, x)
        gate_extra = onnx_scores(args.rescue, extra) if len(extra) else np.zeros(0)
        for least in args.gates:
            both = rescued(gate, held, segment, least)
            both_extra = rescued(gate_extra, held_extra, extra_segment, least)
            report(f"Rescue at G={least}: {args.rescue}, or where it reached {least} within the 1 s before, "
                   "the higher of it and the trained folds' held-out score:",
                   both, y, which, plays, hours, np.concatenate([both[y == 0], both_extra]), neg_sources)
    final = Flat(args.seed, args.hidden).fit(np.concatenate([x[y >= 0], extra]), np.concatenate([y[y >= 0], np.zeros(len(extra), np.int8)]))
    final.export(Path(args.out))
    check = onnx_scores(args.out, x[:200])
    print(f"\nwrote {args.out}: one model on every voice; ONNX against the fit, largest difference "
          f"{np.abs(check - final.scores(x[:200])).max():.2e}")


def dry_run(args) -> None:
    """Speech files stand in for a recording, and made-up plays for its calls: the pipeline end to
    end, numbers meaningless."""
    import tempfile
    import wave

    folder = Path(tempfile.mkdtemp(prefix="lamp-name-dry-"))
    rng = np.random.default_rng(0)
    record, played_tsv = folder / "mic2_audio.jsonl", folder / "played.tsv"
    at_ms, sequence = 1_700_000_000_000.0, 0
    with open(record, "w", encoding="utf-8") as out, open(played_tsv, "w", encoding="utf-8") as plays:
        for n, path in enumerate(args.wavs * 4):
            with wave.open(path, "rb") as source:
                speech = np.frombuffer(source.readframes(source.getnframes()), "<i2")
            quiet = rng.normal(0, 20, RATE * 2).astype(np.int16)
            kind = ["bare", "hey", "near", "bare", "mid", "hey"][n % 6]
            plays.write(f"{at_ms + 2000:.0f}\tvoice{n % 6}\t{kind}\tdry run\n")
            samples = np.concatenate([quiet, speech])
            for i in range(0, len(samples) - 319, 320):
                head = json.dumps({"sample_rate": RATE, "channels": 1, "sample_format": "S16LE", "sequence": sequence}).encode()
                at_ms += 20.0
                block = base64.b64encode(head + b"\n" + samples[i : i + 320].astype("<i2").tobytes()).decode()
                out.write(json.dumps({"header": {"at_unix_ms": at_ms}, "payload_b64": block}) + "\n")
                sequence += 1
    train(argparse.Namespace(front=args.front, plays=str(played_tsv), records=[str(record)], negatives=[],
                             windows=args.windows, window_lag=WINDOW_LAG_S, window_parts=args.office,
                             window_pre=WINDOW_PART_PRE_S, window_pad=True, window_sources="",
                             office=args.office, office_exclusions=[], office_most_min=None,
                             hidden=args.hidden,
                             compare=args.compare, rescue=args.rescue, gates=args.gates, folds=3, out=str(folder / "name.onnx"),
                             seed=0))
    print(f"(dry run in {folder})")


def hidden_sizes(text: str) -> tuple[int, ...]:
    """--hidden: the hidden layers' sizes, `64,64`; at least one, each 1 to 1024."""
    sizes = tuple(int(n) for n in text.split(","))
    if not sizes or not all(1 <= n <= 1024 for n in sizes):
        raise argparse.ArgumentTypeError(f"{text!r}: sizes from 1 to 1024, comma-separated")
    return sizes


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("lines")
    s.add_argument("voices")
    s = sub.add_parser("train")
    s.add_argument("--front", required=True)
    s.add_argument("--plays", required=True)
    s.add_argument("records", nargs="+")
    s.add_argument("--negatives", nargs="*", default=[])
    s.add_argument("--windows", nargs="*", default=[])
    s.add_argument("--window-lag", type=float, default=WINDOW_LAG_S)
    s.add_argument("--window-parts", nargs="*", default=[])
    s.add_argument("--window-pre", type=float, default=WINDOW_PART_PRE_S)
    s.add_argument("--window-pad", action="store_true")
    s.add_argument("--window-sources", default="")
    s.add_argument("--office-exclusions", nargs="*", default=[])
    s.add_argument("--office", nargs="*", default=[])
    s.add_argument("--office-most-min", type=float, default=None)
    s.add_argument("--hidden", type=hidden_sizes, default=(64, 64))
    s.add_argument("--compare", nargs="*", default=[])
    s.add_argument("--rescue", default=None)
    s.add_argument("--gates", type=lambda text: [float(g) for g in text.split(",")], default=[0.1, 0.3, 0.5])
    s.add_argument("--folds", type=int, default=3)
    s.add_argument("--out", default="name-lamp.onnx")
    s.add_argument("--seed", type=int, default=0)
    s = sub.add_parser("dry-run")
    s.add_argument("--front", required=True)
    s.add_argument("--windows", nargs="*", default=[])
    s.add_argument("--office", nargs="*", default=[])
    s.add_argument("--hidden", type=hidden_sizes, default=(64, 64))
    s.add_argument("--compare", nargs="*", default=[])
    s.add_argument("--rescue", default=None)
    s.add_argument("--gates", type=lambda text: [float(g) for g in text.split(",")], default=[0.1, 0.3, 0.5])
    s.add_argument("wavs", nargs="+")
    args = p.parse_args()
    {"lines": lambda: lines(args.voices), "train": lambda: train(args), "dry-run": lambda: dry_run(args)}[args.command]()


if __name__ == "__main__":
    sys.exit(main())
