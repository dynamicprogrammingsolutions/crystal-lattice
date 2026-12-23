"""Exercise the normal CLI with a real device browser and terminal continuation."""

import os
import pty
import re
import selectors
import subprocess
import sys
import time
from urllib.parse import urlsplit

from fixture import authentik_browser


def check_device_login(fixture, page, owner, other):
    import requests

    def logout():
        response = requests.post(
            fixture.state["baseUrl"] + "/actions",
            json={"plugin": "bridge_auth", "action_id": "logout", "inputs": {}},
            timeout=20,
        )
        response.raise_for_status()

    def login(account=None, cancel=False):
        master, slave = pty.openpty()
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "agent_terminal_app",
                "--config-local",
                "auth",
                "login",
                "bridge",
                "--no-open",
            ],
            cwd=fixture.directory / "workspace",
            env=fixture.env,
            stdin=slave,
            stdout=slave,
            stderr=slave,
            start_new_session=True,
        )
        os.close(slave)
        selector = selectors.DefaultSelector()
        selector.register(master, selectors.EVENT_READ)
        output = ""
        deadline = time.monotonic() + 150

        def read():
            nonlocal output
            for key, _ in selector.select(0.2):
                try:
                    output += os.read(key.fd, 65536).decode(errors="replace")
                except OSError:
                    return

        try:
            while time.monotonic() < deadline:
                read()
                match = re.search(
                    re.escape(fixture.state["authUrl"]) + r"/[^\s`]+", output
                )
                if match:
                    break
                if process.poll() is not None:
                    raise RuntimeError("CLI ended before offering device authorization")
            else:
                raise RuntimeError("CLI did not offer device authorization")
            previous = (
                fixture.credential()
                if os.path.exists(fixture.state["credential"])
                else None
            )
            page.goto(match[0])
            if account is not None:
                authentik_browser().sign_in(page, **account)
            elif urlsplit(page.url).path == "/if/flow/crystal-bridge-authentication/":
                raise AssertionError(
                    "CLI recovery unexpectedly required fresh authentication"
                )
            code = page.locator("ak-stage-prompt input[name=code]")
            finished = page.locator("ak-flow-provider-oauth2-code-finish")
            code.or_(page.locator("ak-stage-consent")).or_(finished).first.wait_for()
            if code.is_visible():
                assert code.input_value(), (
                    "Complete verification link must preserve its device code"
                )
                page.locator("ak-stage-prompt button[type=submit]:visible").click()
            authentik_browser().consent_name(page, device=True)
            # The normal CLI must still be waiting for the browser's approval.
            read()
            assert process.poll() is None
            current = (
                fixture.credential()
                if os.path.exists(fixture.state["credential"])
                else None
            )
            assert (current or {}).get("identity") == (previous or {}).get("identity")
            if cancel:
                process.terminate()
                process.wait(timeout=10)
                page.goto("about:blank")
                return
            authentik_browser().approve_consent(page, device=True)
            finished.wait_for()
            while time.monotonic() < deadline:
                read()
                if process.poll() is not None:
                    assert process.returncode == 0, "CLI login failed"
                    assert "Continue with the account shown above?" not in output
                    return
            raise RuntimeError("CLI did not finish its foreground login")
        except BaseException:
            transcript = fixture.directory / "cli-policy-failure.log"
            transcript.write_text(output)
            transcript.chmod(0o600)
            raise
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
            selector.close()
            os.close(master)

    logout()
    login(owner)
    print("CLI fresh sign-in completed.")
    fixture.assert_registered()
    page.goto(
        fixture.state["authUrl"]
        + "/if/flow/crystal-bridge-authentication/?next=/if/user/"
    )
    authentik_browser().sign_in(page, **other)
    page.wait_for_url(fixture.state["authUrl"] + "/if/user/**")
    page.wait_for_load_state("networkidle")
    original = fixture.credential()
    login(cancel=True)
    print("CLI cancellation before browser approval preserved the previous account.")
    assert fixture.credential().get("identity") == original.get("identity")
    login()
    assert fixture.credential()["identity"]["name"] == "Bob"
    fixture.assert_registered()
    logout()
    login(owner)
    fixture.assert_registered()
    print(
        "Real CLI device login required confirmation in Authentik for fresh login and SSO, including another account."
    )
