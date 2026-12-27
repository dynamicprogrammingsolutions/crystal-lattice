"""Exercise live key replacement and channel expiry on a disposable deployment."""

from __future__ import annotations

import base64
import json
from pathlib import Path
import tempfile
import time

import requests
from websockets.sync.client import connect
from websockets.sync.connection import Connection

from fixture import Fixture, authentik_browser, eventually

CLIENT = "crystal-bridge-public"


def grant(fixture: Fixture) -> dict:
    owner = json.loads((fixture.directory / "accounts/owner-login.json").read_text())
    return authentik_browser().grant(fixture.state["authUrl"], CLIENT, **owner)


def token_field(token: str, part: int, field: str):
    # Only for observing the key ID and expiry of real issuer output. The
    # bridge independently verifies the signature and claims on every join.
    return json.loads(base64.urlsafe_b64decode(token.split(".")[part] + "==="))[field]


def servers(fixture: Fixture, token: str, *, denied: bool = False) -> set[str]:
    response = requests.get(
        fixture.state["bridgeHttpUrl"] + "/bridge/v1/servers",
        headers={"X-Crystal-Bridge-Access-Token": token},
        timeout=5,
    )
    if denied:
        assert (
            response.status_code == 401
            and response.json()["error"] == "invalid_access_token"
        )
        return set()
    response.raise_for_status()
    return {entry["server_id"] for entry in response.json()["servers"]}


def check_rotation(fixture: Fixture) -> None:
    values = dict(
        line.split("=", 1)
        for line in (fixture.directory / "runtime.env").read_text().splitlines()
    )
    admin = requests.Session()
    admin.headers["Authorization"] = "Bearer " + values["AUTHENTIK_BOOTSTRAP_TOKEN"]

    def api(method: str, route: str, **kwargs):
        response = admin.request(
            method, fixture.state["authUrl"] + "/api/v3/" + route, timeout=10, **kwargs
        )
        response.raise_for_status()
        return response.json()

    (provider,) = api("GET", "providers/oauth2/", params={"client_id": CLIENT})[
        "results"
    ]
    route = f"providers/oauth2/{provider['pk']}/"
    key = api(
        "POST",
        "crypto/certificatekeypairs/generate/",
        json={"common_name": "bridge-rotation", "validity_days": 1},
    )
    previous = grant(fixture)["access_token"]
    assert fixture.state["serverId"] in servers(fixture, previous)
    try:
        api("PATCH", route, json={"signing_key": key["pk"]})
        current = grant(fixture)["access_token"]
        assert token_field(current, 0, "kid") != token_field(previous, 0, "kid")
        # Authentik publishes one signing key. An unfamiliar kid must trigger
        # discovery even though the original JWKS is still cached.
        servers(fixture, current)
        servers(fixture, previous, denied=True)
        assert time.time() < token_field(
            previous, 1, "exp"
        ), "Original token expired before retirement check"
        servers(fixture, current)
    finally:
        api("PATCH", route, json={"signing_key": provider["signing_key"]})
    restored = grant(fixture)["access_token"]
    assert token_field(restored, 0, "kid") == token_field(previous, 0, "kid")
    servers(fixture, restored)
    servers(fixture, current, denied=True)
    assert time.time() < token_field(current, 1, "exp")
    print("Signing key replacement, retirement and rollback passed", flush=True)


def request(
    ws: Connection, topic: str, event: str, payload: dict, *, denied: bool = False
) -> dict:
    ws.send(json.dumps(dict(topic=topic, event=event, payload=payload, ref=event)))
    message = json.loads(ws.recv(timeout=5))
    assert (
        message["topic"] == topic
        and message["event"] == "phx_reply"
        and message["ref"] == event
    )
    reply = message["payload"]
    assert reply["status"] == ("error" if denied else "ok")
    return reply["response"]


def check_logs(fixture: Fixture, *grants: dict) -> None:
    logs = fixture.run(fixture.compose("logs", "--no-color"), private=True)
    if not logs or "JOINED server:" not in logs or "REFUSED JOIN app:" not in logs:
        raise AssertionError(
            "Missing successful or refused bridge join in deployment logs"
        )
    # Preserve the reason for denial while removing the submitted token.
    warnings = [
        line for line in logs.splitlines() if "Refresh token does not exist" in line
    ]
    if not warnings or not all("[FILTERED]" in line for line in warnings):
        raise AssertionError("Expected a redacted Authentik refresh denial")
    logs += (fixture.directory / "server.log").read_text()
    logs += (fixture.directory / "device-login.log").read_text()
    for grant in grants:
        for field in ("access_token", "refresh_token"):
            if grant[field] in logs:
                raise AssertionError(f"Deployment or client logs exposed {field}")


def check_expiry(fixture: Fixture) -> None:
    discovery = requests.get(
        fixture.state["issuer"] + ".well-known/openid-configuration", timeout=5
    ).json()
    issued = grant(fixture)
    access = issued["access_token"]
    expiry = token_field(access, 1, "exp")
    url = fixture.state["bridgeUrl"]
    server_id = "expiry-check"
    with connect(url + "?type=server") as server, connect(url + "?type=app") as app:
        channels = [(server, "server:" + server_id), (app, "app:expiry-check")]
        for ws, topic in channels:
            request(ws, topic, "phx_join", {"access_token": access})
        request(
            server,
            channels[0][1],
            "register",
            dict(server_id=server_id, display_name="Expiry", computer_name="fixture"),
        )
        visible = request(app, channels[1][1], "list_servers", {})["servers"]
        assert any(entry["server_id"] == server_id for entry in visible)
        refresh = dict(
            client_id=CLIENT,
            refresh_token=issued["refresh_token"],
            grant_type="refresh_token",
        )
        requests.post(
            discovery["revocation_endpoint"],
            data=dict(
                client_id=CLIENT,
                token=issued["refresh_token"],
                token_type_hint="refresh_token",
            ),
            timeout=5,
        ).raise_for_status()
        denied = requests.post(discovery["token_endpoint"], data=refresh, timeout=5)
        assert (
            denied.status_code in (400, 401, 403)
            and denied.json()["error"] == "invalid_grant"
        )
        assert server_id in servers(fixture, access)
        assert expiry - time.time() > 5
        for ws, topic in channels:
            closed = json.loads(ws.recv(timeout=max(0, expiry + 2 - time.time())))
            assert closed["topic"] == topic and closed["event"] == "phx_close"
            assert expiry - 1 <= time.time() <= expiry + 2
        for ws, topic in channels:
            reply = request(
                ws, topic, "phx_join", {"access_token": access}, denied=True
            )
            assert reply["reason"] == "invalid_token"
        servers(fixture, access, denied=True)

        # While both sockets are still connected, a separate authorized caller
        # must see the healthy Python server but no expired registration.
        def cleaned_up():
            active = servers(fixture, fixture.credential()["access_token"])
            return server_id not in active and fixture.state["serverId"] in active

        eventually(cleaned_up, timeout=10)
    check_logs(fixture, issued, fixture.credential())
    print(
        "Refresh denied, both channels closed on expiry and stale rejoin rejected",
        flush=True,
    )


def main() -> None:
    with tempfile.TemporaryDirectory() as root:
        fixture = Fixture(Path(root) / "authorization")
        try:
            fixture.start()
            check_rotation(fixture)
            check_expiry(fixture)
        finally:
            fixture.stop()


if __name__ == "__main__":
    main()
