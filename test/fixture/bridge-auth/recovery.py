"""Exercise two live servers sharing a grant against the disposable deployment."""

import json
import shutil
import time

import requests

from fixture import Fixture, ROOT, eventually, free_port


def counts(fixture):
    def logs(service):
        return fixture.run(
            fixture.compose("logs", "--no-color", "--no-log-prefix", service),
            private=True,
        ).splitlines()

    token_requests = 0
    for line in logs("authentik-server"):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if (
            entry.get("event") == "/application/o/token/"
            and entry.get("method") == "POST"
        ):
            token_requests += 1
    bridge = logs("bridge")
    joins = {
        server: sum(
            any(
                prefix + "server:" + server + " " in line
                for prefix in ("JOINED ", "REFUSED JOIN ")
            )
            for line in bridge
        )
        for server in (fixture.state["serverId"], "renewal-peer")
    }
    return token_requests, joins


def proxy(fixture, server):
    base = fixture.state["bridgeHttpUrl"]
    headers = fixture.headers()
    listed = requests.get(base + "/bridge/v1/servers", headers=headers, timeout=5)
    if not listed.ok or not any(
        s["server_id"] == server for s in listed.json()["servers"]
    ):
        return False
    pairing = requests.post(
        base + "/bridge/v1/servers/authorize",
        headers=headers,
        json={"client_id": "renewal-check", "server_id": server},
        timeout=5,
    )
    if not pairing.ok:
        return False
    headers["X-Crystal-Bridge-Token"] = pairing.json()["pairing_token"]
    return requests.get(
        base + "/bridge/v1/proxy/api/hello", headers=headers, timeout=5
    ).ok


def check_recovery(fixture):
    peer = Fixture(fixture.directory / "peer")
    workspace = peer.directory / "workspace/.crystal"
    workspace.mkdir(parents=True, mode=0o700, exist_ok=True)
    shutil.copyfile(
        fixture.directory / "workspace/.crystal/config.json", workspace / "config.json"
    )
    port = free_port()
    peer.state = {
        **fixture.state,
        "serverId": "renewal-peer",
        "port": port,
        "baseUrl": f"http://127.0.0.1:{port}",
    }
    peer.state.pop("backendPid", None)
    peer.write()
    try:
        peer.start_backend()
        peer.assert_registered()
        offsets = {
            current.directory: (current.directory / "server.log").stat().st_size
            for current in (fixture, peer)
        }

        def new_messages(current):
            with (current.directory / "server.log").open("rb") as stream:
                stream.seek(offsets[current.directory])
                return stream.read().decode().splitlines()

        baseline, joins = counts(fixture)
        assert baseline and all(joins.values()), (
            "Missing receiver-side request or channel-join evidence"
        )
        for cycle in (1, 2):
            eventually(
                lambda: all(
                    n >= joins[s] + cycle for s, n in counts(fixture)[1].items()
                ),
                timeout=80,
            )
            for server in joins:
                eventually(lambda: proxy(fixture, server), timeout=15)
        rotated, _ = counts(fixture)
        assert 2 <= rotated - baseline <= 3, (
            "Servers did not share renewal across two expirations"
        )

        grant = fixture.credential()
        discovery = requests.get(
            fixture.state["issuer"] + ".well-known/openid-configuration", timeout=5
        ).json()
        response = requests.post(
            discovery["revocation_endpoint"],
            data={
                "token": grant["refresh_token"],
                "token_type_hint": "refresh_token",
                "client_id": grant["client_id"],
            },
            timeout=10,
        )
        response.raise_for_status()
        eventually(lambda: fixture.credential().get("refresh_denied"), timeout=45)
        for current in (fixture, peer):
            eventually(
                lambda: "Bridge sign-in required" in "\n".join(new_messages(current)),
                timeout=45,
            )
        time.sleep(fixture.state["accessTokenSeconds"] + 2)
        stopped = counts(fixture)
        for _ in range(10):
            for current in (fixture, peer):
                assert current.status()["state"] == "expired"
            time.sleep(1)
        assert counts(fixture) == stopped, (
            "An unchanged denied grant caused network requests"
        )
        fixture.env.update(
            BRIDGE_E2E_URL=fixture.state["bridgeUrl"],
            BRIDGE_HOSTED_AUTH_DIR=str(fixture.directory),
            AUTHENTIK_E2E_URL=fixture.state["authUrl"],
        )
        fixture.run(
            [
                fixture.state["python"],
                str(ROOT / "bridge-elixir/deploy/tests/authentik_browser.py"),
                "terminal",
                "--reuse-workspace",
            ]
        )
        for current in (fixture, peer):
            eventually(lambda: proxy(fixture, current.state["serverId"]), timeout=15)
            messages = new_messages(current)
            assert (
                sum(
                    line.startswith("[bridge] Bridge sign-in required")
                    for line in messages
                )
                == 1
            )
            assert any(
                line.startswith("[bridge] Bridge reconnected") for line in messages
            )
        print(
            f"Two servers survived two channel expirations with {rotated - baseline} token requests. "
            "Revoked login generated zero further token requests or joins during status polling. "
            "Both proxied /api/hello after CLI sign-in."
        )
    finally:
        peer.stop_backend()


def add_request_meter(fixture, config, auth_port, bridge_port):
    """Keep the receiving edge available when either upstream is stopped."""
    identity = config["services"]["authentik-server"]
    bridge = config["services"]["bridge"]
    upstream_auth, upstream_bridge = free_port(), free_port()
    nginx = fixture.directory / "request-meter.conf"
    nginx.write_text(
        'log_format counted "$server_port $uri $status";\n'
        + "\n".join(
            f"""server {{
          listen {public};
          access_log /dev/stdout counted;
          location / {{
            proxy_pass http://127.0.0.1:{internal};
            proxy_http_version 1.1;
            proxy_set_header Host $http_host;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $http_connection;
            proxy_buffering off;
          }}
        }}"""
            for public, internal in (
                (auth_port, upstream_auth),
                (bridge_port, upstream_bridge),
            )
        )
    )
    config["services"]["identity-edge"] = {
        "image": "nginx:1.27-alpine",
        "ports": identity.pop("ports"),
        "volumes": [
            {
                "type": "bind",
                "source": str(nginx),
                "target": "/etc/nginx/conf.d/default.conf",
                "read_only": True,
            }
        ],
    }
    identity.pop("networks", None)
    identity["network_mode"] = bridge["network_mode"] = "service:identity-edge"
    identity["environment"]["AUTHENTIK_LISTEN__HTTP"] = f"0.0.0.0:{upstream_auth}"
    bridge["environment"]["PORT"] = str(upstream_bridge)
    bridge["healthcheck"]["test"] = [
        "CMD-SHELL",
        f"wget -qO- http://127.0.0.1:{upstream_bridge}/health >/dev/null",
    ]


def check_outages(fixture):
    evidence = {}
    for service, path in [
        ("bridge", "/ws/websocket"),
        ("authentik-server", "/application/o/token/"),
    ]:

        def failures():
            return sum(
                row["path"] == path and row["status"] == 502
                for row in fixture.accesses()
            )

        original = failures()
        fixture.run(fixture.compose("stop", service))
        try:
            eventually(lambda: failures() > original, timeout=50)
            before = failures()
            start = time.monotonic()
            while time.monotonic() - start < 19:
                # This public action also calls the production token provider.
                fixture.status()
                time.sleep(0.5)
            count = failures() - before
            assert 1 <= count <= 4, f"{count} repeated {service} requests in 19 seconds"
            evidence[service] = count
        finally:
            fixture.run(fixture.compose("start", service))
        eventually(lambda: proxy(fixture, fixture.state["serverId"]), timeout=95)
    print(
        f"Additional retries observed at the edge per 19-second outage window: {evidence}. Proxy recovered after each outage."
    )
