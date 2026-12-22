"""Run CLI operations in a separate process so their robot and working folder stay local."""
import json
from pathlib import Path
import subprocess
import sys

from .errors import LampError


def run(*args, folder=None, events=False):
    # The working folder may itself contain pai.py. Use this exact installation.
    entry = ("import sys; sys.path.insert(0, sys.argv.pop(1)); "
             "from pai.cli import main; sys.exit(main())")
    result = subprocess.run(
        [sys.executable, "-I", "-c", entry, str(Path(__file__).resolve().parents[1]), *args, "--json"],
        cwd=folder, stdout=subprocess.PIPE, text=True, encoding="utf-8", stdin=subprocess.DEVNULL,
    )
    if result.returncode:
        try:
            message = json.loads(result.stdout.splitlines()[-1])["error"]
        except (ValueError, IndexError, KeyError, TypeError):
            message = f"pai {args[0]} {args[1]} failed (exit {result.returncode})"
        raise LampError(message)
    if events:
        return [json.loads(line) for line in result.stdout.splitlines() if line]
    return json.loads(result.stdout)
