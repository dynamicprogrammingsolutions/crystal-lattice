from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import replace

import pytest
import websockets

from agent_terminal_app import bridge_client as bridge_mod


class _JoinWebSocket:
    def __init__(self, *, error: str | None = None) -> None:
        self.sent: list[str] = []
        self.error = error

    async def send(self, value: str) -> None:
        self.sent.append(value)

    async def recv(self) -> str:
        sent = json.loads(self.sent[-1])
        return json.dumps(
            {
                "topic": sent["topic"],
                "event": "phx_reply",
                "ref": sent["ref"],
                "payload": (
                    {"status": "error", "response": {"reason": self.error}}
                    if self.error
                    else {"status": "ok", "response": {}}
                ),
            }
        )


def _config(**overrides) -> bridge_mod.BridgeConfig:
    return bridge_mod.BridgeConfig(
        bridge_url="wss://bridge.example/ws/websocket",
        server_id="server-1",
        display_name="Server",
        computer_name="host",
        location=None,
        local_http_base="http://127.0.0.1:9000",
        **overrides,
    )


def test_debug_logging_does_not_dump_websocket_join_credentials(caplog) -> None:
    caplog.set_level(logging.WARNING, logger="websockets.server")
    caplog.set_level(logging.DEBUG)
    token = "private-value-Q7R2"

    async def scenario() -> None:
        received = asyncio.get_running_loop().create_future()

        async def handler(ws):
            received.set_result(json.loads(await ws.recv()))
            await ws.wait_closed()

        async with websockets.serve(handler, "127.0.0.1", 0) as listener:
            port = next(iter(listener.sockets)).getsockname()[1]
            config = replace(
                _config(server_token=token, local_guard=False),
                bridge_url=f"ws://127.0.0.1:{port}/ws/websocket",
            )
            client = bridge_mod.BridgeClient(config, test_mode=True)
            task = asyncio.create_task(client.run())
            try:
                request = await asyncio.wait_for(received, timeout=5)
                assert request["payload"] == {"server_token": token}
            finally:
                await client.stop()
                await asyncio.wait_for(task, timeout=5)

    asyncio.run(scenario())
    # The frame logger may truncate the middle while exposing the token suffix.
    assert token[-4:] not in caplog.text


def test_pairing_code_is_displayed_without_logging_credentials(caplog, capsys) -> None:
    caplog.set_level("INFO", logger=bridge_mod.__name__)
    client = bridge_mod.BridgeClient(_config(), test_mode=False)
    client._handle_pairing_requested({"code": "987654"})
    client._handle_paired({"session_id": "private-session"})
    assert "PAIRING CODE: 987654" in capsys.readouterr().out
    assert "987654" not in caplog.text
    assert "private-session" not in caplog.text


def test_join_uses_async_account_access_token_provider() -> None:
    async def access_token() -> str:
        return "account-access-token"

    client = bridge_mod.BridgeClient(
        _config(access_token_provider=access_token),
        test_mode=True,
    )
    websocket = _JoinWebSocket()
    client._ws = websocket  # type: ignore[assignment]

    asyncio.run(client._join_channel())

    message = json.loads(websocket.sent[0])
    assert message["event"] == "phx_join"
    assert message["payload"] == {"access_token": "account-access-token"}


def test_join_uses_static_server_token_when_account_provider_is_absent() -> None:
    client = bridge_mod.BridgeClient(
        _config(server_token="static-server-token"),
        test_mode=True,
    )
    websocket = _JoinWebSocket()
    client._ws = websocket  # type: ignore[assignment]

    asyncio.run(client._join_channel())

    message = json.loads(websocket.sent[0])
    assert message["payload"] == {"server_token": "static-server-token"}


def test_join_rejection_fails_before_registration() -> None:
    client = bridge_mod.BridgeClient(_config(), test_mode=True)
    websocket = _JoinWebSocket(error="authentication_required")
    client._ws = websocket  # type: ignore[assignment]

    try:
        asyncio.run(client._join_channel())
    except RuntimeError as exc:
        assert str(exc) == "bridge_channel_join_failed:authentication_required"
    else:
        raise AssertionError("join rejection should raise")


@pytest.mark.parametrize("event", ["phx_close", "phx_error"])
def test_server_channel_close_reconnects_with_fresh_token(monkeypatch, event) -> None:
    class ChannelSocket(_JoinWebSocket):
        closed = False

        async def close(self):
            self.closed = True

        async def __aiter__(self):
            yield json.dumps({"topic": "server:elsewhere", "event": event})
            yield json.dumps({"topic": "server:server-1", "event": event})
            # The transport can stay open after Phoenix closes the channel.
            await asyncio.Future()

    first, second = ChannelSocket(), ChannelSocket()
    sockets = iter((first, second))
    access_tokens = iter(("first-token", "refreshed-token"))
    client = bridge_mod.BridgeClient(
        _config(access_token_provider=lambda: next(access_tokens), local_guard=False),
        test_mode=True,
    )

    async def scenario():
        async def connect(*args, **kwargs):
            socket = next(sockets)
            if socket is second:
                assert first.closed
                assert not client._registered
            return socket

        monkeypatch.setattr(bridge_mod.websockets, "connect", connect)
        task = asyncio.create_task(client.run())

        async def wait_for_registration():
            while len(second.sent) < 2:
                await asyncio.sleep(0.01)

        try:
            await asyncio.wait_for(wait_for_registration(), timeout=4)
            assert json.loads(first.sent[0])["payload"]["access_token"] == "first-token"
            assert (
                json.loads(second.sent[0])["payload"]["access_token"]
                == "refreshed-token"
            )
            assert json.loads(second.sent[1])["event"] == "register"
        finally:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task

    asyncio.run(scenario())


def test_repeated_rejection_renews_once_and_reports_safe_reason(monkeypatch, caplog):
    from agent_terminal_app.bridge_auth_registry import BridgeCredential

    calls, delays = [], []

    def provider(rejected):
        calls.append(rejected)
        return BridgeCredential(
            "renewed" if "original" in calls else "original", "available", 600
        )

    client = bridge_mod.BridgeClient(
        _config(credential_provider=provider), test_mode=True
    )
    client._mode = "oidc"

    class RejectedSocket(_JoinWebSocket):
        async def close(self):
            pass

    async def connect(*args, **kwargs):
        return RejectedSocket(error="invalid_token")

    async def wait(delay, _revision):
        delays.append(delay)
        if len(delays) == 10:
            await client.stop()

    monkeypatch.setattr(bridge_mod.websockets, "connect", connect)
    monkeypatch.setattr(client, "_wait_for_retry", wait)
    asyncio.run(client.run())
    assert [value for value in calls if value] == ["original"]
    assert all(
        0.8 * min(2**i, 60) <= d <= min(2**i, 60) for i, d in enumerate(delays, 1)
    )
    assert caplog.text.count("Check the bridge issuer") == 1
    assert "original" not in caplog.text


def test_stop_interrupts_retry_wait():
    client = bridge_mod.BridgeClient(_config(), test_mode=True)

    async def run():
        waiting = asyncio.create_task(client._wait_for_retry(60))
        await asyncio.sleep(0)
        await client.stop()
        await asyncio.wait_for(waiting, 0.5)

    asyncio.run(run())


@pytest.mark.parametrize(
    ("mode", "expected"),
    [("local_open", {}), ("static_server_token", {"server_token": "private-static"})],
)
def test_descriptor_selects_non_oidc_mode_without_refresh(monkeypatch, mode, expected):
    def unused(_):
        pytest.fail("A non-OIDC profile requested account credentials")

    client = bridge_mod.BridgeClient(
        _config(server_token="private-static", credential_provider=unused),
        test_mode=True,
    )

    class Socket(_JoinWebSocket):
        async def close(self):
            pass

        async def __aiter__(self):
            yield json.dumps({"event": "superseded", "payload": {}})

    socket = Socket()

    async def connect(*args, **kwargs):
        return socket

    async def descriptor():
        return mode

    monkeypatch.setattr(bridge_mod.websockets, "connect", connect)
    monkeypatch.setattr(client, "_auth_mode", descriptor)
    asyncio.run(client.run())
    assert json.loads(socket.sent[0])["payload"] == expected


def test_connected_socket_rejoins_when_login_replaces_credential(monkeypatch):
    from agent_terminal_app.bridge_auth_registry import BridgeCredential

    received = []
    client = bridge_mod.BridgeClient(
        _config(
            credential_provider=lambda _: BridgeCredential("bob", "available", 600),
            credential_revision=lambda: "new-login",
        ),
        test_mode=True,
    )

    class Socket:
        async def close(self):
            received.append("closed")

    client._ws = Socket()

    async def changed(delay, revision):
        received.append((delay, revision))

    monkeypatch.setattr(client, "_wait_for_retry", changed)
    asyncio.run(
        client._renew_while_connected(BridgeCredential("alice", "available", 600))
    )
    assert received == [(600, "new-login"), "closed"]
    assert client._credential_changed is True
