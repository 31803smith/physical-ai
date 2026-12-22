"""Offline tests for the on-demand model cache using synthetic package data."""
from hashlib import sha256
from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from pai import reachy_model as model


@pytest.fixture
def source(tmp_path, monkeypatch):
    def missing(name):
        raise model.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(model.metadata, "distribution", missing)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path))
    xml = b'<mujoco><asset><mesh file="nested/test.stl"/></asset></mujoco>'
    assets = [b"{}", b"test"]
    data = BytesIO()
    with ZipFile(data, "w") as wheel:
        wheel.writestr("reachy_mini/" + model.XML.as_posix(), xml)
        wheel.writestr("reachy_mini/assets/kinematics_data.json", assets[0])
        wheel.writestr("reachy_mini/" + model.XML.parent.as_posix() + "/assets/nested/test.stl", assets[1])
        wheel.writestr("reachy_mini/unused.py", b"unused")
        wheel.writestr(f"reachy_mini-{model.VERSION}.dist-info/licenses/LICENSE", b"licence")
    payload = data.getvalue()
    monkeypatch.setattr(model, "SIZE", len(payload))
    monkeypatch.setattr(model, "WHEEL_SHA", sha256(payload).hexdigest())
    monkeypatch.setattr(model, "XML_SHA", sha256(xml).hexdigest())
    monkeypatch.setattr(model, "ASSETS_SHA", sha256(b"".join(sha256(b).digest() for b in assets)).hexdigest())
    monkeypatch.setattr(model, "urlopen", lambda *a, **kw: BytesIO(payload))
    return payload


def test_first_use_then_offline(source, monkeypatch, capsys):
    with pytest.raises(ValueError, match="No verified"):
        model.model_path()
    xml = model.model_path(fetch=True)
    root = xml.parents[3]
    assert (root / "LICENSE").read_bytes() == b"licence"
    assert not list(root.rglob("*.py"))
    assert len(capsys.readouterr().err.splitlines()) == 1
    monkeypatch.setattr(model, "urlopen", lambda *a, **kw: pytest.fail("unexpected download"))
    assert model.model_path(fetch=True) == model.model_path() == xml
    assert not capsys.readouterr().err
    (root / model.CONFIG).write_bytes(b"bad")
    with pytest.raises(ValueError, match="verification failed"):
        model.model_path(fetch=True)


def test_installed_model(source, monkeypatch, tmp_path):
    xml = model.model_path(fetch=True)
    dist = SimpleNamespace(version=model.VERSION, locate_file=lambda name: xml.parents[3])
    monkeypatch.setattr(model.metadata, "distribution", lambda name: dist)
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "empty"))
    assert model.model_path() == xml


@pytest.mark.parametrize("corrupt", ["wheel", "xml", "asset", "network"])
def test_bad_input_never_committed(source, monkeypatch, tmp_path, corrupt):
    def offline(*args, **kwargs):
        raise OSError("offline")

    if corrupt == "network":
        monkeypatch.setattr(model, "urlopen", offline)
    else:
        key = {"wheel": "WHEEL_SHA", "xml": "XML_SHA", "asset": "ASSETS_SHA"}[corrupt]
        monkeypatch.setattr(model, key, "wrong")
    with pytest.raises(ValueError):
        model.model_path(fetch=True)
    assert not any(p.is_file() for p in tmp_path.rglob("*"))


@pytest.mark.parametrize("version", [(3, 10), (3, 14)])
def test_unsupported_python_explains_reachy_range_before_lookup(monkeypatch, version):
    from pai import reachy_body
    monkeypatch.setattr(reachy_body, "sys", SimpleNamespace(version_info=version))
    with pytest.raises(ValueError, match="Reachy Mini needs Python 3.11 to 3.13"):
        reachy_body.model_path(fetch=True)
