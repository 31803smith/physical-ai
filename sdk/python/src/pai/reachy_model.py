"""Resolve Reachy Mini from Pollen's package on the user's machine."""
from hashlib import sha256
from http.client import HTTPException
from importlib import metadata
from io import BytesIO
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from urllib.request import urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile

VERSION = "1.16.0"
URL = ("https://files.pythonhosted.org/packages/2a/c7/"
       "7e1088697b7658baa77cb64b4ab199e539aaeca1f6c1d055d4be008dd8f6/"
       "reachy_mini-1.16.0-py3-none-any.whl")
SIZE = 21527606
WHEEL_SHA = "1587129ec518bfbeab7837ba2e43995a621afe6e4be728bb1e0e1d4d6b363d39"
XML_SHA = "efd7e49d4288e5ef53945771a1f116584aa2c8b89721b725d5d77da9f0fcbf46"
ASSETS_SHA = "f4c4acf1e66ba63fedeae930437c900a7e30084565f504744906a18a62f1e178"
XML = Path("descriptions/reachy_mini/mjcf/reachy_mini.xml")
CONFIG = Path("assets/kinematics_data.json")


def _assets(data):
    # Only read paths from the exact upstream XML. Preserve nested collision meshes.
    if sha256(data).hexdigest() != XML_SHA:
        raise ValueError("Unexpected Reachy Mini model XML.")
    meshes = sorted({node.attrib["file"] for node in ET.fromstring(data).iter("mesh")})
    return [CONFIG, *(XML.parent / "assets" / name for name in meshes)]


def _verified(root):
    xml = root / XML
    try:
        paths = _assets(xml.read_bytes())
        digest = sha256()
        for path in paths:
            digest.update(sha256((root / path).read_bytes()).digest())
        if digest.hexdigest() == ASSETS_SHA:
            return xml
    except (ValueError, OSError):
        pass
    return None


def _download(root):
    print(f"Fetching Reachy Mini {VERSION} from Pollen Robotics on PyPI under Pollen’s licence "
          "(hardware designs CC BY-SA-NC).", file=sys.stderr, flush=True)
    with urlopen(URL, timeout=60) as response:
        data = response.read(SIZE + 1)
    if len(data) != SIZE or sha256(data).hexdigest() != WHEEL_SHA:
        raise ValueError("Reachy Mini download failed verification. Check the connection and retry.")
    # Never import or install the hardware runtime. Read only the model and licence.
    with ZipFile(BytesIO(data)) as wheel:
        xml = wheel.read("reachy_mini/" + XML.as_posix())
        for path in [XML, *_assets(xml)]:
            dest = root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(wheel.read("reachy_mini/" + path.as_posix()))
        (root / "LICENSE").write_bytes(wheel.read(f"reachy_mini-{VERSION}.dist-info/licenses/LICENSE"))


def model_path(*, fetch=False):
    """Only explicit CLI preparation may fetch. Viewer and physics callers stay offline."""
    try:
        dist = metadata.distribution("reachy-mini")
        if dist.version == VERSION:
            xml = _verified(Path(dist.locate_file("reachy_mini")))
            if xml:
                return xml
    except metadata.PackageNotFoundError:
        pass
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    root = cache.absolute() / "physical-ai" / "reachy-mini" / VERSION
    xml = _verified(root)
    if xml:
        return xml
    if root.exists() or root.is_symlink():
        raise ValueError(f"Reachy Mini model verification failed. Move {root} aside and try again.")
    if not fetch:
        raise ValueError("No verified Reachy Mini model. Run pai robot ls and open the environment with --robot NAME using a Reachy Mini robot.")
    try:
        root.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=root.parent) as tmp:
            stage = Path(tmp) / "model"
            _download(stage)
            if not _verified(stage):
                raise ValueError("Downloaded Reachy Mini model failed verification.")
            try:
                stage.rename(root)
            except OSError:
                # Another process may have completed the same first use.
                if not _verified(root):
                    raise
        return root / XML
    except (OSError, HTTPException) as exc:
        raise ValueError(f"Cannot cache Pollen Robotics’ Reachy Mini model in {root}. "
                         f"Check internet access and folder permissions, then retry. {exc}") from exc
