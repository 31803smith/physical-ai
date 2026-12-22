"""Check the base and opt-in dependency sets without downloading native code."""
from pathlib import Path

import pytest
from packaging.requirements import Requirement

try:
    import tomllib
except ImportError:
    import tomli as tomllib


PROJECT = tomllib.loads((Path(__file__).resolve().parents[1] / "pyproject.toml").read_text())["project"]
KINEMATICS = "reachy-mini-rust-kinematics"


def dependencies(system, machine, python="3.12", implementation="cpython", extra=None):
    env = dict(sys_platform=system, platform_machine=machine,
               python_version=python, implementation_name=implementation)
    specs = PROJECT["dependencies"] + PROJECT["optional-dependencies"].get(extra, [])
    return {req.name: str(req.specifier) for req in map(Requirement, specs)
            if req.marker is None or req.marker.evaluate(env)}


@pytest.mark.parametrize("system, machine", [
    ("darwin", "x86_64"), ("darwin", "arm64"),
    ("linux", "x86_64"), ("linux", "aarch64"), ("linux", "armv7l"), ("linux", "i686"),
    ("win32", "AMD64"), ("win32", "x86"),
])
def test_base_includes_the_pinned_extension_on_wheel_targets(system, machine):
    for python in ("3.11", "3.12", "3.13"):
        assert dependencies(system, machine, python)[KINEMATICS] == "==1.0.3"
    for python in ("3.10", "3.14"):
        assert KINEMATICS not in dependencies(system, machine, python, extra="reachy")


@pytest.mark.parametrize("system, machine", [
    ("darwin", "aarch64"), ("linux", "riscv64"), ("win32", "ARM64"), ("freebsd", "x86_64"),
])
def test_unmatched_target_resolves_base_without_reachy(system, machine):
    base = dependencies(system, machine)
    assert set(base) == {"mujoco", "Pillow", "websockets"}
    assert dependencies(system, machine, extra="reachy") == {**base, KINEMATICS: "==1.0.3"}


def test_other_interpreters_can_opt_in():
    assert KINEMATICS not in dependencies("linux", "x86_64", implementation="pypy")
