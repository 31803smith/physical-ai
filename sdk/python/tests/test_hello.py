"""pai robot info, the first thing to run: the robot named nods once; with no name it says what it finds on
this network and moves nothing."""

from __future__ import annotations

import json
import socket
import sys
import threading
from contextlib import closing

import pytest
from conftest import FakeBody, lamp_bridge

from pai import cli


def run_cli(capsys, *argv: str) -> tuple[int, str, str]:
    code = cli.main(list(argv))
    out, err = capsys.readouterr()
    return code, out, err


@pytest.fixture(autouse=True)
def no_lamp_set(monkeypatch):
    monkeypatch.delenv("ROBOT", raising=False)


@pytest.fixture
def body():
    bridge = lamp_bridge()
    yield bridge, FakeBody(bridge), f"127.0.0.1:{bridge.port}"
    bridge.close()
    assert bridge.violations == []


def nods(bridge) -> list:
    return [request for service, request in bridge.calls if service == "body/mood"]


def test_registry_reads_never_nod_and_selection_does(capsys, body):
    bridge, _, address = body
    from conftest import registered
    name = registered(address)
    assert run_cli(capsys, "robot", "ls")[0] == 0
    code, out, err = run_cli(capsys, "robot", "info", name, "--json")
    assert code == 0 and json.loads(out)["address"] == address
    assert not err and not nods(bridge)
    assert run_cli(capsys, "robot", "use", name)[0] == 0
    assert len(nods(bridge)) == 1 and nods(bridge)[0]["gesture"] == "nod"


def test_unknown_name_never_moves_a_neighbour(capsys, body):
    assert run_cli(capsys, "robot", "use", "unknown")[0] == 2
    assert not nods(body[0])


def test_the_neighbours_are_this_computers_own_network_by_its_prefix(monkeypatch):
    prefix = {"192.0.2.42": 24, "198.51.101.8": 23, "10.2.3.4": 8, "100.100.100.100": 32, "203.0.113.6": 32}
    monkeypatch.setattr(cli, "_own_prefix", lambda own: prefix.get(own, 24))
    near = cli._neighbours("192.0.2.42")
    assert len(near) == 253 and "192.0.2.1" in near and "192.0.2.42" not in near
    # A /23: a robot in the other half is a neighbour too.
    both = cli._neighbours("198.51.101.8")
    assert len(both) == 509 and "198.51.100.7" in both
    # A very wide one: a /22 around this computer, no more.
    wide = cli._neighbours("10.2.3.4")
    assert len(wide) == 1021 and "10.2.0.1" in wide and "10.2.4.1" not in wide
    # No network, loopback, link-local, the shared range, and a point-to-point address.
    for none in (None, "127.0.0.1", "169.254.3.4", "100.100.100.100", "203.0.113.6"):
        assert cli._neighbours(none) == [], none


def test_the_prefix_is_read_as_linux_and_a_mac_say_it(monkeypatch):
    def says(text):
        monkeypatch.setattr(cli.subprocess, "run", lambda *a, **k: type("Ran", (), {"stdout": text})())

    says("2: eth0    inet 198.51.101.8/23 brd 198.51.101.255 scope global eth0")
    assert cli._own_prefix("198.51.101.8") == 23
    says("en0: flags=8863<UP>\n\tinet 198.51.101.8 netmask 0xfffffe00 broadcast 198.51.101.255")
    assert cli._own_prefix("198.51.101.8") == 23
    says("nothing of that address")
    assert cli._own_prefix("198.51.101.8") == 24


def test_a_bridge_is_told_from_what_is_not_one(monkeypatch):
    # All on 127.0.0.1, told apart by port: a Mac has no 127.0.0.2.
    monkeypatch.setattr(cli, "_KNOCK_SECONDS", 0.5)
    with socket.socket() as silent, socket.socket() as closed, closing(lamp_bridge()) as bridge:
        silent.bind(("127.0.0.1", 0))
        silent.listen()  # takes connections and says nothing: something else on that port
        closed.bind(("127.0.0.1", 0))  # never listens: the connection is refused
        assert cli._is_bridge("127.0.0.1", bridge.port)
        assert not cli._is_bridge("127.0.0.1", silent.getsockname()[1])
        assert not cli._is_bridge("127.0.0.1", closed.getsockname()[1])


def test_looking_keeps_the_addresses_where_a_bridge_answers(monkeypatch):
    asked = []

    def is_bridge(address: str, port: int) -> bool:
        asked.append((address, port))
        return address == "192.0.2.7"

    monkeypatch.setattr(cli, "_own_address", lambda: "192.0.2.42")
    monkeypatch.setattr(cli, "_neighbours", lambda own: ["192.0.2.6", "192.0.2.7", "192.0.2.8"])
    monkeypatch.setattr(cli, "_is_bridge", is_bridge)
    monkeypatch.setattr(cli, "_lamp_name", lambda address: "lamp-1a2b.local")
    assert cli._lamps_here() == [("lamp-1a2b.local", "192.0.2.7")]
    assert sorted(asked) == [(f"192.0.2.{last}", 8765) for last in (6, 7, 8)]


@pytest.mark.parametrize("says, taken", [(b"\x09lamp-1a2b\x05local\0", "lamp-1a2b.local"), (b"\x07deskbot\x05local\0", "deskbot.local")])
def test_a_lamps_name_is_what_it_answers_over_mdns(says, taken):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as lamp:
        lamp.bind(("127.0.0.1", 0))
        lamp.settimeout(5)
        asked = []

        def answer() -> None:
            query, who = lamp.recvfrom(1500)
            asked.append(query)
            lamp.sendto(query + says, who)

        answering = threading.Thread(target=answer)
        answering.start()
        assert cli._lamp_name("127.0.0.1", lamp.getsockname()[1]) == (taken or "127.0.0.1")
        answering.join()
    assert b"\x011\x010\x010\x03127\x07in-addr\x04arpa\0\0\x0c\0\1" in asked[0]
