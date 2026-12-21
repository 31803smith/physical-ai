"""Startup and failure diagnostics for a local main.py."""
from __future__ import annotations

import re
import sys
import threading
import time
from pathlib import Path

from .errors import LampError

READY = "PAI_ENV_READY"
CONNECT_SECONDS = 15


def check_source():
    try:
        compile(Path("main.py").read_bytes(), "main.py", "exec", dont_inherit=True)
    except SyntaxError as error:
        raise LampError(f"Fix main.py line {error.lineno or 1} ({error.msg}), then run pai env test.") from None


class Diagnostics:
    """Drain stderr even for a chatty program. Keep only the last traceback location and error."""

    def __init__(self, program):
        self.program = program
        self.ready = threading.Event()
        self.location = "main.py"
        self.detail = ""
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self):
        trace = False
        with self.program.stderr as stream:
            for line in stream:
                if line.rstrip() == READY:
                    self.ready.set()
                    continue
                if line.startswith("Traceback (most recent call last):"):
                    trace = True
                if not trace:
                    print(line, end="", file=sys.stderr, flush=True)
                    continue
                frame = re.search(r'File "(?:.*[/\\])?main\.py", line (\d+)', line)
                if frame:
                    self.location = f"main.py line {frame[1]}"
                if line and not line[0].isspace():
                    self.detail = " ".join(line.split())[:180]

    def check(self):
        code = self.program.poll()
        if code is None:
            return
        self.reader.join(timeout=1)
        if code:
            why = self.detail or f"exited with status {code}"
            raise LampError(f"{self.location} ({why}). Fix it and run pai env test again.")
        if not self.ready.is_set():
            raise LampError("main.py exited without connecting. Call pai.connect() and run pai env test again.")

    def wait(self):
        deadline = time.monotonic() + CONNECT_SECONDS
        while not self.ready.wait(0.05):
            self.check()
            if time.monotonic() >= deadline:
                raise LampError(f"main.py did not connect in {CONNECT_SECONDS}s. Call pai.connect() before waiting or doing slow work.")
        # Let subscriptions settle before the first room event.
        time.sleep(0.5)
        self.check()
