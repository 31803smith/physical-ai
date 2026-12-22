"""lamp.py's candidate 3 inputs (--windows, --office) and its model of any depth (--hidden), on made-up
sound: no recording, no person, no download. Skipped where lamp.py's own imports are missing."""

import argparse
import importlib.util
import json
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

HAVE = all(importlib.util.find_spec(m) for m in ("onnxruntime", "onnx", "sklearn"))
if HAVE:
    import lamp


def write_wav(path: Path, samples: np.ndarray) -> None:
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(16_000)
        out.writeframes(samples.astype("<i2").tobytes())


HEAD = "file\tbegan_ms\tkind\tscore\tlabel\tsource\twhy\n"


@unittest.skipUnless(HAVE, "lamp.py needs onnxruntime, onnx and scikit-learn")
class LampTests(unittest.TestCase):
    def test_windows_are_listed_by_their_list_and_unsure_ones_only_cut(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "positives.tsv").write_text(HEAD + "w-1000.wav\t1000\theard\t0.95\tcalled\tperson\t\n")
            (folder / "negatives.tsv").write_text(HEAD + "w-2000.wav\t2000\tnear\t0.6\tnot_called\tperson\t\n")
            (folder / "unsure.tsv").write_text(HEAD + "w-3000.wav\t3000\tnear\t0.7\tnot_called\tperson\tretry\n")
            listed, near = lamp.windows([str(folder)])
            self.assertEqual(listed, [(folder / "w-1000.wav", True, 1.0), (folder / "w-2000.wav", False, 2.0)])
            # A positive's and an unsure window's hearing are cut from the office hours; a negative's isn't.
            self.assertEqual(near, [1.0, 3.0])
            self.assertEqual(lamp.windows([str(folder / "none")]), ([], []))

    def test_a_windows_call_is_labelled_from_its_start_not_its_hearing(self):
        # Steps every 80 ms through a 4.5 s window; the hearing 1.5 s in, the call 0.5 s before it.
        times = np.arange(0, 4.5, 0.08)
        y, which = lamp.window_labels(times, 0.5)
        start = lamp.WINDOW_PRE_S - 0.5
        own = times[y == 1]
        self.assertAlmostEqual(float(own.min()), start + lamp.CALL_FROM, delta=0.08)
        self.assertAlmostEqual(float(own.max()), start + lamp.CALL_TO, delta=0.08)
        # Nothing from 0.3 s before the call to its end is a negative; before it, every step is.
        self.assertTrue((y[(times >= start - 0.3) & (times < start + lamp.CALL_AFTER)] != 0).all())
        self.assertTrue((y[times < start - 0.3] == 0).all())
        self.assertTrue(((which >= 0) == (y != 0)).all())

    def test_a_window_held_whole_in_a_part_is_cut_from_it_with_the_longer_lead(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            rate, first_ms = 16_000, 1_700_000_000_000
            # 100 s of room numbered by its tenth of a second; a window's own WAV, 4.5 s, all -1.
            write_wav(folder / "part-a.wav", np.repeat(np.arange(1000, dtype=np.int16), rate // 10))
            (folder / "starts.tsv").write_text(f"# file\tfirst_ms\tlast_ms\tlost_ms\npart-a.wav\t{first_ms}\t\t0\n")
            write_wav(folder / "w.wav", np.full(int(4.5 * rate), -1, np.int16))
            kept = lamp.parts([str(folder / "starts.tsv")])
            self.assertEqual(kept, [(folder / "part-a.wav", first_ms / 1000, first_ms / 1000 + 100.0)])
            loaded = {}
            # Heard 50 s in: 3 s before it to 3 s after (the WAV's 4.5 s less its 1.5 s lead).
            sound, pre = lamp.window_sound(folder / "w.wav", first_ms / 1000 + 50, kept, 3.0, loaded)
            self.assertEqual(pre, 3.0)
            self.assertEqual(len(sound), 6 * rate)
            self.assertEqual((int(sound[0]), int(sound[-1])), (470, 529))
            # Heard 1 s in, or with no part: the WAV as it is, 1.5 s before its hearing.
            for began, parts in ((first_ms / 1000 + 1, kept), (first_ms / 1000 + 50, [])):
                sound, pre = lamp.window_sound(folder / "w.wav", began, parts, 3.0, loaded)
                self.assertEqual((pre, len(sound), int(sound[0])), (lamp.WINDOW_PRE_S, int(4.5 * rate), -1))

    def test_from_a_wav_alone_a_call_has_no_step_of_its_own_and_from_a_part_it_does(self):
        times = 2.03 + 0.08 * np.arange(40)
        self.assertFalse((lamp.window_labels(times[times < 4.5], lamp.WINDOW_LAG_S)[0] == 1).any())
        self.assertGreater(int((lamp.window_labels(times[times < 6.0], lamp.WINDOW_LAG_S, 3.0)[0] == 1).sum()), 10)

    def test_office_hours_cut_10_s_around_each_hearing_and_drop_short_pieces(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            rate, first_ms = 16_000, 1_700_000_000_000
            # 200 s of sound, numbered by the second it is in.
            samples = np.repeat(np.arange(200, dtype=np.int16), rate)
            write_wav(folder / "part-a.wav", samples)
            (folder / "starts.tsv").write_text(f"# file\tfirst_ms\tlast_ms\tlost_ms\npart-a.wav\t{first_ms}\t{first_ms + 200_000}\t0\n")
            # Hearings at 50 s and 75 s (cut 40 to 85 s), 190 s (cut 180 to 200 s: 85 to 180 is kept), and
            # one long before the part, which cuts nothing.
            near = [first_ms / 1000 + at for at in (50.0, 75.0, 190.0, -500.0)]
            pieces = lamp.office([str(folder / "starts.tsv")], near, None)
            spans = [(int(p[0]), int(p[-1]) + 1) for p in pieces]
            self.assertEqual(spans, [(0, 40), (85, 180)])
            # At most a minute: the first piece whole, then 20 s of the next.
            capped = lamp.office([str(folder / "starts.tsv")], near, 1.0)
            self.assertEqual([len(p) / rate for p in capped], [40.0, 20.0])
            # A piece left under 30 s is dropped: hearings at 25 s and 55 s leave 0-15 s and 65-200 s.
            pieces = lamp.office([str(folder / "starts.tsv")], [first_ms / 1000 + 25, first_ms / 1000 + 55], None)
            self.assertEqual([(int(p[0]), int(p[-1]) + 1) for p in pieces], [(65, 200)])

    def test_a_call_with_no_window_is_cut_from_the_office_by_the_exclusions(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            rate, first_ms = 16_000, 1_700_000_000_000
            write_wav(folder / "part-a.wav", np.repeat(np.arange(200, dtype=np.int16), rate))
            (folder / "starts.tsv").write_text(f"# file\tfirst_ms\tlast_ms\tlost_ms\npart-a.wav\t{first_ms}\t\t0\n")
            # A line the voice called at 100 s scored under 0.5, so no window: only wake_exclude.py's
            # stretch (60 to 110 s) knows it.
            (folder / "ex.json").write_text(json.dumps({"left_out": [[first_ms + 60_000, first_ms + 110_000, {"called": 1}]]}))
            stretches = lamp.left_out([str(folder / "ex.json")])
            self.assertEqual(stretches, [(first_ms / 1000 + 60, first_ms / 1000 + 110)])
            pieces = lamp.office([str(folder / "starts.tsv")], [], None, stretches)
            self.assertEqual([(int(p[0]), int(p[-1]) + 1) for p in pieces], [(0, 60), (110, 200)])
            # Without it, the called line's sound would be trained as not the name.
            self.assertEqual(len(lamp.office([str(folder / "starts.tsv")], [], None)), 1)

    def test_people_are_held_out_by_the_hour_and_sources_can_be_chosen(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            rows = "".join(f"w-{b}.wav\t{b}\theard\t0.95\tcalled\t{src}\t\n"
                           for b, src in ((3_600_000, "person"), (3_620_000, "bench"), (7_300_000, "person")))
            (folder / "positives.tsv").write_text(HEAD + rows)
            listed, near = lamp.windows([str(folder)], {"person"})
            self.assertEqual([b for _, _, b in listed], [3600.0, 7300.0])
            self.assertEqual(len(near), 3, "a bench window's hearing is still cut from the office")
            # Within an hour, one fold: the call and its second try 20 s later never on both sides.
            self.assertEqual([int(b // lamp.FOLD_BLOCK_S) % 3 for b in (3600.0, 3620.0, 7300.0)], [1, 1, 2])

    def test_a_short_window_is_padded_with_the_room_before_its_call_never_the_call(self):
        sound = np.arange(1, 9, dtype=np.int16)
        # The room is the first 4 samples (1 to 4); the call begins at the 5th.
        room = 4 / 16_000
        out, pre = lamp.padded(sound, 1.5, 1.5 + 3 / 16_000, room)
        self.assertEqual(out.tolist(), [4, 3, 2] + sound.tolist())
        self.assertAlmostEqual(pre, 1.5 + 3 / 16_000)
        # Longer than the room: reflected again off its far end, still only the room's samples.
        out, _ = lamp.padded(sound, 1.5, 1.5 + 9 / 16_000, room)
        self.assertEqual(out[:9].tolist(), [4, 3, 2, 1, 2, 3, 4, 3, 2])
        self.assertTrue(set(out[:9].tolist()) <= {1, 2, 3, 4})
        # No room before the call: silence; already long enough: as it is.
        self.assertEqual(lamp.padded(sound, 1.5, 1.5 + 2 / 16_000, 0.0)[0].tolist(), [0, 0] + sound.tolist())
        self.assertEqual(lamp.padded(sound, 3.0, 3.0, room)[0].tolist(), sound.tolist())

    def test_a_day_1_window_padded_holds_no_sample_from_its_call_in_front(self):
        rate = 16_000
        # A WAV: 0.3 s of room (value 1), then the call and after (value 2), heard 1.5 s in.
        sound = np.concatenate([np.full(int(0.3 * rate), 1), np.full(int(4.2 * rate), 2)]).astype(np.int16)
        out, pre = lamp.padded(sound, lamp.WINDOW_PRE_S, lamp.WINDOW_PART_PRE_S, lamp.WINDOW_PRE_S - lamp.WINDOW_LAG_S)
        call_at = int(round((pre - lamp.WINDOW_LAG_S) * rate))
        self.assertTrue((out[:call_at] == 1).all())
        self.assertTrue((out[call_at:] == 2).all())

    def test_hidden_sizes_are_read_and_bounded(self):
        self.assertEqual(lamp.hidden_sizes("64,64"), (64, 64))
        self.assertEqual(lamp.hidden_sizes("256,128,64"), (256, 128, 64))
        for bad in ("0,64", "2000", "", "a,b"):
            with self.assertRaises((argparse.ArgumentTypeError, ValueError)):
                lamp.hidden_sizes(bad)

    def test_a_model_of_any_depth_exports_as_it_scores(self):
        rng = np.random.default_rng(3)
        x = rng.normal(size=(300, 16, 96)).astype(np.float32)
        y = (x[:, 0, 0] > 0).astype(np.int8)
        for hidden in ((8,), (16, 8), (16, 8, 4)):
            with tempfile.TemporaryDirectory() as folder:
                model = lamp.Flat(0, hidden).fit(x, y)
                path = Path(folder) / "name.onnx"
                model.export(path)
                got = lamp.onnx_scores(str(path), x[:20])
                self.assertLess(float(np.abs(got - model.scores(x[:20])).max()), 1e-4, hidden)


if __name__ == "__main__":
    unittest.main()
