"""Run a trusted working folder locally or submit its program for an official score."""
from ._commands import run as _run

__all__ = ["test", "submit"]


def test(folder=".", *, variation=0, speed=1, robot=None) -> list[dict]:
    """Execute main.py in an open environment and return its practice events."""
    return _run("env", "test", "--variation", str(variation), "--speed", str(speed),
                *([] if robot is None else ["--robot", robot]), folder=folder, events=True)


def submit(folder=".", *, dry_run=False, robot=None) -> dict:
    """Send the working folder for scoring, or preview the files with dry_run=True."""
    if not isinstance(dry_run, bool):
        raise TypeError("dry_run must be True or False")
    return _run("env", "submit", *(["--dry-run"] if dry_run else []),
                *([] if robot is None else ["--robot", robot]), folder=folder)
