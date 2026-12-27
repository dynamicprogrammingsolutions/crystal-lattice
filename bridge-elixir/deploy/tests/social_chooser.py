"""Verify source visibility on an isolated Authentik, without provider credentials."""

import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import tempfile
import time

import requests

from authentik_browser import admin_login, page_session

PROFILE = Path(__file__).resolve().parents[1] / "authentik"


def verify_chooser(base: str, password: str, token: str, select_sources) -> None:
    def api(method: str, path: str, **kwargs):
        response = requests.request(
            method,
            f"{base}/api/v3/{path}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=15,
            **kwargs,
        )
        response.raise_for_status()
        return response.json()

    deadline = time.monotonic() + 360
    retry_at = 0
    while time.monotonic() < deadline:
        try:
            if time.monotonic() >= retry_at:
                for row in api("GET", "managed/blueprints/?page_size=100")["results"]:
                    if (
                        row["path"]
                        in (
                            "custom/crystal-bridge.yaml",
                            "custom/crystal-lattice-login.yaml",
                            "bridge-social/sources.yaml",
                        )
                        and row["status"] == "error"
                    ):
                        requests.post(
                            f"{base}/api/v3/managed/blueprints/{row['pk']}/apply/",
                            headers={"Authorization": f"Bearer {token}"},
                            timeout=15,
                        ).raise_for_status()
                retry_at = time.monotonic() + 15
            if (
                api("GET", "core/brands/current/")["flow_user_switch"]
                == "crystal-bridge-authentication"
            ):
                sources = [
                    api("GET", f"sources/oauth/crystal-bridge-{name}/")
                    for name in ("apple", "google")
                ]
                break
        except (requests.RequestException, KeyError):
            pass
        time.sleep(2)
    else:
        raise RuntimeError("The disposable issuer did not publish both sources")
    assert all(
        s["enabled"] and s["user_matching_mode"] == "identifier" for s in sources
    )
    (stage,) = api(
        "GET", "stages/identification/?name=default-authentication-identification"
    )["results"]
    selected = set(stage["sources"]) | {s["pk"] for s in sources}
    for _ in range(2):
        select_sources()
        updated = api("GET", f"stages/identification/{stage['pk']}/")
        assert set(updated["sources"]) == selected and updated["show_source_labels"]
    for flow in ("crystal-bridge-authentication", "default-authentication-flow"):
        with page_session(base, "social chooser") as page:
            page.goto(f"{base}/if/flow/{flow}/")
            for provider in ("Apple", "Google"):
                page.get_by_role(
                    "button", name=f"Continue with {provider}", exact=True
                ).wait_for(state="visible")
            page.locator("ak-stage-identification input[name=uidField]").wait_for()
    admin_login(base, password)


def main() -> None:
    # Render a private Compose project from the shipping profile, with only
    # loopback ports. Do not mount the checkout's data or any operator files.
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        for path in ("branding", "blueprints"):
            (directory / path).mkdir()
        for asset in ("icon.svg", "wordmark-dark.svg", "wordmark-light.svg"):
            shutil.copyfile(
                PROFILE / "branding" / asset, directory / "branding" / asset
            )
        for name in (
            "crystal-lattice-login.yaml",
            "crystal-bridge.yaml",
            "social-sources.yaml.example",
        ):
            dest = directory / "blueprints" / name
            shutil.copyfile(PROFILE / "blueprints" / name, dest)
            dest.chmod(0o644)
        for name in ("compose.yml", "user_settings.py"):
            shutil.copyfile(PROFILE / name, directory / name)
        for path in ("authentik-data", "custom-templates", "certs"):
            (directory / path).mkdir()
            (directory / path).chmod(0o777)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        password, token = secrets.token_urlsafe(24), secrets.token_hex(32)
        settings = dict(
            AUTHENTIK_SECRET_KEY=secrets.token_hex(40),
            PG_PASS=secrets.token_hex(32),
            AUTHENTIK_BOOTSTRAP_PASSWORD=password,
            AUTHENTIK_BOOTSTRAP_TOKEN=token,
            BRIDGE_TOKEN_SECRET=secrets.token_hex(32),
            BRIDGE_OIDC_ISSUER=base + "/application/o/crystal-bridge/",
            BRIDGE_OIDC_CLIENT_ID="crystal-bridge-public",
            BRIDGE_OIDC_AUDIENCE="crystal-bridge-public",
            COMPOSE_PORT_HTTP=f"127.0.0.1:{port}",
            COMPOSE_PORT_HTTPS="127.0.0.1:0",
        )
        # Never pass actual provider credentials to this fixture.
        keys = (
            "GOOGLE_CLIENT_ID",
            "GOOGLE_CLIENT_SECRET",
            "APPLE_SERVICES_ID",
            "APPLE_TEAM_ID",
            "APPLE_KEY_ID",
            "APPLE_PRIVATE_KEY",
        )
        settings.update({f"BRIDGE_{k}": "dummy-fixture-value" for k in keys})
        shutil.copyfile(PROFILE / "social.yml", directory / "social.yml")
        compose = [
            "docker",
            "compose",
            "-p",
            "chooser" + secrets.token_hex(5),
            "-f",
            "compose.yml",
            "-f",
            "social.yml",
        ]

        def run(*args: str, script=None) -> None:
            clean = {
                k: v
                for k, v in os.environ.items()
                if not k.startswith(("BRIDGE_", "AUTHENTIK_", "PG_", "COMPOSE_"))
            }
            result = subprocess.run(
                [*compose, *args],
                cwd=directory,
                env={**clean, **settings},
                check=True,
                timeout=420,
                input=script,
                capture_output=bool(script),
            )

            if (
                script
                and b"CRYSTAL_SOCIAL_SOURCES_READY" not in result.stdout.splitlines()
            ):
                raise RuntimeError("Social source selection failed")

        def select():
            run(
                "exec",
                "-T",
                "authentik-server",
                "ak",
                "shell",
                script=(PROFILE / "enable_social.py").read_bytes(),
            )

        try:
            run("up", "-d", "postgresql", "authentik-server", "authentik-worker")
            verify_chooser(base, password, token, select)
            print(
                "Both hosted choosers and password login passed with disposable settings."
            )
        finally:
            run("down", "--volumes")


if __name__ == "__main__":
    main()
