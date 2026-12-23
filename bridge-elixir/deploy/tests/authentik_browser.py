"""Exercise the hosted Authentik UI with a fresh Chromium session per identity."""

import base64
from contextlib import contextmanager
import hashlib
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
import re
import secrets
from threading import Thread
from urllib.parse import parse_qs, urlencode, urlsplit

from playwright.sync_api import Error as BrowserError, sync_playwright
import requests


@contextmanager
def page_session(base, operation):
    errors = []
    origin = urlsplit(base)
    trusted_spki = os.environ.get("AUTHENTIK_E2E_TRUSTED_SPKI")
    args = (
        [f"--ignore-certificate-errors-spki-list={trusted_spki}"]
        if trusted_spki
        else []
    )
    with sync_playwright() as driver, driver.chromium.launch(args=args) as browser:
        page = browser.new_page(locale="en-US")

        def failed_api(request):
            target = urlsplit(request.url)
            if target.hostname == origin.hostname and "/api/" in target.path:
                errors.append("failed API request " + target.path)

        def bad_response(response):
            if response.status >= 400:
                failed_api(response.request)

        page.on("requestfailed", failed_api)
        page.on("response", bad_response)
        page.on("pageerror", lambda _: errors.append("uncaught page error"))
        page.on(
            "console",
            lambda msg: (
                errors.append("mixed content")
                if "mixed content" in msg.text.lower()
                else None
            ),
        )
        try:
            yield page
        except BrowserError as exc:
            # Playwright call logs may include credential values and OAuth callback URLs.
            fields = (
                page.locator("input:visible").evaluate_all(
                    "(xs) => xs.map(x => x.name)"
                )
                if not page.is_closed()
                else []
            )
            reason = re.sub(r"https?://[^\s]+", "[URL]", str(exc).splitlines()[0])[:200]
            raise RuntimeError(
                f"{operation} failed at {urlsplit(page.url).path}: {reason}; fields {fields}, errors {errors}"
            ) from None
        if errors:
            raise RuntimeError(f"{operation}: {errors}")


def sign_in(page, username, password):
    identification = page.locator("ak-stage-identification")
    identification.locator("input[name=uidField]").fill(username)
    # Managed accounts use one form. The stock and recovery flows have two.
    stage = identification
    if not stage.locator("input[type=password]:visible").count():
        identification.locator("button[type=submit]:visible").click()
        stage = page.locator("ak-stage-password")
    stage.locator("input[type=password]:visible").fill(password)
    stage.locator("button[type=submit]:visible").click()


def consent_name(page, *, device=False):
    """Require the real account confirmation, never an already-issued callback."""
    stage = page.locator("ak-stage-consent")
    stage.wait_for(state="visible")
    heading = stage.locator('[data-test-id="stage-heading"]')
    heading.wait_for(state="visible")
    if (
        stage.locator("#permissions, [data-permission-code]").count()
        or stage.get_by_text(
            re.compile(r"application requires .*permissions", re.I)
        ).count()
    ):
        raise RuntimeError("The first-party sign-in showed a permissions list")
    prefix = "Authorize this device as" if device else "Continue as"
    match = re.fullmatch(prefix + r" (.+)\?", heading.inner_text().strip())
    if not match:
        raise RuntimeError("The provider did not identify the account being confirmed")
    return match[1]


def approve_consent(page, *, device=False):
    name = consent_name(page, device=device)
    page.locator('ak-stage-consent button[name="continue"]').click()
    return name


def admin_login(base, password):
    with page_session(base, "administrator login") as page:
        page.goto(base + "/if/flow/default-authentication-flow/?next=/if/admin/")
        sign_in(page, "akadmin", password)
        page.wait_for_url(lambda url: urlsplit(url).path.startswith("/if/admin/"))
        identity = page.request.get(base + "/api/v3/core/users/me/")
        if identity.status != 200 or identity.json()["user"]["username"] != "akadmin":
            raise RuntimeError("Administrator browser session did not authenticate")


def enroll(base, slug, query, username, password, *, portal=None):
    with page_session(base, "enrollment") as page:
        page.goto(f"{base}/if/flow/{slug}/?{query}")
        page.locator("input[name=username]:visible").fill(username)
        passwords = page.locator("input[type=password]:visible")
        passwords.nth(0).fill(password)
        passwords.nth(1).fill(password)
        page.locator("button[type=submit]:visible").click()
        page.locator("input[name=name]").fill(username)
        page.locator("input[name=email]").fill(username + "@example.invalid")
        page.locator("button[type=submit]:visible").click()
        if portal:
            page.wait_for_url(portal + "/")
            page.get_by_role("link", name="Sign in", exact=True).wait_for()
            page.get_by_role("link", name="Getting started", exact=True).wait_for()
        else:
            page.wait_for_url(lambda url: urlsplit(url).path.startswith("/if/user/"))


class Callback(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Authorization received.")

    def log_message(self, *args):
        pass  # The query string contains the authorization code.


def grant(
    base,
    client,
    username,
    password,
    *,
    denied=False,
    authenticate=None,
    denied_callback=False,
):
    discovery = requests.get(
        base + "/application/o/crystal-bridge/.well-known/openid-configuration",
        timeout=20,
    ).json()
    for key in ("authorization_endpoint", "token_endpoint"):
        if not discovery[key].startswith(base + "/"):
            raise RuntimeError("Discovery returned an unexpected public OAuth endpoint")
    verifier = secrets.token_urlsafe(48)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .decode()
        .rstrip("=")
    )
    state = secrets.token_urlsafe(24)
    redirect = "http://localhost:1455/auth/callback"
    params = dict(
        response_type="code",
        client_id=client,
        redirect_uri=redirect,
        scope="openid profile email offline_access",
        state=state,
        code_challenge_method="S256",
        code_challenge=challenge,
    )
    with (
        HTTPServer(("127.0.0.1", 1455), Callback) as callback,
        page_session(base, "browser PKCE") as page,
    ):
        thread = Thread(target=callback.serve_forever, daemon=True)
        thread.start()
        try:
            page.goto(discovery["authorization_endpoint"] + "?" + urlencode(params))
            if authenticate:
                authenticate(page)
            else:
                sign_in(page, username, password)
            if denied and not denied_callback:
                page.get_by_text(
                    re.compile(
                        r"access denied|request has been denied|permission denied", re.I
                    )
                ).first.wait_for()
                return None
            page.wait_for_url(redirect + "?**")
            query = parse_qs(urlsplit(page.url).query)
            if denied:
                assert query == {"error": ["access_denied"], "state": [state]}
                return None
            if query.get("state") != [state] or len(query.get("code", [])) != 1:
                raise RuntimeError("Invalid PKCE authorization callback")
        finally:
            callback.shutdown()
            thread.join()
    token = requests.post(
        discovery["token_endpoint"],
        data=dict(
            grant_type="authorization_code",
            client_id=client,
            code=query["code"][0],
            code_verifier=verifier,
            redirect_uri=redirect,
        ),
        timeout=30,
    )
    token.raise_for_status()
    return token.json()


def approve_device(base, verification, code, username, password):
    if not verification.startswith(base + "/"):
        raise RuntimeError("The CLI offered an unexpected verification origin")
    with page_session(base, "terminal device login") as page:
        # Sign in first, as a user opening the verification link in a logged-in browser would.
        page.goto(base + "/if/flow/default-authentication-flow/?next=/if/user/")
        sign_in(page, username, password)
        page.wait_for_url(lambda url: urlsplit(url).path.startswith("/if/user/"))
        page.wait_for_load_state("networkidle")
        page.goto(verification)
        if urlsplit(verification).path.startswith("/if/flow/"):
            # A first login or explicit logout deliberately challenges a warm browser.
            sign_in(page, username, password)
        code_input = page.locator("ak-stage-prompt input[name=code]")
        finished = page.locator("ak-flow-provider-oauth2-code-finish")
        code_input.or_(page.locator("ak-stage-consent")).or_(finished).first.wait_for()
        if code_input.is_visible():
            if code:
                code_input.fill(code)
            elif not code_input.input_value():
                raise RuntimeError(
                    "The provider requested a code but did not prefill it"
                )
            page.locator("button[type=submit]:visible").click()
        approve_consent(page, device=True)
        finished.wait_for()


def terminal_login(root, directory, base, *, reuse_workspace=False):
    import json
    import os
    import subprocess
    import sys
    import time

    workspace = directory / "workspace"
    config_dir = workspace / ".crystal"
    credential = directory / "terminal-credential.json"
    bridge = os.environ["BRIDGE_E2E_URL"]
    if not reuse_workspace:
        config_dir.mkdir(parents=True)
        (config_dir / "config.json").write_text(
            json.dumps(
                {
                    "application": {
                        "bridge_url": bridge,
                        "bridge_auth": {"credentials_path": str(credential)},
                    },
                    "plugins": ["path:${env:BUILTIN_PLUGINS}/bridge-auth-app"],
                }
            )
        )
    env = {
        **os.environ,
        "BUILTIN_PLUGINS": str(root / "plugins"),
        "PYTHONUNBUFFERED": "1",
    }
    account = json.loads((directory / "accounts/owner-login.json").read_text())
    # The login command prints a short-lived URL/code. Keep the output in the private fixture directory.
    output = directory / "device-login.log"
    with output.open("w") as stream:
        proc = subprocess.Popen(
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
            cwd=workspace,
            env=env,
            stdout=stream,
            stderr=subprocess.STDOUT,
        )
        try:
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline:
                text = output.read_text()
                url = re.search(re.escape(base) + r"/[^\s`]+", text)
                code = re.search(r"Device code: `([^`]+)`", text)
                if url:
                    break
                if proc.poll() is not None:
                    raise RuntimeError(
                        f"Terminal login exited before device authorization ({proc.returncode})"
                    )
                time.sleep(0.25)
            else:
                raise RuntimeError(
                    "Terminal did not print a verification URL and user code"
                )
            approve_device(base, url[0], code[1] if code else None, **account)
            if proc.wait(timeout=120) or not credential.is_file():
                raise RuntimeError("Terminal did not persist its authorized credential")
        finally:
            if proc.poll() is None:
                proc.kill()
            proc.wait()


if __name__ == "__main__":
    import argparse
    import os
    from pathlib import Path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("admin", "terminal"))
    parser.add_argument("--reuse-workspace", action="store_true")
    args = parser.parse_args()
    directory = Path(os.environ["BRIDGE_HOSTED_AUTH_DIR"])
    base = os.environ["AUTHENTIK_E2E_URL"]
    if args.action == "admin":
        admin_login(base, (directory / "admin-password").read_text().strip())
    else:
        terminal_login(
            Path(__file__).resolve().parents[3],
            directory,
            base,
            reuse_workspace=args.reuse_workspace,
        )
