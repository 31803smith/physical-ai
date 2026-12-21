"""The simulator must stop descendants even when their parent has already exited."""

import os
import sys
import time

import pytest


@pytest.mark.skipif(os.name != "nt", reason="Windows job objects")
@pytest.mark.parametrize("exit_first", [False, True])
def test_program_tree(tmp_path, exit_first):
    import _winapi

    from pai._windows_program import WindowsProgram
    from pai.testing import _end_group

    boot = f"""
import pathlib, subprocess, sys, time
assert sys.stdin.read() == ''
child = subprocess.Popen([sys.executable, '-I', '-S', '-c', 'import time; time.sleep(60)'])
pathlib.Path('tmp').write_text(str(child.pid))
pathlib.Path('tmp').rename('pid')
if not {exit_first}:
    time.sleep(60)
"""
    process = WindowsProgram([sys.executable, "-I", "-S", "-u", "-c", boot],
                             cwd=tmp_path, env=os.environ.copy())
    try:
        if exit_first:
            assert process.wait(timeout=15) == 0
        ready = tmp_path / "pid"
        deadline = time.monotonic() + 15
        while not ready.exists():
            assert time.monotonic() < deadline, "child failed to start"
            time.sleep(0.02)
        child = _winapi.OpenProcess(_winapi.SYNCHRONIZE, False, int(ready.read_text()))
        try:
            assert _winapi.WaitForSingleObject(child, 0) == _winapi.WAIT_TIMEOUT
            assert _end_group(process)
            assert process.wait(timeout=5) is not None
            assert _winapi.WaitForSingleObject(child, 5000) == _winapi.WAIT_OBJECT_0
        finally:
            _winapi.CloseHandle(child)
    finally:
        assert _end_group(process)
        process.stdout.close()
        process.stderr.close()
