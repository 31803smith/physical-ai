"""The apps' launcher (os/crates/apps/launcher/run.py) under pai-control's restart: an installed app that does NOT use
`keep_connected`, run the way its unit runs it (`python3 -I run.py <name>`), fails `closed` when the socket's server
restarts; the launcher waits for the socket and runs the app again in the same process, so the unit never fails and
systemd counts no restart. A close on purpose (the app removed), with the same socket still answering, ends it. So
does a restart under an app that left a thread running: it exits as before, for systemd to restart the unit clean."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

import pytest
import websockets

import lampos
from lampos.testing import FakeLamp

LAUNCHER = Path(__file__).resolve().parents[3] / "apps" / "launcher" / "run.py"

# A plain app: one connection, its phrases, then it waits on calls until the lamp goes; nothing reconnects in it.
APP = """
import asyncio
import os

from lampos import Lamp


async def main():
    lamp = await Lamp.connect_app()
    await lamp.listen_for(["start studying"], print)
    print("connected", os.getpid(), flush=True)
    while True:
        await lamp.settings()
        await asyncio.sleep(0.05)


asyncio.run(main())
"""


# The same app with a thread of its own beside the connection (a GPIO or audio reader, a timer), still running when the
# connection goes.
THREADED_APP = APP.replace(
    "async def main():",
    "import threading\nimport time\n\n\n"
    "def reader():\n    while True:\n        time.sleep(0.05)\n\n\n"
    "async def main():\n    threading.Thread(target=reader, daemon=True).start()",
)

# The same app that catches the lost connection itself and exits 1 without a word, as an app's own error handling
# may: its SystemExit has the SDK's `closed` behind it, so the launcher runs it again all the same.
EXITING_APP = APP.replace(
    "asyncio.run(main())",
    "import sys\n\nfrom lampos import LampError\n\ntry:\n    asyncio.run(main())\nexcept LampError:\n    sys.exit(1)",
)


# The Store's tap-time app: it returns from `wait_closed()` when the connection goes, and calls `sys.exit(1)` at the end of
# the module, outside any `except`, so that systemd starts it again. Its SystemExit has no SDK error behind it.
WAIT_THEN_EXIT_APP = APP.replace(
    "    while True:\n        await lamp.settings()\n        await asyncio.sleep(0.05)\n",
    "    await lamp.wait_closed()\n",
).replace("asyncio.run(main())", "asyncio.run(main())\nimport sys\n\nsys.exit(1)")


def make_app(root: Path, text: str = APP) -> None:
    src = root / "studying" / "current" / "src"
    src.mkdir(parents=True)
    (src / "studying.py").write_text(text)
    # The lamp's SDK folder is not here: the app's src carries the SDK and websockets as links, after which
    # `python3 -I` finds them just as it finds the lamp's copy.
    (src / "lampos").symlink_to(Path(lampos.__file__).parent)
    (src / "websockets").symlink_to(Path(websockets.__file__).parent)


@pytest.mark.parametrize("text", [APP, EXITING_APP, WAIT_THEN_EXIT_APP], ids=["raises", "exits-1-itself", "exits-1-after-wait-closed"])
def test_the_launcher_runs_a_plain_app_again_after_pai_controls_restart_and_lets_a_removal_end_it(tmp_path, text):
    make_app(tmp_path / "apps", text)

    async def line(process) -> str:
        return (await asyncio.wait_for(process.stdout.readline(), 20)).decode().strip()

    async def go():
        async with FakeLamp(app=True, app_name="studying", app_grants=("hear",)) as fake:
            process = await asyncio.create_subprocess_exec(
                sys.executable, "-I", str(LAUNCHER), "studying",
                env={"PAI_APPS_ROOT": str(tmp_path / "apps"), "PAI_APPS_SOCKET": fake.app_path, "ENTRY": "studying",
                     "PATH": os.environ.get("PATH", "")},
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            try:
                first = await line(process)
                assert first.startswith("connected "), first
                assert list(fake.app_phrases.values()) == [["start studying"]]

                # The socket is gone past the launcher's first pause (1 s), so it looks more than once.
                await fake.restart_app_socket(down=1.5)
                again = await line(process)
                assert again == first, (again, first)  # the same process: no exit, no restart by systemd
                assert process.returncode is None
                assert list(fake.app_phrases.values()) == [["start studying"]]

                await fake.stop_app("this app was removed")
                code = await asyncio.wait_for(process.wait(), 20)
                said = (await process.stderr.read()).decode()
                assert code == 1, said
                assert said.count("the app runs again when it is back") == 1, said
                # It says why it is not run again (a SystemExit says nothing of its own).
                assert said.count("not run again") == 1 and "on purpose" in said, said
            finally:
                if process.returncode is None:
                    process.kill()
                    await process.wait()

    asyncio.run(asyncio.wait_for(go(), 60))


def test_a_restart_under_an_app_with_a_thread_of_its_own_ends_it_for_systemd_to_restart(tmp_path):
    make_app(tmp_path / "apps", THREADED_APP)

    async def go():
        async with FakeLamp(app=True, app_name="studying", app_grants=("hear",)) as fake:
            process = await asyncio.create_subprocess_exec(
                sys.executable, "-I", str(LAUNCHER), "studying",
                env={"PAI_APPS_ROOT": str(tmp_path / "apps"), "PAI_APPS_SOCKET": fake.app_path, "ENTRY": "studying",
                     "PATH": os.environ.get("PATH", "")},
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            try:
                first = (await asyncio.wait_for(process.stdout.readline(), 20)).decode().strip()
                assert first.startswith("connected "), first

                # A second run beside the reader would add a copy of it holding the dead connection: the app exits.
                await fake.restart_app_socket(down=1.5)
                code = await asyncio.wait_for(process.wait(), 20)
                said = (await process.stderr.read()).decode()
                assert code == 1, said
                assert "the app runs again when it is back" not in said, said
                assert "not run again: the app left 1 thread(s) running" in said, said
                assert (await process.stdout.read()).decode().count("connected ") == 0
            finally:
                if process.returncode is None:
                    process.kill()
                    await process.wait()

    asyncio.run(asyncio.wait_for(go(), 60))


# An app that exits 1 the moment it starts, whatever the lamp does (a bad setting, say).
EXITS_AT_ONCE_APP = "import sys\n\nsys.exit(1)\n"


def test_an_app_that_exits_1_at_once_with_the_socket_up_is_not_run_again_so_systemd_counts_it(tmp_path):
    make_app(tmp_path / "apps", EXITS_AT_ONCE_APP)

    async def go():
        async with FakeLamp(app=True, app_name="studying", app_grants=("hear",)) as fake:
            process = await asyncio.create_subprocess_exec(
                sys.executable, "-I", str(LAUNCHER), "studying",
                env={"PAI_APPS_ROOT": str(tmp_path / "apps"), "PAI_APPS_SOCKET": fake.app_path, "ENTRY": "studying",
                     "PATH": os.environ.get("PATH", "")},
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            try:
                code = await asyncio.wait_for(process.wait(), 20)
                said = (await process.stderr.read()).decode()
                # One run, then it exits: the unit fails, and systemd's own limits (5 starts in 10 minutes) apply.
                assert code == 1, said
                assert said.count("not run again") == 1 and "on purpose" in said, said
                assert "runs again when it is back" not in said, said
            finally:
                if process.returncode is None:
                    process.kill()
                    await process.wait()

    asyncio.run(asyncio.wait_for(go(), 60))


def test_a_stop_during_the_launchers_look_at_the_socket_ends_it_at_once(tmp_path):
    make_app(tmp_path / "apps", EXITS_AT_ONCE_APP)

    async def go():
        async with FakeLamp(app=True, app_name="studying", app_grants=("hear",)) as fake:
            process = await asyncio.create_subprocess_exec(
                sys.executable, "-I", str(LAUNCHER), "studying",
                env={"PAI_APPS_ROOT": str(tmp_path / "apps"), "PAI_APPS_SOCKET": fake.app_path, "ENTRY": "studying",
                     "PATH": os.environ.get("PATH", "")},
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            try:
                # The app has exited and the launcher is in its 2 s look; `pai stop` is systemd's SIGTERM.
                await asyncio.sleep(0.7)
                assert process.returncode is None, "the look is over before the stop"
                stopped = asyncio.get_running_loop().time()
                process.terminate()
                code = await asyncio.wait_for(process.wait(), 5)
                assert asyncio.get_running_loop().time() - stopped < 0.5
                assert code == -15, code
            finally:
                if process.returncode is None:
                    process.kill()
                    await process.wait()

    asyncio.run(asyncio.wait_for(go(), 60))
