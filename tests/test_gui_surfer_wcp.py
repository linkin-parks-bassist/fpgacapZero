# SPDX-License-Identifier: Apache-2.0
# Copyright (c) 2026 Leonardo Capossio - bard0 design - <hello@bard0.com>

import json
import socket
from contextlib import ExitStack

import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")

from fcapz.gui.surfer_wcp import SurferWcpBridge

pytestmark = pytest.mark.gui


def _receive(qtbot, peer):
    data = bytearray()

    def complete():
        try:
            chunk = peer.recv(4096)
        except BlockingIOError:
            return False
        assert chunk
        data.extend(chunk)
        return b"\0" in data

    qtbot.waitUntil(complete, timeout=3000)
    return json.loads(data.split(b"\0", 1)[0])


@pytest.mark.parametrize("disconnect", [False, True], ids=["replacement", "reconnect"])
def test_queued_commands_stay_with_their_surfer_connection(qtbot, disconnect):
    bridge = SurferWcpBridge()
    with ExitStack() as stack:
        stack.callback(bridge.shutdown)
        port = bridge.prepare_listener()
        assert port is not None

        def connect():
            peer = stack.enter_context(socket.create_connection(("127.0.0.1", port), timeout=2))
            peer.setblocking(False)
            assert _receive(qtbot, peer)["type"] == "greeting"
            return peer

        first = connect()
        assert bridge.send_reload()
        assert bridge.send_clear()
        assert _receive(qtbot, first)["command"] == "reload"
        # The clear is waiting behind the bridge's inter-command delay.
        if disconnect:
            first.close()
            qtbot.waitUntil(lambda: not bridge.can_reload())
        second = connect()
        assert bridge.send_set_viewport_to(1234)
        assert _receive(qtbot, second) == {
            "type": "command", "command": "set_viewport_to", "timestamp": 1234,
        }
