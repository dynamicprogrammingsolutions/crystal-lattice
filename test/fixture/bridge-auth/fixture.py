"""Disposable real Authentik/bridge/CLI fixture shared by native login tests."""

from __future__ import annotations

import argparse
from contextlib import contextmanager
import importlib.util
import json
import os
import re
from pathlib import Path
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time

import requests

ROOT = Path(__file__).resolve().parents[3]
PROFILE = ROOT / "bridge-elixir/deploy/authentik"


def authentik_browser():
    spec = importlib.util.spec_from_file_location(
        "authentik_browser_fixture",
        ROOT / "bridge-elixir/deploy/tests/authentik_browser.py",
    )
    assert spec is not None and spec.loader is not None
    browser = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(browser)
    return browser


def save(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2))
    path.chmod(0o600)


def eventually(check, timeout=180):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            result = check()
            if result:
                return result
        except requests.RequestException:
            pass
        time.sleep(0.5)
    raise RuntimeError("Fixture readiness condition timed out")


def free_port():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


class Fixture:
    def __init__(self, directory: Path, tls: bool = False):
        self.directory = directory.resolve()
        self.record = self.directory / "fixture.json"
        self.env = {
            **os.environ,
            "BUILTIN_PLUGINS": str(ROOT / "plugins"),
            "PYTHONUNBUFFERED": "1",
        }
        self.env["PYTHONPATH"] = os.pathsep.join(
            (str(ROOT / "core/python"), str(ROOT / "application/python"))
        )
        self.state = json.loads(self.record.read_text()) if self.record.exists() else {}
        self.tls = tls
        if self.state.get("caBundle"):
            self.env["REQUESTS_CA_BUNDLE"] = self.state["caBundle"]

    def compose(self, *args):
        return [
            "docker",
            "compose",
            "-p",
            self.state["project"],
            "-f",
            str(self.directory / "compose.json"),
            *args,
        ]

    def run(self, args, *, private=False):
        output = self.directory / "fixture.log"
        with output.open("a") as log:
            result = subprocess.run(
                args,
                cwd=ROOT,
                env=self.env,
                stdout=subprocess.PIPE if private else log,
                stderr=log,
                text=True,
                timeout=600,
            )
        if result.returncode:
            raise RuntimeError(f"{Path(args[0]).name} failed; see private fixture.log")
        return result.stdout if private else None

    def write(self):
        save(self.record, self.state)

    def start(self, *, metered=False):
        if self.state:
            raise RuntimeError("Use a new fixture directory")
        self.directory.mkdir(mode=0o700, parents=True)
        auth_port, bridge_port, backend_port = free_port(), free_port(), free_port()
        base = (
            f"https://127.0.0.1:{free_port()}"
            if self.tls
            else f"http://127.0.0.1:{auth_port}"
        )
        issuer = base + "/application/o/crystal-bridge/"
        self.state = {
            "project": "cl-bridge-session-" + secrets.token_hex(5),
            "authUrl": base,
            "issuer": issuer,
            "bridgeUrl": f"ws://127.0.0.1:{bridge_port}/ws/websocket",
            "bridgeHttpUrl": f"http://127.0.0.1:{bridge_port}",
            "baseUrl": f"http://127.0.0.1:{backend_port}",
            "port": backend_port,
            "serverId": "bridge-session-server",
            "credential": str(self.directory / "terminal-credential.json"),
            "accessTokenSeconds": 30,
            "python": sys.executable,
            "root": str(ROOT),
        }
        self.write()
        values = {
            "AUTHENTIK_SECRET_KEY": secrets.token_hex(40),
            "PG_PASS": secrets.token_hex(24),
            "AUTHENTIK_BOOTSTRAP_PASSWORD": secrets.token_urlsafe(24),
            "AUTHENTIK_BOOTSTRAP_TOKEN": secrets.token_hex(32),
            "BRIDGE_TOKEN_SECRET": secrets.token_hex(32),
            "BRIDGE_OIDC_ISSUER": issuer,
            "BRIDGE_OIDC_CLIENT_ID": "crystal-bridge-public",
            "BRIDGE_OIDC_AUDIENCE": "crystal-bridge-public",
        }
        runtime = self.directory / "runtime.env"
        runtime.write_text("\n".join(f"{key}={value}" for key, value in values.items()))
        runtime.chmod(0o600)
        config = json.loads(
            self.run(
                [
                    "docker",
                    "compose",
                    "--env-file",
                    str(runtime),
                    "-f",
                    str(PROFILE / "compose.yml"),
                    "config",
                    "--format",
                    "json",
                ],
                private=True,
            )
        )
        config["name"] = self.state["project"]
        for definitions in ("volumes", "networks"):
            for resource in config.get(definitions, {}).values():
                if not resource.get("external"):
                    resource.pop("name", None)
        identity = config["services"]["authentik-server"]
        identity["environment"]["AUTHENTIK_LISTEN__HTTP"] = f"0.0.0.0:{auth_port}"
        identity["ports"] = [
            {"host_ip": "127.0.0.1", "target": port, "published": str(port)}
            for port in (auth_port, bridge_port)
        ]
        bridge = config["services"]["bridge"]
        bridge.pop("ports", None)
        bridge.pop("networks", None)
        bridge["network_mode"] = "service:authentik-server"
        bridge["environment"].update(
            PORT=str(bridge_port), BRIDGE_OIDC_CLOCK_SKEW_SECONDS="0"
        )
        bridge["healthcheck"]["test"] = [
            "CMD-SHELL",
            f"wget -qO- http://127.0.0.1:{bridge_port}/health >/dev/null",
        ]
        # The worker reconciles managed fields from its blueprint. Keep the
        # disposable short-token setting in that same supported config source.
        blueprints = self.directory / "blueprints"
        shutil.copytree(PROFILE / "blueprints", blueprints)
        blueprint = blueprints / "crystal-bridge.yaml"
        text = blueprint.read_text()
        assert "access_token_validity: minutes=10" in text
        blueprint.write_text(
            text.replace(
                "access_token_validity: minutes=10",
                "access_token_validity: seconds=30",
                1,
            )
        )
        for service in ("authentik-server", "authentik-worker"):
            for mount in config["services"][service]["volumes"]:
                if mount["type"] == "bind" and mount["target"] == "/blueprints/custom":
                    mount["source"] = str(blueprints)
                if mount["type"] == "bind" and mount["target"] in (
                    "/data",
                    "/templates",
                    "/certs",
                ):
                    destination = self.directory / mount["target"].lstrip("/")
                    destination.mkdir(mode=0o777, exist_ok=True)
                    destination.chmod(0o777)
                    mount["source"] = str(destination)
        if self.tls:
            import tls

            tls.configure(self, config, auth_port, bridge_port, free_port)
        if metered:
            from recovery import add_request_meter

            add_request_meter(self, config, auth_port, bridge_port)
        save(self.directory / "compose.json", config)
        self.run(self.compose("up", "-d", "--build", "--wait", "--wait-timeout", "360"))
        eventually(
            lambda: requests.get(
                issuer + ".well-known/openid-configuration",
                timeout=5,
                verify=self.state.get("caBundle") or True,
            ).ok,
            timeout=360,
        )

        # The login/Brand blueprint is reconciled separately from the issuer.
        def login_ready():
            response = requests.get(
                base + "/api/v3/core/brands/current/",
                timeout=5,
                verify=self.state.get("caBundle") or True,
            )
            response.raise_for_status()
            return (
                response.json().get("flow_user_switch")
                == "crystal-bridge-authentication"
            )

        eventually(login_ready, timeout=360)
        api = requests.Session()
        api.verify = self.state.get("caBundle") or True
        api.headers["Authorization"] = "Bearer " + values["AUTHENTIK_BOOTSTRAP_TOKEN"]

        def admin(method, route, **kwargs):
            response = api.request(
                method, base + "/api/v3/" + route, timeout=30, **kwargs
            )
            response.raise_for_status()
            return response.json() if response.content else None

        provider = admin(
            "GET", "providers/oauth2/", params={"client_id": "crystal-bridge-public"}
        )["results"][0]
        assert provider["access_token_validity"] == "seconds=30"
        group = admin("GET", "core/groups/", params={"name": "bridge-users"})[
            "results"
        ][0]
        account = {"username": "session-owner", "password": secrets.token_urlsafe(24)}
        user = admin(
            "POST",
            "core/users/",
            json={
                "username": account["username"],
                "name": "Session owner",
                "is_active": True,
                "groups": [group["pk"]],
            },
        )
        admin(
            "POST",
            f"core/users/{user['pk']}/set_password/",
            json={"password": account["password"]},
        )
        accounts = self.directory / "accounts"
        accounts.mkdir(mode=0o700)
        save(accounts / "owner-login.json", account)
        browser = authentik_browser()
        with environment(
            {
                "BRIDGE_E2E_URL": self.state["bridgeUrl"],
                "BUILTIN_PLUGINS": self.env["BUILTIN_PLUGINS"],
                "PYTHONPATH": self.env["PYTHONPATH"],
                **(
                    {
                        "REQUESTS_CA_BUNDLE": self.state["caBundle"],
                        "AUTHENTIK_E2E_TRUSTED_SPKI": self.state["trustedSpki"],
                    }
                    if self.tls
                    else {}
                ),
            }
        ):
            browser.terminal_login(ROOT, self.directory, base)
            if self.tls:
                tls.start_secondary(self, browser, admin, group, environment)
        self.start_backend()
        self.assert_registered()

    def start_backend(self):
        workspace = self.directory / "workspace"
        config_path = workspace / ".crystal/config.json"
        config = json.loads(config_path.read_text())
        config["agents"] = {
            "default": {"provider": "deterministic_stream", "model": "fixture"}
        }
        config["plugins"] = [
            "plugins.deterministic_stream_provider.DeterministicStreamProvider",
            "path:${env:BUILTIN_PLUGINS}/bridge-auth-app",
        ]
        config_path.write_text(json.dumps(config))
        log_path = self.directory / "server.log"
        with log_path.open("a") as log:
            process = subprocess.Popen(
                [
                    sys.executable,
                    "-m",
                    "agent_terminal_app",
                    "--config-local",
                    "--server",
                    "--no-tty",
                    "--enable-bridge",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(self.state["port"]),
                    "--bridge-server-id",
                    self.state["serverId"],
                ],
                cwd=workspace,
                env=self.env,
                stdout=log,
                stderr=log,
                start_new_session=True,
            )
        self.state["backendPid"] = process.pid
        self.write()
        eventually(
            lambda: requests.get(self.state["baseUrl"] + "/api/hello", timeout=3).ok
        )

    def stop_backend(self):
        pid = self.state.get("backendPid")
        if pid:
            try:
                command = subprocess.check_output(
                    ["ps", "-o", "command=", "-p", str(pid)], text=True
                )
                if (
                    f"--port {self.state['port']}" not in command
                    or f"--bridge-server-id {self.state['serverId']}" not in command
                ):
                    raise RuntimeError("The recorded fixture process has changed")
                os.killpg(pid, signal.SIGTERM)
                eventually(lambda: not running(pid), timeout=30)
            except (ProcessLookupError, subprocess.CalledProcessError):
                pass
            self.state.pop("backendPid", None)
            self.write()

    def credential(self):
        return json.loads(Path(self.state["credential"]).read_text())

    def headers(self):
        return {"X-Crystal-Bridge-Access-Token": self.credential()["access_token"]}

    def assert_registered(self):
        def available():
            response = requests.get(
                self.state["bridgeHttpUrl"] + "/bridge/v1/servers",
                headers=self.headers(),
                timeout=5,
            )
            return response.ok and any(
                server["server_id"] == self.state["serverId"]
                for server in response.json()["servers"]
            )

        eventually(available, timeout=60)

    def status(self):
        response = requests.post(
            self.state["baseUrl"] + "/actions",
            json={
                "plugin": "bridge_auth",
                "action_id": "check_status",
                "inputs": {},
            },
            timeout=30,
        )
        response.raise_for_status()
        body = response.json()
        if body.get("status") != "ok":
            raise RuntimeError("Status action failed")
        return body["result"]["auth_status"]

    def accesses(self):
        output = self.run(
            self.compose("logs", "--no-log-prefix", "--no-color", "identity-edge"),
            private=True,
        )
        return [
            {"port": int(match[1]), "path": match[2], "status": int(match[3])}
            for line in output.splitlines()
            if (match := re.fullmatch(r"(\d+) (/\S*) (\d{3})", line))
        ]

    def expire_offline(self):
        self.run(self.compose("stop", "bridge"))
        self.wait_for_expiry()

    def expire_provider(self):
        self.run(self.compose("stop", "authentik-server"))
        self.wait_for_expiry()

    def wait_for_expiry(self):
        credential = self.credential()
        from datetime import datetime

        expiry = datetime.fromisoformat(
            credential["expires_at"].replace("Z", "+00:00")
        ).timestamp()
        while time.time() <= expiry + 1:
            time.sleep(min(0.5, max(0.05, expiry + 1 - time.time())))
        self.state["previousObtainedAt"] = credential["obtained_at"]
        self.write()

    def recover(self):
        self.run(self.compose("start", "bridge"))
        self.assert_registered()
        if self.credential()["obtained_at"] == self.state.get("previousObtainedAt"):
            raise RuntimeError("Saved credential was not refreshed")

    def recover_provider(self):
        self.run(self.compose("start", "authentik-server"))
        eventually(
            lambda: requests.get(
                self.state["issuer"] + ".well-known/openid-configuration", timeout=5
            ).ok
        )
        self.run(self.compose("restart", "bridge"))
        self.assert_registered()

    def restart(self):
        self.stop_backend()
        self.start_backend()
        self.assert_registered()

    def wait_for_sign_in_required(self):
        def sign_in_required():
            response = requests.get(
                self.state["baseUrl"] + "/application/notifications", timeout=5
            )
            response.raise_for_status()
            return any(
                item["key"] == "bridge_auth:server_login"
                and item["title"] == "Bridge sign-in required"
                for item in response.json()["notifications"]
            )

        eventually(sign_in_required, timeout=65)

    def lose_server_grant(self):
        from datetime import datetime, timedelta, timezone

        credential = self.credential()
        discovery = requests.get(
            self.state["issuer"] + ".well-known/openid-configuration", timeout=10
        ).json()
        requests.post(
            discovery["revocation_endpoint"],
            data={
                "client_id": credential["client_id"],
                "token": credential["refresh_token"],
                "token_type_hint": "refresh_token",
            },
            timeout=10,
        ).raise_for_status()
        credential["expires_at"] = (
            datetime.now(timezone.utc) - timedelta(seconds=1)
        ).isoformat()
        save(Path(self.state["credential"]), credential)
        eventually(lambda: self.status()["state"] == "expired", timeout=45)
        self.wait_for_sign_in_required()

    def revoke_mobile_grants(self):
        values = dict(
            line.split("=", 1)
            for line in (self.directory / "runtime.env").read_text().splitlines()
            if "=" in line
        )
        admin = requests.Session()
        admin.verify = self.state.get("caBundle") or True
        admin.headers["Authorization"] = "Bearer " + values["AUTHENTIK_BOOTSTRAP_TOKEN"]
        base = self.state["authUrl"] + "/api/v3/"
        owner = json.loads((self.directory / "accounts/owner-login.json").read_text())[
            "username"
        ]
        response = admin.get(
            base + "core/users/", params={"username": owner}, timeout=20
        )
        response.raise_for_status()
        user = response.json()["results"][0]["pk"]
        grants = []
        page = 1
        while True:
            response = admin.get(
                base + "oauth2/refresh_tokens/",
                params={"user": user, "page_size": 100, "page": page},
                timeout=20,
            )
            response.raise_for_status()
            payload = response.json()
            grants.extend(
                grant
                for grant in payload["results"]
                if grant.get("user", {}).get("pk") == user
            )
            if not payload.get("pagination", {}).get("next"):
                break
            page += 1
        assert grants, "The fixture owner must have a refresh grant to revoke"
        for grant in grants:
            response = admin.delete(
                base + f"oauth2/refresh_tokens/{grant['pk']}/", timeout=20
            )
            if response.status_code != 404:
                response.raise_for_status()
        # Restore the server using its normal CLI flow; the phone keeps its rejected grant.
        with environment(
            {
                "BRIDGE_E2E_URL": self.state["bridgeUrl"],
                "BUILTIN_PLUGINS": self.env["BUILTIN_PLUGINS"],
                "PYTHONPATH": self.env["PYTHONPATH"],
                "REQUESTS_CA_BUNDLE": self.state["caBundle"],
                "AUTHENTIK_E2E_TRUSTED_SPKI": self.state["trustedSpki"],
            }
        ):
            authentik_browser().terminal_login(
                ROOT, self.directory, self.state["authUrl"], reuse_workspace=True
            )
        self.assert_registered()

    def check_login_policy(self):
        from browser_login import check_login_policy

        values = (
            {
                "REQUESTS_CA_BUNDLE": self.state["caBundle"],
                "AUTHENTIK_E2E_TRUSTED_SPKI": self.state["trustedSpki"],
            }
            if self.state.get("caBundle")
            else {}
        )
        with environment(values):
            check_login_policy(self)

    def check_browser_login(self):
        from browser_login import check_browser_login

        check_browser_login(self)

    def check_recovery(self):
        from recovery import check_recovery

        check_recovery(self)

    def check_outages(self):
        from recovery import check_outages

        check_outages(self)

    def stop(self):
        if (self.directory / "peer/fixture.json").exists():
            type(self)(self.directory / "peer").stop_backend()
        if (self.directory / "secondary/fixture.json").exists():
            type(self)(self.directory / "secondary").stop_backend()
        self.stop_backend()
        if (self.directory / "compose.json").exists():
            self.run(self.compose("down", "--volumes", "--rmi", "local"))


def running(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    stat = subprocess.check_output(
        ["ps", "-o", "stat=", "-p", str(pid)], text=True
    ).strip()
    return bool(stat) and not stat.startswith("Z")


@contextmanager
def environment(values):
    previous = {key: os.environ.get(key) for key in values}
    os.environ.update(values)
    try:
        yield
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action",
        choices=(
            "start",
            "expire-offline",
            "recover",
            "expire-provider",
            "recover-provider",
            "restart",
            "status",
            "accesses",
            "check-recovery",
            "check-browser-login",
            "check-login-policy",
            "lose-server-grant",
            "revoke-mobile-grants",
            "wait-for-sign-in-required",
            "wait-for-registration",
            "check-outages",
            "stop",
        ),
    )
    parser.add_argument("--directory", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--tls", action="store_true")
    mode.add_argument("--metered", action="store_true")
    args = parser.parse_args()
    fixture = Fixture(args.directory, tls=args.tls)
    try:
        if args.action == "start":
            fixture.start(metered=args.metered)
            print("Fixture start completed.")
        elif args.action == "wait-for-registration":
            fixture.assert_registered()
        elif args.action in ("status", "accesses"):
            print(json.dumps(getattr(fixture, args.action)()))
        else:
            getattr(fixture, args.action.replace("-", "_"))()
            print("Fixture " + args.action + " completed.")
    except BaseException:
        if args.action == "start" and fixture.state:
            fixture.stop()
        raise


if __name__ == "__main__":
    main()
