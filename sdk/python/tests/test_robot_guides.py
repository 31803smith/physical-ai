"""Robot switching refreshes generated guidance and keeps local edits."""
import json
from pathlib import Path
import tempfile
import unittest

from pai import env_agent, env_author_guide, env_output, env_robot_guide


class RobotGuides(unittest.TestCase):
    def test_switch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "dj-club"
            source.mkdir()
            marker = root / ".pai-env.json"
            for name, data in {
                "environment": {"physics": "mujoco", "robots": ["lamp", "reachy-mini"]},
                "challenge": {}, "scene": {},
                "physics": {"loose": [{"id": "cup", "position": [0, 0, 0]}]},
            }.items():
                (source / (name + ".json")).write_text(json.dumps(data), encoding="utf-8")
            agents, topics = root / "AGENTS.md", root / "TOPICS.md"
            sensors = {"light/drawn": {"on": True}, "body/capabilities": {"kind": "reachy-mini"}}

            def switch(kind):
                saved = env_agent.write_guides(source, marker, [{}], sensors, kind=kind)
                marker.write_text(json.dumps({"guides": saved}), encoding="utf-8")
                return agents.read_text(encoding="utf-8"), topics.read_text(encoding="utf-8")

            agent, sample = switch("lamp")
            self.assertIn("shoulder, elbow", agent)
            self.assertIn("base_yaw", sample)
            agent, sample = switch("reachy-mini")
            self.assertIn("right antenna, left antenna", agent)
            self.assertNotIn("shoulder, elbow", agent)
            self.assertIn('"a": "reachy-mini"', sample)
            self.assertNotIn("light/drawn", sample)
            self.assertNotIn("base_yaw", sample)
            agents.write_text("personal notes", encoding="utf-8")
            self.assertEqual(switch("lamp")[0], "personal notes")

    def test_club_switch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "dj-club"
            folder.mkdir()
            marker = root / ".pai-env.json"
            brief = root / "PROBLEM.md"
            (folder / "NOTES.md").write_text(
                "# Club\n## Reachy Mini · nod\n## Lamp · sweep\n## Shared tips\n", encoding="utf-8")
            item = {"title": "Set", "problem": "A lamp is the DJ",
                    "rubric": [{"say": "Keep time with the lamp."}]}

            def switch(kind):
                digest = env_output.write_guide(folder, marker, "Club", [item], kind=kind)
                marker.write_text(json.dumps({"guide_sha256": digest}), encoding="utf-8")
                return brief.read_text(encoding="utf-8")

            reachy = switch("reachy-mini")
            self.assertIn("Reachy Mini is the DJ", reachy)
            self.assertIn("3 to 10 seconds", reachy)
            self.assertIn("Keep time with the lamp.", reachy)
            self.assertIn("Shared tips", reachy)
            self.assertIn("nod", reachy)
            self.assertNotIn("sweep", reachy)
            lamp = switch("lamp")
            self.assertIn("A lamp is the DJ", lamp)
            self.assertIn("sweep", lamp)
            self.assertNotIn("Reachy Mini", lamp)
            brief.write_text("personal notes", encoding="utf-8")
            self.assertEqual(switch("reachy-mini"), "personal notes")

    def test_club_sample_preserves_source(self):
        facts = {"crate": ["song"], "table": {"your body": "shoulder, elbow"}}
        sample = env_robot_guide.club_sample(facts)
        self.assertEqual(sample["crate"], facts["crate"])
        self.assertIn("body/capabilities", sample["table"]["your body"])
        self.assertNotIn("shoulder", sample["table"]["your body"])
        self.assertEqual(facts["table"]["your body"], "shoulder, elbow")

    def test_author(self):
        for source in (None, "dj-club"):
            text = env_author_guide.guide("demo", source, kind="reachy-mini", robot="pip")
            self.assertIn("pai env open demo --robot pip", text)
            self.assertIn("pai env check . --robot pip", text)
            self.assertIn("pai env fork demo my-copy", text)
            self.assertNotIn("Try this sweep", text)
            self.assertIn("no lamp arm", text)
        default = env_author_guide.guide("demo")
        self.assertIn("Try this sweep", default)
        self.assertIn("`pai env open demo`", default)
        self.assertIn("`pai login`", env_agent.instructions(True))

    def test_record(self):
        for scene, expected in (({}, "lamp"), ({"robot_kind": "reachy-mini"}, "reachy-mini")):
            run = env_agent.Run("demo", 0, {"title": "Demo", "lasts": 2}, 1, False, scene)
            self.assertEqual(run.data["robot_kind"], expected)


if __name__ == "__main__":
    unittest.main()


def test_club_beat_example_restarts_on_a_continuous_clock(tmp_path, capsys):
    from types import SimpleNamespace

    folder = tmp_path / "dj-club"
    folder.mkdir()
    for name in ("challenge", "environment", "scene"):
        (folder / f"{name}.json").write_text("{}")
    stopped = {"state": "stopped", "next_cue": 1}
    items = [{"start": {"music/now": stopped}}]
    playing = dict(state="playing", cue=1, bpm=120, started_s=5, position_s=0)
    for kind in ("lamp", "reachy-mini"):
        text = env_agent.topics(folder, items, {}, kind=kind)
        assert "3 to 10 seconds" in text and "varies by night" in text
        section = text.split("#### Keep the beat", 1)[1].split("\n### ", 1)[0]
        on_track, on_clock = [block.split("```")[0] for block in section.split("```python\n")[1:]]
        clock = {}
        state = dict(cue=None, clock=clock, pai=SimpleNamespace(latest={"sim/clock": clock}.get))
        for start in (5, 446.0857):
            clock["s"] = start
            for message in (stopped, playing):
                state["message"] = message
                exec(on_track, state)
            for offset in (0, 0.1, 0.6, 20.1):
                clock["s"] = start + offset
                if offset == 20.1:
                    state["message"] = dict(playing, position_s=20)
                    exec(on_track, state)
                exec(on_clock, state)
            assert capsys.readouterr().out.splitlines() == ["Beat 0", "Beat 1", "Beat 40"]
