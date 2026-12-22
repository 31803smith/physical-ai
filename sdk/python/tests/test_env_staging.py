"""Viewer selection should only expose the current room's public files."""
import pytest
from pai import env_cli, testing


@pytest.fixture
def room(tmp_path, monkeypatch):
    pages = tmp_path / "pages"
    pages.mkdir()
    (pages / "index.html").write_text("test")
    monkeypatch.setattr(testing, "mirror_pages", lambda: pages)
    monkeypatch.setattr(env_cli.data, "created", lambda _: None)
    folder = (tmp_path / "studio").resolve()
    folder.mkdir()
    (folder / "picture.jpg").write_bytes(b"cover")
    for kind in ("room", "voices", "starter"):
        (folder / kind).mkdir()
    return folder


@pytest.mark.parametrize("rel", ["room", "voices", "room/nested", "voices/nested",
                                 "picture.jpg", "room/map.png", "voices/clip.wav"])
def test_reject_linked_assets(room, rel):
    path = room / rel
    other = room.parent / "outside"
    if not path.suffix:
        other.mkdir()
        if path.exists():
            path.rmdir()
    else:
        other.write_bytes(b"outside")
        path.unlink(missing_ok=True)
    path.symlink_to(other, target_is_directory=other.is_dir())
    target = room.parent / "viewer"
    with pytest.raises(ValueError, match="link"):
        env_cli._viewer(room, "studio", target=target)
    assert not target.exists()


@pytest.mark.parametrize("rel", ["starter", "starter/main.py", "starter/facts.json"])
def test_reject_linked_starter(room, rel):
    other = room.parent / "outside"
    if rel == "starter":
        other.mkdir()
        (other / "main.py").touch()
        (room / rel).rmdir()
    else:
        other.touch()
    (room / rel).symlink_to(other, target_is_directory=other.is_dir())
    with pytest.raises(ValueError, match="link"):
        env_cli._source(room, rel, directory=rel == "starter", optional=rel.endswith(".json"))


def test_replace_old_tree_and_keep_previous_on_failure(room, monkeypatch):
    target = room.parent / "viewer"
    (room / "room/map.png").touch()
    (room / "voices/clip.wav").touch()
    env_cli._viewer(room, "studio", target=target)
    (room / "room/map.png").unlink()
    (room / "voices/clip.wav").unlink()
    with monkeypatch.context() as m:
        def fail(*args):
            raise OSError("disk full")
        m.setattr(env_cli, "_copy_assets", fail)
        with pytest.raises(OSError, match="disk full"):
            env_cli._viewer(room, "new", target=target)
    assert (target / "rooms/map.png").exists()
    assert (target / "voices/studio/clip.wav").exists()
    env_cli._viewer(room, "new", target=target)
    for name in ("map.png", "clip.wav", "studio.jpg"):
        assert not list(target.rglob(name))
    assert (target / "rooms/new.jpg").read_bytes() == b"cover"


def test_compiled_room_without_downloadable_assets(room):
    (room / "room").rmdir()
    (room / "voices").rmdir()
    target = room.parent / "viewer"
    env_cli._viewer(room, "studio", target=target)
    assert (target / "mirror/rooms/studio.jpg").read_bytes() == b"cover"
    assert (target / "index.html").is_file()
