"""Drives the Web app through the real sign-in and a connection, on the local environment.

The page itself is the thing under test: it signs in, comes back from the
provider, lists the account's servers, and connects to one through the
bridge. The environment supplies the provider, the bridge, and a server of
the test account; this script only watches and reports what the page did.

    local_sign_in_env.py up                the provider and the bridge
    local_sign_in_server.py start          a server of the test account
    npm run dev --prefix web/crystal-lattice-web
                                           the page, at http://localhost:5173,
                                           the address the provider returns to
    local_sign_in_web_app.py [--headed]    this run

It ends with a session created from the page through the bridge, a write,
after the reads.

A sign-in kept from an earlier run is used as it is: the run then shows the
page finding the account again, which is what a person sees on a second visit.
Pass ``--sign-out-first`` to start from a signed-out page.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))

import authentik_browser  # the platform's helper for the real login page
import local_sign_in_env as environment  # noqa: E402 - the settings of the environment

START_TIMEOUT_MS = 60_000
PROVIDER_LOGIN_TIMEOUT_MS = 120_000
CONSENT_TIMEOUT_MS = 20_000
RETURN_TIMEOUT_MS = 60_000
CONNECT_TIMEOUT_MS = 60_000

STATUS = '[data-testid="bridge-account-status"]'


def text_of(page, selector: str) -> str:
    return " ".join(page.locator(selector).first.inner_text().split())


def drive(page_url: str, *, headed: bool = False, sign_out_first: bool = False) -> int:
    """Drives the page at `page_url` in a browser. Returns 0 when every step held."""
    env = environment.ensure_env()
    problems: list[str] = []
    hosts: set[str] = set()

    from playwright.sync_api import sync_playwright

    with sync_playwright() as driver:
        browser = driver.chromium.launch(headless=not headed)
        context = browser.new_context(
            locale="en-US", viewport={"width": 1280, "height": 800}
        )
        page = context.new_page()
        page.on(
            "console",
            lambda message: (
                problems.append(message.text) if message.type == "error" else None
            ),
        )
        page.on("request", lambda request: hosts.add(urlsplit(request.url).netloc))

        def foreign_hosts() -> list[str]:
            # A page that talked to another machine is not the build for this
            # environment, whatever it showed.
            return environment.foreign_hosts(hosts)

        def where() -> None:
            # Say where the browser is, so that a stop is not a guess.
            print("The browser is at: " + page.url, file=sys.stderr)
            if foreign_hosts():
                print(
                    "The page talked to other machines: " + ", ".join(foreign_hosts()),
                    file=sys.stderr,
                )
            print(
                "The page shows: "
                + " ".join(page.locator("body").inner_text().split())[:700],
                file=sys.stderr,
            )
            for problem in problems[-10:]:
                print("Console: " + problem[:300], file=sys.stderr)

        try:
            page.goto(page_url + "/")
            page.locator(STATUS).wait_for(timeout=START_TIMEOUT_MS)
            state = page.locator(STATUS).get_attribute("data-state")
            print(
                f"1. The page opened. The account is {state.replace('_', ' ')}.",
                flush=True,
            )

            if sign_out_first and state == "signed_in":
                page.click('[data-testid="bridge-sign-out"]')
                page.locator(f'{STATUS}[data-state="signed_out"]').wait_for(
                    timeout=START_TIMEOUT_MS
                )
                state = "signed_out"
                print("   Signed out first, as asked.", flush=True)

            if state == "unavailable":
                where()
                print("The page could not reach the bridge.", file=sys.stderr)
                return 2

            if state == "signed_out":
                page.click('[data-testid="bridge-sign-in"]')
                page.wait_for_url(
                    lambda url: not str(url).startswith(page_url),
                    timeout=RETURN_TIMEOUT_MS,
                )
                print(
                    f"2. The page opened the provider's sign-in: {page.url.split('?')[0]}",
                    flush=True,
                )
                page.locator("ak-stage-identification").wait_for(
                    state="visible", timeout=PROVIDER_LOGIN_TIMEOUT_MS
                )
                authentik_browser.sign_in(
                    page, env["SIGN_IN_TEST_USER"], env["SIGN_IN_TEST_PASSWORD"]
                )
                print(
                    f"3. Signed in at the provider as {env['SIGN_IN_TEST_USER']}.",
                    flush=True,
                )
                # The provider asks to confirm the first sign-in of an application, and remembers it.
                consent = page.locator("ak-stage-consent")
                try:
                    consent.wait_for(state="visible", timeout=CONSENT_TIMEOUT_MS)
                except Exception:
                    print(
                        "   The provider remembered the earlier confirmation.",
                        flush=True,
                    )
                else:
                    confirmed = authentik_browser.approve_consent(page)
                    print(f"   The sign-in was confirmed as “{confirmed}”.", flush=True)
                page.wait_for_url(page_url + "/", timeout=RETURN_TIMEOUT_MS)
                print(
                    "4. The provider came back to the page, which finished the sign-in.",
                    flush=True,
                )

            page.locator(f'{STATUS}[data-state="signed_in"]').wait_for(
                timeout=RETURN_TIMEOUT_MS
            )
            name = text_of(page, '[data-testid="bridge-account-name"]')
            kept = page.evaluate(
                "Object.keys(localStorage).filter((key) => key.startsWith('crystal-lattice:bridge:credential:')).length"
            )
            attempt = page.evaluate(
                "Object.keys(sessionStorage).filter((key) => key.startsWith('crystal-lattice:bridge:attempt:')).length"
            )
            print(
                f"5. Signed in as “{name}”. The address bar is {page.url}; "
                f"a credential is kept ({kept}), nothing is under way ({attempt}).",
                flush=True,
            )
            if kept != 1 or attempt != 0 or page.url != page_url + "/":
                where()
                return 3

            rows = page.locator('[data-testid^="bridge-server-"]')
            rows.first.wait_for(timeout=CONNECT_TIMEOUT_MS)
            wanted = None
            for index in range(rows.count()):
                row = rows.nth(index)
                if "Local sign-in test server" in row.inner_text():
                    wanted = row
            if wanted is None:
                where()
                print("The account's test server is not in the list.", file=sys.stderr)
                return 4
            names = [
                text_of(page, f'[data-testid^="bridge-server-"] >> nth={index}')
                for index in range(rows.count())
            ]
            print(
                f"6. The page lists {rows.count()} server(s) of the account: {', '.join(names)}.",
                flush=True,
            )

            wanted.click()
            # Exactly "Connected": "Not connected" holds the same word. The wait
            # stays on the browser's side: the built page's content policy
            # forbids evaluating a string in the page.
            page.get_by_test_id("connection-status").get_by_text(
                "Connected", exact=True
            ).wait_for(timeout=CONNECT_TIMEOUT_MS)
            active = text_of(page, '[data-testid^="connection-active-bridge-"]')
            print(
                f"7. Connected through the bridge to “{active}”; the page shows it as connected.",
                flush=True,
            )

            page.locator('[data-testid="sessions-view"]').wait_for(
                timeout=CONNECT_TIMEOUT_MS
            )
            page.locator(
                '[data-testid^="session-row-"], [data-testid="sessions-empty"]'
            ).first.wait_for(timeout=CONNECT_TIMEOUT_MS)
            sessions = page.locator('[data-testid^="session-row-"]').count()
            print(
                f"8. The server answered through the bridge: its sessions were read ({sessions} listed).",
                flush=True,
            )

            # A write through the bridge from the page: a session is created.
            # The bridge admits the idempotency key the SDK sends with a write.
            rows = page.locator('[data-testid^="session-row-"]')
            before = rows.count()
            page.click('[data-testid="sessions-new"]')
            try:
                page.locator('[data-testid="agent-picker"]').wait_for(timeout=3_000)
            except Exception:
                pass
            else:
                page.locator('[data-testid^="agent-option-"]').first.click()
            rows.nth(before).wait_for(timeout=CONNECT_TIMEOUT_MS)
            print(
                f"9. A session was created from the page through the bridge "
                f"({before} listed before, {rows.count()} after).",
                flush=True,
            )

            page.reload()
            page.locator(f'{STATUS}[data-state="signed_in"]').wait_for(
                timeout=START_TIMEOUT_MS
            )
            page.locator('[data-testid^="bridge-server-"]').first.wait_for(
                timeout=CONNECT_TIMEOUT_MS
            )
            print(
                "10. After a reload the page is still signed in, with the servers, and no new sign-in.",
                flush=True,
            )

            if problems:
                print("Console errors seen:", file=sys.stderr)
                for problem in problems[-10:]:
                    print("  " + problem[:300], file=sys.stderr)
            if foreign_hosts():
                print(
                    "The page talked to other machines: " + ", ".join(foreign_hosts()),
                    file=sys.stderr,
                )
                return 5
            return 0
        except Exception as error:  # noqa: BLE001 - reported with the page's state
            print(
                f"Stopped: {type(error).__name__}: {str(error).splitlines()[0][:300]}",
                file=sys.stderr,
            )
            where()
            return 1
        finally:
            browser.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--headed", action="store_true", help="show the browser window")
    parser.add_argument(
        "--sign-out-first", action="store_true", help="start from a signed-out page"
    )
    args = parser.parse_args()

    env = environment.ensure_env()
    return drive(
        env["SIGN_IN_WEB_APP_URL"].rstrip("/"),
        headed=args.headed,
        sign_out_first=args.sign_out_first,
    )


if __name__ == "__main__":
    raise SystemExit(main())
