"""Private process entry point for virtual robots and integration fixtures."""

import argparse

from . import cli, client
from .cli import _port


def main(argv=None):
    sim = argparse.ArgumentParser(allow_abbrev=False)
    sim.add_argument("--json", action="store_true")
    sim.add_argument("--robot", dest="target")
    sim.add_argument("what", nargs="?", choices=["status", "stop", "scene", "play", "people", "touch", "hear", "air", "programs"],
                     help="check or stop the simulator, choose a scene, play a moment or change a sense; "
                          "programs SOCKET: run a simulator's programs as this user (see --programs-by)")
    sim.add_argument("value", nargs="?", help="scene or moment name, a value for the simulated sense, or a socket")
    sim.add_argument("--example", action="store_true", help="run the bundled example for a moment")
    sim.add_argument("--check", action="store_true", help="wait for the moment and require every goal")
    sim.add_argument("--speed", type=float, help="play a moment at this multiple of real time (0.1 to 100)")
    sim.add_argument("--port", type=_port, default=None,
                     help=f"its port (default: {client.DEFAULT_PORT}, or a free one if that is taken; 0: a free one)")
    sim.add_argument("--background", action="store_true",
                     help="keep the virtual robot running after this terminal closes")
    sim.add_argument("--fast", action="store_true", help="answer at once, for unit tests (default: a robot's time)")
    sim.add_argument("--drop", action="store_true",
                     help="drop every gesture and move, as a held lamp does: test your except pai.ServiceError")
    sim.add_argument("--mirror", metavar="DIR", help="serve the viewer from this folder (default: the SDK viewer)")
    sim.add_argument("--programs-by", metavar="SOCKET",
                     help="run programs as the user who owns the host process at SOCKET")
    sim.add_argument("--from-user", metavar="USER",
                     help="allow only this user’s simulator to start programs (default: current user)")
    args = sim.parse_args(argv)
    args.command = "sim"
    args.run = cli._sim
    return cli._dispatch(args)


if __name__ == "__main__":
    raise SystemExit(main())
