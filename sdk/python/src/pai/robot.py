"""Manage the same named robots as pai robot."""
from ._commands import run as _run

__all__ = ["ls", "new", "use", "info"]


def ls() -> list[dict]:
    return _run("robot", "ls")


def new(model: str, name: str | None = None) -> dict:
    """Create and start a virtual robot."""
    return _run("robot", "new", model, *([] if name is None else [name]))


def use(name: str) -> dict:
    """Select a robot and ask it to nod. Existing connections stay open."""
    return _run("robot", "use", name)


def info(name: str | None = None) -> dict:
    return _run("robot", "info", *([] if name is None else [name]))
