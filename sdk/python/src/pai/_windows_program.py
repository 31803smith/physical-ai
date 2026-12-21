"""One Windows job per local simulator program, including children left after exit."""

import ctypes
import subprocess
import sys
import threading
import time
from ctypes import wintypes as win


class _Accounting(ctypes.Structure):
    # JOBOBJECT_BASIC_ACCOUNTING_INFORMATION
    _fields_ = [("times", ctypes.c_int64 * 4), ("page_faults", win.DWORD),
                ("total", win.DWORD), ("active", win.DWORD), ("terminated", win.DWORD)]


def _api(name, result, *arguments):
    function = getattr(ctypes.WinDLL("kernel32", use_last_error=True), name)
    function.restype = result
    function.argtypes = arguments
    return function


class WindowsProgram(subprocess.Popen):
    def __init__(self, argv, *, cwd, env):
        create = _api("CreateJobObjectW", win.HANDLE, win.LPVOID, win.LPCWSTR)
        assign = _api("AssignProcessToJobObject", win.BOOL, win.HANDLE, win.HANDLE)
        self._terminate_job = _api("TerminateJobObject", win.BOOL, win.HANDLE, win.UINT)
        self._query = _api("QueryInformationJobObject", win.BOOL, win.HANDLE, ctypes.c_int,
                           win.LPVOID, win.DWORD, win.LPDWORD)
        self._close_job = _api("CloseHandle", win.BOOL, win.HANDLE)
        self._end_lock = threading.Lock()
        # Run the isolated interpreter directly (a venv redirector can spawn it
        # before assignment). Leave stdin at EOF once the job owns the process.
        argv = list(argv)
        argv[0] = getattr(sys, "_base_executable", None) or sys.executable
        boot = argv.index("-c") + 1
        argv[boot] = "import sys\nif sys.stdin.buffer.read(1) != b'1': raise SystemExit(1)\n" + argv[boot]
        self._job = create(None, None)
        if not self._job:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            super().__init__(argv, cwd=cwd, env=env, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            try:
                with self.stdin:
                    if not assign(self._job, int(self._handle)):
                        raise ctypes.WinError(ctypes.get_last_error())
                    self.stdin.write(b"1")
            except BaseException:
                self.kill()
                self.wait()
                self.stdout.close()
                self.stderr.close()
                raise
        except BaseException:
            self._close_job(self._job)
            raise

    def end_group(self, timeout):
        # The exit watcher and an explicit stop can both reach here.
        with self._end_lock:
            if self._job is None:
                return True
            if not self._terminate_job(self._job, 1):
                return False
            until = time.monotonic() + timeout
            info = _Accounting()
            while self._query(self._job, 1, ctypes.byref(info), ctypes.sizeof(info), None):
                if not info.active:
                    self._close_job(self._job)
                    self._job = None
                    return True
                if time.monotonic() >= until:
                    break
                time.sleep(0.02)
            return False
