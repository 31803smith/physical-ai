import json
from types import SimpleNamespace

from pai import env_agent, env_output, env_replay, sim_scenes, testing


def test_club_clock_and_contact(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".pai-env.json").write_text('{"name":"dj-club"}')
    bridge = testing.lamp_bridge(record=False)
    try:
        player = sim_scenes.Player(bridge, lambda *_: None, lambda: 0.)
        player.time_of_day = "23:00"
        ring = SimpleNamespace(reset_claims=lambda: None)
        env_output.install_actions(bridge, player, ring)
        events = []
        bridge.on_emit.append(lambda topic, data: events.append(data) if topic == env_output.ACTIONS else None)
        next(s["handler"] for s in bridge.services.values() if s["name"] == "sim/env_prepare")({})
        player.playing = True
        bridge.emit("sim/stage", dict(playing=True, elapsed_s=0, run=1, step=0, people=[]))
        cup = dict(id="cup", position=[0, .1, 0], quaternion=[0, 0, 0, 1])
        bridge.emit("world/poses", dict(t=.033, objects=[cup]))
        bridge.emit("world/poses", dict(t=.066, objects=[dict(cup, position=[0, .100001, 0])]))
        bridge.emit("world/contact", dict(t=.08, a="lamp", b="cup", event="hit"))
        bridge.emit("body/joint_states", dict(t=.1, name=["elbow"], position=[.7]))
        bridge.emit("world/poses", dict(t=.1, objects=[dict(cup, position=[0, .2, 0])]))
        player.deck = SimpleNamespace(track={"energy": [3, 4]})
        live = dict(state="playing", title="Low Sun", started_s=0)
        bridge.emit("music/now", live)
        with env_agent.Run("dj-club", 0, dict(title="Set", lasts=1), 4, False, {}) as run:
            for event in events:
                if "stage" not in event:
                    run.event(event)
            run.stage(dict(playing=False, elapsed_s=1, goals=[]))
        data = json.loads((tmp_path / "runs/1.json").read_text())
        assert data["poses"][-1]["t"] == .1
        assert [f["t"] for f in data["physics"]] == [.033, .1]
        _, replay = env_replay.recording("last")
        assert data["timeline"][-1]["value"] == live
        assert replay["show"][-1]["value"] == live
        assert "energy" not in live
        assert replay["soundtrack"] == {"Low Sun": [3, 4]}
        assert replay["physics"] == data["physics"]
        assert replay["show"][0]["topic"] == "world/contact"
    finally:
        bridge.close()
