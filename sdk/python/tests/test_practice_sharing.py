"""Run against an installed Creator wheel. No simulator or site required."""
import json
import subprocess
import sys

import pytest
from pai import environments


@pytest.mark.parametrize("name", ["my-place", "my-club"])
@pytest.mark.parametrize("custom", [False, True])
@pytest.mark.parametrize("flags", [[], ["--dry-run"]])
def test_share_source_instead_of_uploading(tmp_path, monkeypatch, name, custom, flags):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setenv("PAI_HOME", str(tmp_path / "home"))
    monkeypatch.delenv("PAI_SITE_URL", raising=False)
    source = tmp_path / ("custom" if custom else "environments") / name
    source.mkdir(parents=True)
    monkeypatch.setenv("PAI_ENVIRONMENTS", str(source.parent))
    info = {"name": name, "scored_by": "goals"}
    if name == "my-club":
        info["remix_of"] = "dj-club"
    (source / "environment.json").write_text(json.dumps(info))
    environments.remember(source)
    working = tmp_path / name
    working.mkdir()
    (working / ".pai-env.json").write_text(json.dumps({"name": name}))
    # No main.py or credentials. Refusal must precede packing and sign-in.
    result = subprocess.run([sys.executable, "-m", "pai", "env", "submit", *flags],
                            cwd=working, capture_output=True, text=True, timeout=30)
    assert result.returncode != 0
    assert not result.stdout
    folder = f"{name}/ containing environment.json" if custom else f"../environments/{name}/"
    assert result.stderr.splitlines() == [
        f"pai: {name} is practice only. To share it, send the source folder {folder}"]
