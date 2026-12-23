#!/usr/bin/env python3
"""Prove the sign-in flow against the local environment, in a real browser.

    python3 bridge-elixir/deploy/tests/local_sign_in_env.py up
    python3 bridge-elixir/deploy/tests/local_sign_in_proof.py [--headed]

The browser starts at the Web app's local address, goes to the provider's real
login page, signs in as the test user, confirms the sign-in, and returns to the
Web app's address. There a page does, from the browser, what the Web app will
do: it checks the state, exchanges the code, asks the bridge for the account's
servers, and, for the first of them, sends a request to it through the bridge.
So the cross-origin steps are the real ones.

It needs the packages of the platform's browser helper: ``playwright`` with its
Chromium, and ``requests``.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import http.server
import json
import secrets
import sys
import threading
from pathlib import Path
from urllib.parse import urlencode, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))

import authentik_browser  # the platform's helper for the real login page
import local_sign_in_env as environment  # noqa: E402 - the settings of the environment

CALLBACK_PATH = "/sign-in/callback"
PROVIDER_LOGIN_TIMEOUT_MS = 60_000
RESULT_TIMEOUT_MS = 60_000
#: The provider shows the confirmation of a first sign-in within seconds, or never.
CONSENT_TIMEOUT_MS = 15_000

START_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Crystal Lattice, local proof</title></head>
<body style="font-family: system-ui; max-width: 42rem; margin: 3rem auto; line-height: 1.5">
<h1>Crystal Lattice</h1>
<p>Not signed in. <a id="sign-in" href="{authorization}">Sign in</a> goes to the
provider's login page and comes back to this application's address.</p>
</body></html>
"""

RETURN_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Crystal Lattice</title></head>
<body style="font-family: system-ui; max-width: 42rem; margin: 3rem auto; line-height: 1.5">
<h1>Crystal Lattice</h1>
<p id="status">Signing in…</p>
<pre id="result" style="white-space: pre-wrap"></pre>
<script>
(async () => {
  const settings = {settings};
  const status = document.getElementById('status');
  const result = document.getElementById('result');
  const out = {{ steps: [], origin: location.origin }};
  try {
    const query = new URLSearchParams(location.search);
    if (!query.get('code')) throw new Error('no code came back: ' + location.search);
    if (query.get('state') !== settings.state) throw new Error('the state does not match');
    out.steps.push('came back with the code and the right state');

    const form = new URLSearchParams({{
      grant_type: 'authorization_code',
      code: query.get('code'),
      redirect_uri: settings.redirectUri,
      client_id: settings.clientId,
      code_verifier: settings.verifier,
    }});
    const exchanged = await fetch(settings.tokenEndpoint, {{
      method: 'POST',
      headers: {{ 'Content-Type': 'application/x-www-form-urlencoded' }},
      body: form,
    }});
    if (!exchanged.ok) {{
      throw new Error('the code was not exchanged: ' + exchanged.status + ' ' + (await exchanged.text()).slice(0, 300));
    }}
    const tokens = await exchanged.json();
    out.access_token = tokens.access_token ? 'received' : 'missing';
    out.refresh_token = tokens.refresh_token ? 'received' : 'missing';
    out.expires_in_seconds = tokens.expires_in;
    const payload = tokens.id_token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
    const claims = JSON.parse(atob(payload));
    out.account = {{ email: claims.email, name: claims.name || claims.preferred_username, sub: claims.sub }};
    out.steps.push('exchanged the code at ' + urlOrigin(settings.tokenEndpoint));

    const control = {{ 'X-Crystal-Bridge-Access-Token': tokens.access_token, 'Content-Type': 'application/json' }};
    const listed = await fetch(settings.bridge + '/bridge/v1/servers', {{ headers: control }});
    if (!listed.ok) {{
      throw new Error('the bridge did not list the servers: ' + listed.status + ' ' + (await listed.text()).slice(0, 300));
    }}
    const servers = (await listed.json()).servers || [];
    out.servers = servers.map((server) => ({{
      id: server.server_id,
      name: server.display_name,
      computer: server.computer_name,
      location: server.location,
    }}));
    out.steps.push('the bridge listed ' + servers.length + ' server(s) of the account');

    if (servers.length > 0) {
      const authorized = await fetch(settings.bridge + '/bridge/v1/servers/authorize', {{
        method: 'POST',
        headers: control,
        body: JSON.stringify({{ server_id: servers[0].server_id, client_id: crypto.randomUUID() }}),
      }});
      if (!authorized.ok) {{
        throw new Error('the bridge did not authorize the server: ' + authorized.status);
      }}
      const pairing = await authorized.json();
      out.steps.push('the bridge authorized “' + servers[0].display_name + '”');
      const answered = await fetch(settings.bridge + '/bridge/v1/proxy/api/hello', {{
        headers: {{
          'X-Crystal-Bridge-Access-Token': tokens.access_token,
          'X-Crystal-Bridge-Token': pairing.pairing_token,
        }},
      }});
      out.request_through_the_bridge = {{
        status: answered.status,
        body: (await answered.text()).slice(0, 200),
      }};
      out.steps.push('a request to it went through the bridge and came back');
    }
    status.textContent = 'Signed in.';
    result.dataset.ready = '1';
  } catch (error) {
    out.error = String(error);
    status.textContent = 'Failed.';
    result.dataset.error = '1';
  }
  result.textContent = JSON.stringify(out, null, 2);
}})();

function urlOrigin(address) {{
  return new URL(address).origin;
}}
</script>
</body></html>
"""


def code_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def settings_json(env: dict[str, str]) -> dict[str, object]:
    """What the return page needs, and the request that starts the flow."""
    bridge = environment.bridge_http_base(env)
    descriptor = environment.get_json(bridge + "/bridge/v1/authentication")["authentication"]
    issuer = descriptor["issuer"]
    provider = environment.get_json(issuer.rstrip("/") + "/.well-known/openid-configuration")
    verifier = secrets.token_urlsafe(48)
    state = secrets.token_urlsafe(24)
    redirect = env["SIGN_IN_WEB_APP_URL"].rstrip("/") + CALLBACK_PATH
    query = urlencode(
        {
            "client_id": descriptor["client_id"],
            "redirect_uri": redirect,
            "response_type": "code",
            "scope": " ".join(descriptor["scopes"]),
            "state": state,
            "code_challenge": code_challenge(verifier),
            "code_challenge_method": "S256",
        }
    )
    return {
        "authorization": provider["authorization_endpoint"] + "?" + query,
        "tokenEndpoint": provider["token_endpoint"],
        "issuer": issuer,
        "clientId": descriptor["client_id"],
        "redirectUri": redirect,
        "verifier": verifier,
        "state": state,
        "bridge": f"http://localhost:{env['SIGN_IN_BRIDGE_PORT']}",
    }


def serve(settings: dict[str, object]) -> http.server.ThreadingHTTPServer:
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 - the name is the base class's
            path = urlsplit(self.path).path
            if path == "/":
                page = START_PAGE.format(authorization=settings["authorization"])
            elif path == CALLBACK_PATH:
                # The page's script doubles its braces so that they survive this template.
                page = (
                    RETURN_PAGE.replace("{{", "{")
                    .replace("}}", "}")
                    .replace("{settings}", json.dumps(settings))
                )
            else:
                self.send_error(404)
                return
            body = page.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, format: str, *args: object) -> None:  # noqa: A002
            return

    host = urlsplit(str(settings["redirectUri"])).hostname or "localhost"
    port = urlsplit(str(settings["redirectUri"])).port or 80
    return http.server.ThreadingHTTPServer((host, port), Handler)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--headed", action="store_true", help="show the browser window")
    args = parser.parse_args()

    env = environment.ensure_env()
    settings = settings_json(env)
    server = serve(settings)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    print(f"The application's address: http://{server.server_address[0]}:{server.server_address[1]}/", flush=True)
    print(f"The provider: {settings['issuer']}", flush=True)

    result: dict[str, object] = {}
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as driver:
            browser = driver.chromium.launch(headless=not args.headed)
            page = browser.new_page(locale="en-US")
            problems: list[str] = []
            page.on("console", lambda message: problems.append(message.text) if message.type == "error" else None)
            page.on("pageerror", lambda error: problems.append(str(error)))
            page.on("requestfailed", lambda request: problems.append(f"failed: {request.url} {request.failure}"))
            page.goto(env["SIGN_IN_WEB_APP_URL"].rstrip("/") + "/")
            page.locator("#sign-in").click()
            page.locator("ak-stage-identification").wait_for(state="visible", timeout=PROVIDER_LOGIN_TIMEOUT_MS)
            print("The provider's login page is shown; signing in as the test user…", flush=True)
            authentik_browser.sign_in(page, env["SIGN_IN_TEST_USER"], env["SIGN_IN_TEST_PASSWORD"])
            # The provider asks to confirm the first sign-in of an application,
            # and remembers the confirmation afterwards.
            consent = page.locator("ak-stage-consent")
            try:
                consent.wait_for(state="visible", timeout=CONSENT_TIMEOUT_MS)
            except Exception:
                print("The provider remembered the earlier confirmation.", flush=True)
            else:
                confirmed = authentik_browser.approve_consent(page)
                print(f"The sign-in was confirmed as “{confirmed}”.", flush=True)
            try:
                page.wait_for_selector("#result[data-ready], #result[data-error]", timeout=RESULT_TIMEOUT_MS)
            except Exception:
                # Say where the browser is, so that a stop is not a guess.
                print("The browser is at: " + page.url, file=sys.stderr)
                print("The page shows: " + " ".join(page.locator("body").inner_text().split())[:700], file=sys.stderr)
                for problem in problems[-10:]:
                    print("Console: " + problem[:300], file=sys.stderr)
                raise
            result = json.loads(page.locator("#result").inner_text())
            browser.close()
    finally:
        server.shutdown()
        server.server_close()

    print(json.dumps(result, indent=2))
    if "error" in result:
        print("The flow did not complete.", file=sys.stderr)
        return 1
    servers = result.get("servers") or []
    if not servers:
        print("Signed in and the bridge answered, but the account has no server yet: start one with --enable-bridge.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
