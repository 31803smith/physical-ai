"""Bundled rooms built from the kit receive it from the viewer."""
import pytest

from pai import env_preview, environments
from test_comedy_environment import source


@pytest.mark.parametrize("name", sorted(env_preview.KIT_ROOMS))
def test_bundled_kit_room_is_compiled_with_a_palette(tmp_path, monkeypatch, name):
    monkeypatch.setattr(environments, "created", lambda _: None)
    (tmp_path / "index.html").write_text("<head></head>", encoding="utf-8")
    env_preview.select(source(name), name, tmp_path)
    page = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert 'data-compiled="true"' in page and "data-palette=" in page
    assert not list(tmp_path.glob("local-room-*.js"))


def test_other_unregistered_rooms_get_no_kit(tmp_path, monkeypatch):
    monkeypatch.setattr(environments, "created", lambda _: None)
    (tmp_path / "index.html").write_text("<head></head>", encoding="utf-8")
    env_preview.select(source("home-gym"), "home-gym", tmp_path)
    assert "pai-local-room" not in (tmp_path / "index.html").read_text(encoding="utf-8")
