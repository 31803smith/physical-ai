# The apps' fixed launcher (#7415, piece 2): root's, shipped beside the helper,
# never in a package. `python3 -I` ignores the working folder and PYTHONPATH,
# so an app's own `src/` is not importable under it; this puts it on the path
# and runs the entry named in `entry.env` (the unit's EnvironmentFile).
#
# It refuses what the helper would have refused (a bad name or entry, or a
# module that is not there) with exit 78 (EX_CONFIG), which the unit lists in
# RestartPreventExitStatus= so a refused entry does not loop. A crash inside
# the app's own code is not a refusal: its exit is the app's.
#
# When pai-control restarts (every update does), the app's connection drops
# and the app fails `closed` (or `no_app_socket` while the socket is gone). The
# launcher then waits for the socket to answer again, pausing longer each time
# up to a minute, and runs the app's module again in this process, so the unit
# never fails and systemd counts no restart. A socket that still answers, the
# same one, closed the app on purpose (the owner removed or stopped it): the
# app's exit stays the app's. So does an app that left a thread running (a
# GPIO or audio reader, a timer): a second run beside it would add a copy
# holding the dead connection, so it exits as before and systemd restarts the
# unit clean. The re-run keeps no state of the app's own; what stays from the
# first run is what it registered outside its modules (atexit and logging
# handlers) and the SDK's own modules. An app that catches the lost
# connection itself and exits non-zero (`except LampError: sys.exit(1)`), or
# that returns from `wait_closed()` and then calls `sys.exit(1)` (a Store app,
# tap-time), is treated alike: a non-clean SystemExit is told by the socket
# alone. Every ending that is not run again says why in one line first.
#
# PAI_APPS_ROOT and PAI_APPS_SOCKET are for tests. The unit never sets them.
import importlib.util
import os
import re
import runpy
import socket
import stat
import sys
import threading
import time
import traceback

REFUSED = 78
NAME = re.compile(r"[a-z][a-z0-9-]{0,23}\Z")
PART = r"[a-z_][a-z0-9_]*"
ENTRY = re.compile(PART + r"(\." + PART + r"){0,7}\Z")
# Seconds between looks at a socket that is not back yet.
WAITS = (1, 2, 5, 10, 30, 60)
# Looks, 0.2 s apart, at a socket that looks unchanged after an app's exit.
SETTLE = 10


def refuse(why):
    print("pai-apps launcher: " + why, file=sys.stderr)
    sys.exit(REFUSED)


def setting(key, default):
    # Keep old callers for one release. An explicit empty value wins.
    return os.environ.get("PAI_" + key, os.environ.get("LAMP_" + key, default))


name = sys.argv[1] if len(sys.argv) > 1 else setting("APP_NAME", "")
entry = os.environ.get("ENTRY", "")
if not NAME.match(name):
    refuse("not an app name")
# The older names beside the PAI_ ones are a backup for apps built before the rename.
os.environ["PAI_APP_NAME"] = os.environ["LAMP_APP_NAME"] = name
door = os.environ.get("PAI_APPS_SOCKET", "/run/pai-apps/apps.sock")
os.environ["PAI_APP_SOCKET"] = os.environ["LAMP_APP_SOCKET"] = door
if len(entry) > 128 or not ENTRY.match(entry):
    refuse("not an entry")

root = setting("APPS_ROOT", "/opt/pai/apps")
src = os.path.join(root, name, "current", "src")
sys.path.insert(0, src)
# The lamp's one copy of the SDK (lamp-update's, root's, read-only), after the
# app's own src; `python3 -I` ignores PYTHONPATH.
sdk = "/usr/local/lib/pai/sdk-python"
sys.path.append(sdk if os.path.isdir(sdk) else "/usr/local/lib/lampos/sdk-python")
sys.dont_write_bytecode = True

try:
    found = importlib.util.find_spec(entry)
except (ImportError, ValueError):
    found = None
if found is None:
    refuse("the entry is not in the app's src")



def stays(why):
    """One line to the journal: this app is not run again, and why."""
    print("pai-apps launcher: not run again: " + why, file=sys.stderr, flush=True)


def socket_now(path):
    """Which socket is at `path` (its device and inode), or None."""
    try:
        found = os.stat(path)
    except OSError:
        return None
    return (found.st_dev, found.st_ino) if stat.S_ISSOCK(found.st_mode) else None


def still_the_same(before):
    """Whether the lamp's socket is still the one the run began on, answering, after a moment: pai-control closes an app's
    connection a little before its socket goes (and a new one binds), so the look at once may find the old one still
    answering. A socket that stays for the whole wait is the lamp closing the app on purpose."""
    for _ in range(SETTLE):
        if socket_now(door) != before or not answers(door):
            return False
        time.sleep(0.2)
    return True


def answers(path):
    probe = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        probe.settimeout(2)
        probe.connect(path)
        return True
    except OSError:
        return False
    finally:
        probe.close()


def connection_lost(error):
    """Whether the app failed because its connection to the lamp went: the SDK's `closed` or `no_app_socket`,
    raised or behind what was raised."""
    seen = set()
    while error is not None and id(error) not in seen:
        seen.add(id(error))
        if getattr(error, "code", None) in ("closed", "no_app_socket"):
            return True
        error = error.__cause__ or error.__context__
    return False


while True:
    before = socket_now(door)
    try:
        runpy.run_module(entry, run_name="__main__", alter_sys=True)
        break
    except (Exception, SystemExit) as error:
        # Whatever ends the app's run and is not run again says why in one line first: a SystemExit ends the process
        # without a word of its own, and the journal is where a lamp's owner reads.
        if isinstance(error, SystemExit) and error.code in (None, 0):
            stays("the app exited cleanly (a clean exit is the app's)")
            raise
        # A SystemExit may have nothing of the SDK's error behind it (`asyncio.run(main())` returns once `wait_closed()`
        # does, then `sys.exit(1)` at the module's end): the launcher cannot see the connection go, so for it the socket
        # decides below, as for every other ending.
        if not connection_lost(error) and not isinstance(error, SystemExit):
            stays(f"the app failed with {type(error).__name__}, and the lamp's connection did not go: its exit is the app's")
            raise
        if threading.active_count() > 1:
            stays(f"the app left {threading.active_count() - 1} thread(s) running, so a second run would add copies holding the dead connection")
            raise
        if before is not None and still_the_same(before):
            stays("the lamp's socket stayed the same one and answers: the lamp closed the app on purpose, so its exit is the app's")
            raise
        traceback.print_exc()
        print("pai-apps launcher: the app socket went (pai-control restarts); the app runs again when it is back",
              file=sys.stderr, flush=True)
    looks = 0
    while not answers(door):
        time.sleep(WAITS[min(looks, len(WAITS) - 1)])
        looks += 1
    # A fresh start: the app's own modules are imported again.
    for module in [key for key, value in list(sys.modules.items())
                   if (getattr(value, "__file__", None) or "").startswith(src + os.sep)]:
        del sys.modules[module]
