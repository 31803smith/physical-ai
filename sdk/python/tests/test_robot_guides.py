"""Robot switching refreshes generated guidance and keeps local edits."""
import json
from pathlib import Path
import tempfile
import unittest

from pai import env_agent, env_author_guide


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

    def test_author(self):
        for source in (None, "dj-club"):
            text = env_author_guide.guide("demo", source, kind="reachy-mini")
            self.assertIn("pai env open demo --kind reachy-mini", text)
            self.assertNotIn("Try this sweep", text)
            self.assertIn("no lamp arm", text)
        self.assertIn("Try this sweep", env_author_guide.guide("demo"))

    def test_record(self):
        for scene, expected in (({}, "lamp"), ({"robot_kind": "reachy-mini"}, "reachy-mini")):
            run = env_agent.Run("demo", 0, {"title": "Demo", "lasts": 2}, 1, False, scene)
            self.assertEqual(run.data["robot_kind"], expected)


if __name__ == "__main__":
    unittest.main()
