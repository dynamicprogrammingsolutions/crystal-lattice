#!/usr/bin/env python3
"""Open the sign-in page of the desktop application in a scripted browser.

The desktop application opens the sign-in page in the system browser. The
tests must not open the person's own, so they name this script in
CRYSTAL_LATTICE_SIGN_IN_OPENER: it opens the address in a headless browser,
signs in there as the environment's test user, confirms the sign-in when the
provider asks, and comes back to the application's loopback port, as the
system browser would. Everything else of the sign-in is the application's.
"""

from __future__ import annotations

import sys

import authentik_browser  # noqa: E402 - the platform's helper for the real login page
import local_sign_in_env as environment  # noqa: E402 - the settings of the environment

PROVIDER_LOGIN_TIMEOUT_MS = 60_000
CONSENT_TIMEOUT_MS = 4_000
RETURN_TIMEOUT_MS = 60_000


def open_and_sign_in(url: str) -> int:
    env = environment.ensure_env()

    from playwright.sync_api import sync_playwright

    with sync_playwright() as driver:
        browser = driver.chromium.launch(headless=True)
        page = browser.new_context(locale="en-US").new_page()
        page.goto(url)
        # The provider's account chooser comes first where it has one; the
        # sign-in page follows, or is there at once.
        page.locator("ak-stage-identification").wait_for(
            state="visible", timeout=PROVIDER_LOGIN_TIMEOUT_MS
        )
        authentik_browser.sign_in(
            page, env["SIGN_IN_TEST_USER"], env["SIGN_IN_TEST_PASSWORD"]
        )
        print(
            f"The scripted browser signed in at the provider as {env['SIGN_IN_TEST_USER']}.",
            flush=True,
        )
        consent = page.locator("ak-stage-consent")
        try:
            consent.wait_for(state="visible", timeout=CONSENT_TIMEOUT_MS)
        except Exception:
            pass
        else:
            authentik_browser.approve_consent(page)
            print("The scripted browser confirmed the sign-in.", flush=True)
        # The application's loopback port answers with a page of its own.
        page.wait_for_url(
            lambda address: "/auth/callback" in str(address), timeout=RETURN_TIMEOUT_MS
        )
        text = page.locator("body").inner_text()
        print(
            f"The browser came back to the application: {text.splitlines()[0]!r}.",
            flush=True,
        )
        browser.close()
        return 0 if "Signed in" in text else 1


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.splitlines()[0], file=sys.stderr)
        print("usage: local_sign_in_opener.py <the sign-in address>", file=sys.stderr)
        return 2
    try:
        return open_and_sign_in(argv[1])
    except (
        Exception
    ) as error:  # noqa: BLE001 - the application sees a sign-in that did not return
        print(
            f"The scripted browser could not sign in: {type(error).__name__}: {error}",
            file=sys.stderr,
        )
        return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
