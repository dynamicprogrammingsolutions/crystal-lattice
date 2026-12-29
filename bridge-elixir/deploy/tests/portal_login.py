"""Disposable Compose check for the portal release, issuer and captured email."""

import base64
import datetime as dt
import hmac
import hashlib
from email import policy
from email.parser import BytesParser
import html
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from urllib.parse import parse_qs, urlsplit

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from ipaddress import ip_address
from playwright.sync_api import Error as BrowserError, sync_playwright
import requests

from authentik_browser import sign_in

PROFILE = Path(__file__).resolve().parents[1] / "authentik"
sys.path.insert(0, str(PROFILE / "portal"))
from bootstrap import Issuer, provision, wait_for_blueprints  # noqa: E402


def certificate(root: Path) -> str:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    now = dt.datetime.now(dt.timezone.utc)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Local portal fixture")])

    def build(subject, key):
        return (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(name)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - dt.timedelta(minutes=1))
            .not_valid_after(now + dt.timedelta(days=1))
        )

    ca = (
        build(name, key)
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .sign(key, hashes.SHA256())
    )
    leaf = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    hosts = x509.SubjectAlternativeName(
        [
            x509.DNSName("issuer.localhost"),
            x509.DNSName("localhost"),
            x509.IPAddress(ip_address("127.0.0.1")),
        ]
    )
    cert = (
        build(
            x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "issuer.localhost")]),
            leaf,
        )
        .add_extension(hosts, critical=False)
        .sign(key, hashes.SHA256())
    )
    pem = serialization.Encoding.PEM
    (root / "ca.pem").write_bytes(ca.public_bytes(pem))
    (root / "tls.pem").write_bytes(cert.public_bytes(pem))
    (root / "tls.key").write_bytes(
        leaf.private_bytes(
            pem, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        )
    )
    (root / "ca.pem").chmod(0o644)
    return base64.b64encode(
        hashlib.sha256(
            leaf.public_key().public_bytes(
                serialization.Encoding.DER,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
        ).digest()
    ).decode()


def wait_for(check, seconds=240):
    last = "initializing"
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        try:
            if value := check():
                return value
        except requests.exceptions.SSLError:
            raise
        except requests.RequestException as exc:
            last = type(exc).__name__
        time.sleep(2)
    raise RuntimeError(f"{check.__name__} did not become ready ({last})")


def account(issuer, username, password):
    row = issuer.api(
        "core/users/",
        {
            "username": username,
            "type": "internal",
            "name": username,
            "email": username + "@example.org",
        },
    )
    issuer.api(f"core/users/{row['pk']}/set_password/", {"password": password})
    return row["pk"]


def email_login_checks(browser, issuer, password, recovery_password):
    origin = issuer.base.removesuffix("/api/v3/")
    # The bootstrap blueprint can supply a placeholder mailbox even for an
    # empty environment value. Exercise the real no-address account state.
    admin = issuer.one("core/users/", "username", "akadmin")
    issuer.session.patch(
        issuer.base + f"core/users/{admin['pk']}/", json={"email": ""}, timeout=10
    ).raise_for_status()
    assert not issuer.one("core/users/", "username", "akadmin")["email"]
    for slug in ("default-authentication-flow", "crystal-bridge-authentication"):
        page = browser.new_page(locale="en-US")
        page.goto(f"{origin}/if/flow/{slug}/?next=/if/user/")
        field = page.locator("ak-stage-identification input[name=uidField]")
        field.wait_for()
        form = page.locator("ak-stage-identification")
        assert form.locator("input[type=password]").is_visible(), slug
        for address in ("absent@example.org", "ordinary@example.org"):
            sign_in(page, address, "incorrect-password")
            form.get_by_text("Failed to authenticate.", exact=False).first.wait_for()
            assert page.evaluate(
                "async () => (await fetch('/api/v3/core/users/me/')).status"
            ) in (401, 403)
            page.reload()
        assert field.get_attribute("type") != "email"
        sign_in(page, "akadmin", recovery_password)
        page.wait_for_url(origin + "/if/user/**")
        page.context.close()
    assert not issuer.one("core/users/", "username", "akadmin")["email"]
    page = browser.new_page(locale="en-US")
    page.goto(origin + "/if/flow/crystal-operator-recovery/?next=/if/admin/")
    sign_in(page, "akadmin", recovery_password)
    page.wait_for_url(origin + "/if/admin/**")
    page.context.close()
    # Even a correct password must not let an ordinary account take the
    # issuer-only recovery route or select one of several email matches.
    for key in ("shadow1", "shadow2"):
        pk = account(issuer, key, password)
        response = issuer.session.patch(
            issuer.base + f"core/users/{pk}/",
            json={
                "email": (
                    "shared@example.org" if key == "shadow1" else "SHARED@example.org"
                )
            },
            timeout=10,
        )
        response.raise_for_status()
    # A legacy username may also equal another account's email.
    collision = account(issuer, "legacy-collision", password)
    issuer.session.patch(
        issuer.base + f"core/users/{collision}/",
        json={"username": "ordinary@example.org"},
        timeout=10,
    ).raise_for_status()
    for flow, login in (
        ("crystal-operator-recovery", "ordinary"),
        ("default-authentication-flow", "ordinary@example.org"),
        ("crystal-bridge-authentication", "shared@example.org"),
        ("default-authentication-flow", "shared@example.org"),
    ):
        page = browser.new_page(locale="en-US")
        page.goto(f"{origin}/if/flow/{flow}/?next=/if/user/")
        sign_in(page, login, password)
        page.get_by_text(
            "Unable to sign in with these details.", exact=False
        ).first.wait_for()
        assert page.evaluate(
            "async () => (await fetch('/api/v3/core/users/me/')).status"
        ) in (401, 403)
        page.context.close()
    issuer.session.delete(
        issuer.base + f"core/users/{collision}/", timeout=10
    ).raise_for_status()
    print(
        "Email or username sign-in, ambiguity denial and administrator recovery passed",
        flush=True,
    )


def portal_session_check(browser, site, issuer, password, bridge=None):
    """Use one browser across explicit sign-out, account change and session loss."""
    from authentik_browser import approve_consent, consent_name

    page = browser.new_page(locale="en-US")
    try:
        # Even the first portal visit can begin with a warm Authentik browser.
        page.goto(issuer + "/if/flow/default-authentication-flow/?next=/if/user/")
        sign_in(page, "reviewer@example.org", password)
        page.wait_for_url(issuer + "/if/user/**")
        page.goto(site + "/admin")
        page.get_by_role("link", name="Sign in", exact=True).click()
        sign_in(page, "operator@example.org", password)
        page.wait_for_url(site + "/admin")
        page.get_by_role("button", name="Sign out").click()
        page.get_by_role("link", name="Sign in", exact=True).click()
        # A previous issuer session must not silently restore the operator.
        form = page.locator("ak-stage-identification input[name=uidField]")
        form.or_(page.get_by_role("button", name="Sign out")).first.wait_for()
        assert form.is_visible(), "Sign-in silently restored the last user after logout"
        sign_in(page, "reviewer@example.org", password)
        page.wait_for_url(site + "/portal")
        page.get_by_text("reviewer@example.org", exact=True).wait_for()
        # Drop only the portal session, leaving the issuer and login history warm.
        page.context.clear_cookies(name="__Host-cl-admin")
        page.goto(site + "/login")
        assert approve_consent(page) == "reviewer"
        page.wait_for_url(site + "/portal")
        page.get_by_text("reviewer@example.org", exact=True).wait_for()
        page.context.clear_cookies(name="__Host-cl-admin")
        page.goto(site + "/login")
        assert consent_name(page) == "reviewer"
        page.get_by_role("link", name="Not you?").click()
        sign_in(page, "operator@example.org", password)
        page.wait_for_url(site + "/portal")
        page.get_by_text("operator@example.org", exact=True).wait_for()
        page.set_viewport_size({"width": 390, "height": 844})
        page.get_by_role("button", name="Open menu").click()
        menu = page.get_by_role("dialog", name="My account menu")
        menu.get_by_role("link", name="Getting started").click()
        page.wait_for_url(site + "/portal/getting-started")
        snippet = page.locator("code").filter(has_text="wss://")
        assert (
            json.loads(snippet.inner_text())["application"]["bridge_url"]
            == (bridge or site).replace("https:", "wss:") + "/ws/websocket"
        )
        page.get_by_role("button", name="Open menu").click()
        menu.get_by_role("link", name="Account", exact=True).click()
        page.wait_for_url(site + "/portal/account")
        page.get_by_text("Password", exact=True).wait_for()
        page.get_by_role("button", name="Sign out of this portal").click()
        page.get_by_role("link", name="Sign in", exact=True).wait_for()
        page.goto(site + "/portal/account")
        page.get_by_role("link", name="Sign in", exact=True).click()
        form.wait_for()
        assert urlsplit(page.url).netloc == urlsplit(issuer).netloc
        sign_in(page, "operator@example.org", password)
        page.wait_for_url(site + "/portal/account")
        page.get_by_text("operator@example.org", exact=True).wait_for()
    finally:
        page.context.close()
    print(
        "Portal logout, account switch and confirmation on recovery passed", flush=True
    )


def login_checks(browser, admin, issuer, operator, password):
    group = issuer.one("core/groups/", "name", "bridge-administrators")["pk"]
    for scenario in ("ordinary", "logout", "revoke"):
        page = browser.new_page(locale="en-US")
        try:
            page.goto(admin + "/admin")
            page.get_by_role("link", name="Sign in").click()
            sign_in(
                page,
                (
                    "ordinary@example.org"
                    if scenario == "ordinary"
                    else "operator@example.org"
                ),
                password,
            )
            if scenario == "ordinary":
                page.wait_for_url(admin + "/?login=failed")
                page.get_by_text("Sign-in failed", exact=False).first.wait_for()
                assert (
                    page.evaluate(
                        "async()=> (await (await fetch('/api/session')).json()).name"
                    )
                    is None
                )
            else:
                page.get_by_role("button", name="Sign out").wait_for()
                assert (
                    page.get_by_role("complementary")
                    .get_by_text("operator", exact=True)
                    .is_visible()
                )
                assert (
                    page.evaluate(
                        "async()=> (await fetch('/api/logout',{method:'POST'})).status"
                    )
                    == 403
                )
                if scenario == "logout":
                    page.get_by_role("link", name="My account").click()
                    page.wait_for_url(admin + "/portal")
                    page.get_by_role("link", name="Administration").click()
                    page.wait_for_url(admin + "/admin")
                    page.get_by_role("button", name="Users", exact=True).click()
                    page.wait_for_url(admin + "/admin/users")
                    page.reload()
                    page.get_by_role("heading", name="Users", exact=True).wait_for()
                    page.get_by_role("button", name="Sign out").click()
                else:
                    issuer.api(f"core/groups/{group}/remove_user/", {"pk": operator})
                    page.reload()
            page.get_by_role("link", name="Sign in").wait_for()
            assert page.evaluate("async()=> (await fetch('/api/session')).json()") == {
                "name": None
            }
        finally:
            page.context.close()
        print("Portal", scenario, "passed", flush=True)


def sign_in_portal(browser, admin, password, username="operator", *, legacy=False):
    page = browser.new_page(
        locale="en-US", permissions=["clipboard-write", "clipboard-read"]
    )
    page.goto(admin if legacy or urlsplit(admin).path else admin + "/admin")
    page.get_by_role("link", name="Sign in", exact=True).click()
    sign_in(page, username + "@example.org", password)
    page.get_by_role("button", name="Sign out").wait_for()
    return page


def branded_mail(inbox, message_id):
    # Mailpit rewrites embedded images for its UI. Inspect the original MIME parts.
    raw = requests.get(f"{inbox}/api/v1/message/{message_id}/raw", timeout=5)
    raw.raise_for_status()
    message = BytesParser(policy=policy.default).parsebytes(raw.content)
    html_part = message.get_body(preferencelist=("html",))
    text_part = message.get_body(preferencelist=("plain",))
    assert html_part and text_part
    body = html_part.get_content()
    assert 'src="cid:logo"' in body and "Crystal Lattice" in body
    assert "Crystal Lattice" in text_part.get_content()
    logos = [part for part in message.walk() if part.get("Content-ID") == "<logo>"]
    assert len(logos) == 1 and logos[0].get_content_type() == "image/png"
    expected = (PROFILE / "portal/email-logo.png").read_bytes()
    assert logos[0].get_payload(decode=True) == expected, "Unexpected inline brand icon"
    return body


def email_link(inbox, address, subject, prefix, count=1):
    def message():
        messages = requests.get(inbox + "/api/v1/messages", timeout=5).json()[
            "messages"
        ]
        matches = [
            m
            for m in messages
            if m["Subject"].startswith(subject)
            and [x["Address"] for x in m["To"]] == [address]
        ]
        if len(matches) < count:
            return None
        body = branded_mail(inbox, matches[0]["ID"])
        for target in re.findall(r'https://[^\s"<>]+', body):
            if target.startswith(prefix):
                return html.unescape(target)

    return wait_for(message, 30)


def open_entry(page, address):
    page.get_by_role("button", name=address, exact=True).click()
    entry = page.get_by_role("article", name=address, exact=True)
    entry.wait_for()
    assert page.get_by_role("searchbox").count() == 0
    return entry


def create_invitation(page, target, *, username=False):
    page.get_by_role("button", name="Invite user", exact=True).click()
    if username:
        page.get_by_role("radio", name="Username").check()
    page.get_by_label("Assigned username" if username else "Email address").fill(target)
    assert page.get_by_role("searchbox").count() == 0
    page.get_by_role("button", name="Create invitation").click()
    entry = page.get_by_role("article", name=target, exact=True)
    entry.get_by_label("Invitation link").wait_for()
    assert "itoken=" not in page.url and "itoken=" not in page.evaluate(
        "JSON.stringify(history.state)"
    )
    return entry


def send_invitation(page, address):
    entry = create_invitation(page, address)
    entry.get_by_role("button", name="Send email").click()
    page.get_by_text("Invitation saved.", exact=False).wait_for()
    return entry


def missing_email_check(browser, issuer, inbox, password):
    from portal_social import email_content

    origin = issuer.base.removesuffix("/api/v3/")
    user = account(issuer, "legacy", password)
    response = issuer.session.patch(
        issuer.base + f"core/users/{user}/", json={"email": ""}, timeout=10
    )
    response.raise_for_status()
    page = browser.new_page(locale="en-US")
    page.goto(origin + "/if/flow/crystal-bridge-authentication/?next=/if/user/")
    sign_in(page, "LEGACY", password)
    field = page.locator("input[name=account_email]")
    field.fill("ordinary@example.org")
    page.locator("button[type=submit]:visible").click()
    page.get_by_text("Use a different email address", exact=False).first.wait_for()
    address = "claimed@example.org"
    field.fill(address)
    page.locator("button[type=submit]:visible").click()
    code = page.locator("input[name=mailbox_code]")
    code.fill("wrong")
    page.locator("button[type=submit]:visible").click()
    page.get_by_text("Invalid or expired code", exact=False).first.wait_for()
    assert not issuer.one("core/users/", "username", "legacy")["email"]
    body = email_content(inbox, address, "Verify your Crystal Lattice email")
    code.fill(re.search(r"<strong>([A-F0-9]{10})</strong>", body)[1])
    page.locator("button[type=submit]:visible").click()
    page.wait_for_url(origin + "/if/user/**")
    assert issuer.one("core/users/", "email", address)["pk"] == user
    page.context.close()
    page = browser.new_page(locale="en-US")
    page.goto(origin + "/if/flow/default-authentication-flow/?next=/if/user/")
    sign_in(page, address, password)
    page.wait_for_url(origin + "/if/user/**")
    page.context.close()
    print("Missing email verified before sign-in", flush=True)


def username_invitation_check(browser, admin, issuer, inbox, password):
    operator = sign_in_portal(browser, admin, password)
    alias = "Visible.Alias"
    address = "alias-owner@example.org"
    entry = create_invitation(operator, alias, username=True)
    assert not entry.get_by_role("button", name="Send email").count()
    link = entry.get_by_label("Invitation link").input_value()
    entry.get_by_role("button", name="Copy link").click()
    operator.get_by_text("Invitation link copied.").wait_for()
    assert operator.evaluate("navigator.clipboard.readText()") == link
    operator.context.close()
    page = browser.new_page(locale="en-US")
    page.goto(link)
    page.locator("button[type=submit]:visible").click()
    fixed = page.locator("input[name=username]:visible")
    assert fixed.input_value() == alias and not fixed.is_editable()
    assert page.locator("input[name=email]:visible").is_editable()
    page.locator("input[name=email]:visible").fill(address)
    page.locator("button[type=submit]:visible").click()
    page.locator("ak-stage-email").wait_for()
    page.context.close()
    pending = issuer.one("core/users/", "email", address)
    assert not pending["is_active"] and not pending["groups"]
    origin = issuer.base.removesuffix("/api/v3/")
    confirmation = email_link(
        inbox, address, "Verify", origin + "/if/flow/crystal-bridge-join/?"
    )
    page = browser.new_page(locale="en-US")
    page.goto(confirmation)
    finish_credentials(page, address, "Display Name", password, admin + "/welcome", alias=alias)
    page.context.close()
    current = issuer.one("core/users/", "email", address)
    assert current["username"] == alias and current["pk"] == pending["pk"]
    assert issuer.one("core/groups/", "name", "bridge-users")["pk"] in current["groups"]
    for value in (alias.upper(), address):
        page = browser.new_page(locale="en-US")
        page.goto(origin + "/if/flow/default-authentication-flow/?next=/if/user/")
        sign_in(page, value, password)
        page.wait_for_url(origin + "/if/user/**")
        assert (
            page.evaluate(
                "async()=> (await (await fetch('/api/v3/core/users/me/')).json()).user.username"
            )
            == alias
        )
        page.context.close()
    print(
        "Assigned username, email verification and both sign-in methods passed",
        flush=True,
    )


def confirm_mailbox(page, address):
    consent = page.locator("ak-stage-consent")
    consent.get_by_text(address, exact=True).wait_for(state="visible", timeout=8000)
    assert not consent.get_by_text(re.compile(r"pending-[0-9a-f]{64}")).count()
    consent.locator("button[name=continue]").click()
    if os.environ.get("PORTAL_SOCIAL_TESTS") == "1":
        page.get_by_text("Email and password", exact=True).first.wait_for()
        page.locator("button[type=submit]:visible").click()


def check_password_account(page, identifier, *, assigned=False):
    form = page.locator("ak-stage-prompt form").filter(
        has=page.locator("input[name=password]")
    )
    account = form.get_by_label("Sign in as", exact=True)
    account.wait_for(state="visible")
    assert account.input_value() == identifier
    assert account.get_attribute("type") == ("text" if assigned else "email")
    assert account.get_attribute("autocomplete") == "username"
    assert account.get_attribute("readonly") is not None and account.is_enabled()
    assert form.locator('input[autocomplete="new-password"]').count() == 2
    # Password managers can pair a password with the preceding focusable input.
    assert form.locator("input:visible").evaluate_all(
        "inputs => inputs.map(input => input.name)"
    ) == ["username", "password", "password_repeat"]
    form.locator("input[name=password]").focus()
    page.keyboard.press("Shift+Tab")
    assert account.evaluate("input => input.matches(':focus')")


def finish_profile(page, display_name):
    profile = page.locator("ak-stage-prompt form").filter(
        has=page.locator("input[name=name]")
    )
    profile.wait_for(state="visible")
    assert profile.locator("input").evaluate_all(
        "inputs => inputs.map(i => i.name)"
    ) == ["name"]
    assert not page.locator('input[type=password]').count()
    profile.locator('input[name=name]').fill(display_name)
    profile.locator('button[type=submit]').click()
    page.locator('input[name=password]').wait_for(state="visible")


def finish_credentials(page, address, display_name, password, destination, *, alias=None):
    confirm_mailbox(page, address)
    finish_profile(page, display_name)
    check_password_account(page, alias or address, assigned=alias is not None)
    page.locator('input[name=password]').fill(password)
    page.locator('input[name=password_repeat]').fill(password + "-mismatch")
    with page.expect_response(
        lambda r: r.request.method == "POST" and "/api/v3/flows/executor/" in r.url
    ):
        page.locator('button[type=submit]:visible').click()
    check_password_account(page, alias or address, assigned=alias is not None)
    assert not page.locator('input[name=name]').count()
    page.locator('input[name=password]').fill(password)
    page.locator('input[name=password_repeat]').fill(password)
    page.locator('button[type=submit]:visible').click()
    page.wait_for_url(destination)


def refuse_public_restart(browser, admin, address):
    page = browser.new_page(locale="en-US")
    page.goto(admin + "/register")
    page.locator("input[name=email]:visible").fill(address)
    page.locator("button[type=submit]:visible").click()
    page.get_by_text(
        "Please contact the administrator for help completing registration."
    ).first.wait_for()
    assert not page.locator("ak-stage-email").count()
    page.context.close()


def interrupted_check(browser, admin, issuer, inbox, password):
    username = "interrupted-" + secrets.token_hex(4)
    address = username + "@example.org"
    prefix = issuer.base.removesuffix("/api/v3/") + "/if/flow/crystal-bridge-join/?"
    confirmations = []
    for number in (1, 2):
        operator = sign_in_portal(browser, admin, password)
        send_invitation(operator, address)
        invitation = email_link(inbox, address, "Join Crystal Lattice", prefix, number)
        operator.context.close()
        page = browser.new_page(locale="en-US")
        page.goto(invitation)
        page.locator("button[type=submit]:visible").click()
        page.locator("input[name=email]:visible").wait_for()
        page.locator("button[type=submit]:visible").click()
        page.locator("ak-stage-email").wait_for()
        page.context.close()
        confirmations.append(email_link(inbox, address, "Verify", prefix, number))
    refuse_public_restart(browser, admin, address)
    assert confirmations[0] != confirmations[1]
    current = issuer.one("core/users/", "email", address)
    assert not current["is_active"] and not current["groups"]
    page = browser.new_page(locale="en-US")
    page.goto(confirmations[0])
    confirm_mailbox(page, address)
    finish_profile(page, username)
    check_password_account(page, address)
    for field, value in [
        ("password", password),
        ("password_repeat", password),
    ]:
        page.locator(f"input[name={field}]:visible").fill(value)
    with page.expect_response(
        lambda r: r.request.method == "POST" and "/api/v3/flows/executor/" in r.url
    ) as reply:
        page.locator("button[type=submit]:visible").click()
    assert reply.value.json()["component"] == "ak-stage-prompt"
    assert not issuer.one("core/users/", "email", address)["is_active"]
    page.context.close()
    page = browser.new_page(locale="en-US")
    page.goto(confirmations[1])
    finish_credentials(page, address, username, password, admin + "/welcome")
    page.context.close()
    replacement = issuer.one("core/users/", "email", address)
    assert replacement["pk"] == current["pk"] and replacement["is_active"]
    print("Interrupted enrollment and superseded verification passed", flush=True)


def competing_reviews(browser, admin, issuer, inbox, password):
    identity = issuer.base.removesuffix("/api/v3/")
    username = register(browser, admin, identity, inbox, password)
    applicant = issuer.one("core/users/", "email", username + "@example.org")
    link = (
        admin
        + "/admin/requests?review="
        + applicant["attributes"]["crystal_review"]["id"]
    )
    pages = [
        sign_in_portal(browser, link, password, u) for u in ("operator", "reviewer")
    ]
    for page, action in zip(pages, ("Approve", "Decline")):
        row = page.get_by_role("article", name=applicant["email"])
        row.get_by_role("button", name=action).click()
    for page in pages:
        page.get_by_role("button", name="Confirm").evaluate("(button)=>button.click()")
    outcomes = []
    for page in pages:
        page.get_by_text(
            re.compile("Access approved|Request declined|already changed")
        ).first.wait_for()
        outcomes.append(page.locator("body").inner_text())
        page.context.close()
    assert sum("already changed" in text for text in outcomes) == 1
    user = issuer.one("core/users/", "email", username + "@example.org")
    approved = "Access approved" in outcomes[0]
    assert (
        issuer.one("core/groups/", "name", "bridge-users")["pk"] in user["groups"]
    ) == approved
    assert user["attributes"]["crystal_review"]["decision"] == (
        "approved" if approved else "declined"
    )
    assert (
        issuer.one("core/groups/", "name", "bridge-pending")["pk"] not in user["groups"]
    )
    print("Competing operator decisions produced exactly one outcome", flush=True)


def expired_invitation_check(browser, admin, issuer, inbox, password):
    # Use an actual invitation and delivered link. Shorten its lifetime through
    # the issuer API so the browser exercises expiration without a multi-day wait.
    address = "expired-" + secrets.token_hex(4) + "@example.org"
    operator = sign_in_portal(browser, admin, password)
    send_invitation(operator, address)
    operator.context.close()
    prefix = issuer.base.removesuffix("/api/v3/") + "/if/flow/crystal-bridge-join/?"
    url = email_link(inbox, address, "Join Crystal Lattice", prefix)
    (token,) = parse_qs(urlsplit(url).query)["itoken"]
    endpoint = issuer.base + f"stages/invitation/invitations/{token}/"
    deadline = dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=4)
    res = issuer.session.patch(
        endpoint, json={"expires": deadline.isoformat()}, timeout=10
    )
    assert res.status_code == 200, res.status_code
    time.sleep(max(0, deadline.timestamp() - time.time()) + 1)
    page = browser.new_page(locale="en-US")
    page.goto(url)
    page.locator("button[type=submit]:visible").click()
    page.get_by_text(
        re.compile("invalid invite|invite not found|request has been denied", re.I)
    ).first.wait_for()
    page.context.close()
    assert (
        issuer.api("core/users/", params={"email": address})["pagination"]["count"] == 0
    )
    print("Expired mailed invitation denied before account creation", flush=True)


def enrollment_check(browser, admin, issuer, inbox, password):
    group = issuer.one("core/groups/", "name", "bridge-users")["pk"]
    username = "guest-" + secrets.token_hex(4)
    address = username + "@example.org"
    identity = issuer.base.removesuffix("/api/v3/")
    invite_prefix = identity + "/if/flow/crystal-bridge-join/?"
    operator = sign_in_portal(browser, admin, password)
    revoked = send_invitation(operator, "withdrawn@example.org")
    revoked.get_by_role("button", name="Revoke").click()
    revoked.wait_for(state="detached")
    row = create_invitation(operator, address)
    url = row.get_by_label("Invitation link").input_value()
    assert not any(
        m["To"][0]["Address"] == address
        for m in requests.get(inbox + "/api/v1/messages", timeout=5).json()["messages"]
    )
    row.get_by_role("button", name="Copy link").click()
    operator.get_by_text("Invitation link copied.").wait_for()
    assert operator.evaluate("navigator.clipboard.readText()") == url
    row.get_by_role("button", name="Send email").click()
    assert email_link(inbox, address, "Join Crystal Lattice", invite_prefix) == url
    assert row.get_by_label("Invitation link").input_value() == url
    row.get_by_role("button", name="Send email").click()
    assert email_link(inbox, address, "Join Crystal Lattice", invite_prefix, 2) == url
    operator.get_by_role("button", name="Back to invitations").click()
    operator.get_by_role("button", name="Invite user", exact=True).click()
    operator.get_by_label("Email address").fill(address)
    operator.get_by_role("button", name="Create invitation").click()
    operator.get_by_text(re.compile("already open")).wait_for()
    operator.context.close()
    preview = browser.new_page()
    preview.goto(url)
    preview.locator("button[type=submit]:visible").wait_for()
    preview.context.close()
    assert issuer.api("stages/invitation/invitations/")["pagination"]["count"] == 1
    # Race two independently loaded browser sessions through the first submit.
    contenders = [browser.new_page(locale="en-US") for _ in range(2)]
    for page in contenders:
        page.goto(url)
        page.locator("button[type=submit]:visible").wait_for()
    for page in contenders:
        page.locator("button[type=submit]:visible").evaluate(
            "(button) => button.click()"
        )
    recipients = []
    for page in contenders:
        recipient = page.locator("input[name=email]:visible")
        denied = page.get_by_text(
            re.compile("invalid invite|invite not found|request has been denied", re.I)
        ).first
        recipient.or_(denied).first.wait_for()
        if recipient.is_visible():
            assert recipient.input_value() == address and not recipient.is_editable()
            assert not page.locator("input[type=password]").count()
            recipients.append(page)
    assert recipients
    for page in recipients:
        page.locator("button[type=submit]:visible").evaluate(
            "(button) => button.click()"
        )
    for page in recipients:
        page.locator("ak-stage-email,ak-stage-access-denied").or_(
            page.get_by_text(
                "Please contact the administrator for help completing registration."
            )
        ).first.wait_for()
    assert sum(p.locator("ak-stage-email").count() for p in recipients) == 1
    for page in contenders:
        page.context.close()
    print("Concurrent invitation produced one verification stage", flush=True)
    confirmation = email_link(inbox, address, "Verify", invite_prefix)

    def current():
        return issuer.one("core/users/", "email", address)

    user = current()
    assert (
        not user["is_active"]
        and group not in user["groups"]
        and user["email"] == address
    )
    page = browser.new_page()
    page.goto(confirmation)
    finish_credentials(page, address, username, password, admin + "/welcome")
    page.get_by_role("heading", name="Welcome to Crystal Lattice").wait_for()
    assert (
        current()["pk"] == user["pk"]
        and current()["username"] != username
        and current()["name"] == username
    )
    assert current()["is_active"] and group in current()["groups"]
    page.context.close()
    page = browser.new_page(locale="en-US")
    page.goto(identity + "/if/flow/default-authentication-flow/?next=/if/user/")
    sign_in(page, address.upper(), password)
    page.wait_for_url(identity + "/if/user/**")
    assert (
        page.evaluate(
            "async()=> (await (await fetch('/api/v3/core/users/me/')).json()).user.username"
        )
        == current()["username"]
    )
    page.context.close()
    page = browser.new_page(locale="en-US")
    page.goto(url)
    page.locator("button[type=submit]:visible").click()
    page.get_by_text(
        re.compile("invalid invite|invite not found|request has been denied", re.I)
    ).first.wait_for()
    page.context.close()
    print(
        "Invitation preview, captured mail, verification, welcome and replay rejection passed",
        flush=True,
    )

    return username


def command_checks(issuer, token, signing_key):
    operator = issuer.one("core/users/", "username", "operator")

    def signed(action, args, **extra):
        cmd = dict(
            action=action,
            args=args,
            issued=int(time.time()),
            sub=operator["uid"],
            nonce=secrets.token_urlsafe(32),
            reader=hashlib.sha256(token.encode()).hexdigest(),
        )
        cmd.update(extra)
        body = json.dumps(cmd)
        return (
            hmac.digest(signing_key.encode(), body.encode(), "sha256").hex()
            + "."
            + body
        )

    def execute(command, action="list", actor=token):
        with requests.Session() as session:
            session.verify = issuer.session.verify
            session.headers.update(Authorization="Bearer " + actor)
            url = issuer.base + "flows/executor/crystal-admin-" + action + "/?query="
            r = session.get(url, timeout=10)
            r.raise_for_status()
            r = session.post(
                url,
                json={"component": "ak-stage-prompt", "command": command},
                timeout=12,
            )
            r.raise_for_status()
            fields = r.json().get("fields", [])
            if fields and fields[0]["field_key"] == "result":
                return json.loads(fields[0]["initial_value"])
            return None

    args = {"email": "recipient@example.org", "days": 7}
    single = signed("list", {})
    assert execute(single)["invitations"] == []
    assert execute(single) is None
    assert execute(signed("list", {}, issued=int(time.time()) - 120)) is None
    assert (
        execute(
            signed(
                "list", {}, sub=issuer.one("core/users/", "username", "ordinary")["uid"]
            )
        )
        is None
    )
    assert (
        execute(signed("invite", args).replace("recipient", "altered"), "invite")
        is None
    )
    assert execute(signed("invite", args), "list") is None
    assert (
        execute(
            signed("list", {}), actor=issuer.session.headers["Authorization"].split()[1]
        )
        is None
    )
    assert (
        execute(
            signed("invite", {**args, "flow": "default-source-enrollment"}), "invite"
        )["error"]
        == "invalid_input"
    )
    assert (
        execute(signed("disable", {"id": str(operator["uuid"])}), "disable")["error"]
        == "ineligible"
    )
    assert execute(signed("list", {}))["invitations"] == []

    def op(name, **args):
        return execute(signed(name, args), name)

    assert op("profile", pk=operator["pk"])["operator"] is True
    assert op(
        "profile", pk=issuer.one("core/users/", "username", "ordinary")["pk"]
    ) == {"error": "denied"}
    assert op("invite", **args)["error"] == "invalid_input"
    assert op("invite", **args, delivery="email")["error"] == "invalid_input"
    assert (
        op("invite", username="Ordinary", days=7, delivery="link")["error"]
        == "existing_account"
    )
    invite = op("invite", username="reserved", days=7, delivery="link")
    assert invite["url"] and "queued" not in invite
    assert (
        op("invite", username="RESERVED", days=7, delivery="link")["status"]
        == "outstanding"
    )
    assert op("resend", id=invite["id"])["error"] == "invalid_input"
    assert "url" not in op("list")["invitations"][0]
    assert op("revoke", id=invite["id"])["status"] == "revoked"
    assert op("copy", id=invite["id"])["error"] == "stale"
    # The reader must lack general administration permissions at the issuer.
    raw = issuer.session.post(
        issuer.base + "stages/invitation/invitations/",
        headers={"Authorization": "Bearer " + token},
        json={"name": "forbidden"},
        timeout=8,
    )
    assert raw.status_code == 403
    print("Restricted reader and signed operation boundaries passed", flush=True)


def registration_link_check(browser, admin, issuer, inbox, password):
    origin = issuer.base.removesuffix("/api/v3/")
    prefix = origin + "/if/flow/crystal-bridge-request/"
    address = "resume-" + secrets.token_hex(4) + "@example.org"
    page = browser.new_page(locale="en-US")
    page.set_default_timeout(10000)
    # Use a short-lived real token. The pinned issuer adds a minute to the
    # configured lifetime for rounding in the email, so wait for its deadline.
    stage = issuer.one("stages/email/", "name", "crystal-admin-verify-email")
    endpoint = issuer.base + "stages/email/" + stage["pk"] + "/"

    def lifetime(value):
        issuer.session.patch(
            endpoint, json={"token_expiry": value}, timeout=10
        ).raise_for_status()

    lifetime("seconds=1")
    try:
        page.goto(admin + "/register")
        page.locator("input[name=email]:visible").fill(address)
        page.locator("button[type=submit]:visible").click()
        page.locator("ak-stage-email").wait_for()
        link = email_link(inbox, address, "Verify", prefix)
    finally:
        lifetime(stage["token_expiry"])
    user = issuer.one("core/users/", "email", address)
    tokens = issuer.api("core/tokens/", params={"user__username": user["username"]})[
        "results"
    ]
    (token,) = [t for t in tokens if t["identifier"].startswith("ak-email-stage-")]
    remaining = (
        dt.datetime.fromisoformat(token["expires"].replace("Z", "+00:00")).timestamp()
        - time.time()
    )
    assert remaining < 70, "Short verification lifetime was not applied"
    time.sleep(max(0, remaining) + 1)
    page.goto(link)
    page.get_by_text(re.compile("link has expired", re.I)).first.wait_for()
    page.get_by_role("link", name="Return to verification").click()
    page.get_by_role("button", name="Resend Email").click()
    replacement = email_link(inbox, address, "Verify", prefix, 2)
    assert replacement != link
    page.goto(replacement)
    page.locator("ak-stage-consent button[name=continue]").click()
    page.get_by_text("Email and password", exact=True).first.or_(
        page.locator("input[name=name]:visible")
    ).first.wait_for()
    page.context.close()
    # Restart with no browser session. A new proof must precede any activation.
    page = browser.new_page(locale="en-US")
    page.set_default_timeout(10000)
    page.goto(replacement)
    page.get_by_text(re.compile("link has expired", re.I)).first.wait_for()
    page.get_by_role("link", name="Restart registration").click()
    page.locator("input[name=email]:visible").fill(address)
    page.locator("button[type=submit]:visible").click()
    page.locator("ak-stage-email").wait_for()
    assert not issuer.one("core/users/", "email", address)["is_active"]
    latest = email_link(inbox, address, "Verify", prefix, 3)
    assert latest not in (link, replacement)
    page.goto(latest)
    finish_credentials(
        page, address, "New applicant", password, admin + "/request-received"
    )
    applicant = issuer.one("core/users/", "email", address)
    assert applicant["pk"] == user["pk"] and applicant["groups"] == [
        issuer.one("core/groups/", "name", "bridge-pending")["pk"]
    ]
    page.context.close()
    refuse_public_restart(browser, admin, address)
    print(
        "Expired verification, resend, fresh-browser restart and pending-only access passed",
        flush=True,
    )


def register(browser, admin, identity, inbox, password):
    user = "applicant-" + secrets.token_hex(4)
    address = user + "@example.org"
    page = browser.new_page(locale="en-US")
    page.goto(identity + "/?next=ignored")
    page.wait_for_url(admin + "/")
    page.get_by_role("link", name="Register").click()
    page.locator("input[name=email]:visible").fill(address)
    page.locator("button[type=submit]:visible").click()
    page.locator("ak-stage-email").wait_for()
    verification = email_link(
        inbox, address, "Verify", identity + "/if/flow/crystal-bridge-request/?"
    )
    page.context.close()
    page = browser.new_page(locale="en-US")
    page.goto(verification)
    finish_credentials(page, address, user, password, admin + "/request-received")
    page.get_by_role("heading", name="Request received").wait_for()
    page.context.close()
    return user


def member_check(browser, site, address, password, status):
    page = browser.new_page(locale="en-US")
    page.goto(site)
    page.get_by_role("link", name="Sign in", exact=True).click()
    sign_in(page, address, password)
    page.wait_for_url(site + "/portal")
    page.get_by_text(address, exact=True).wait_for()
    page.get_by_text(status, exact=True).wait_for()
    page.goto(site + "/admin/users")
    page.get_by_text(address, exact=True).wait_for()
    assert not page.get_by_role("link", name="Administration").count()
    assert page.evaluate(
        """async () => {
      const {csrf,operator}=await (await fetch('/api/session')).json();
      const r=await fetch('/api/operations/list',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':csrf},body:'{}'});
      return !operator && r.status===403;
    }"""
    )
    page.context.close()
    print("Personal portal and restricted directory", status, flush=True)


def request_check(browser, admin, issuer, inbox, password):
    identity = issuer.base.removesuffix("/api/v3/")
    pending = issuer.one("core/groups/", "name", "bridge-pending")["pk"]
    access = issuer.one("core/groups/", "name", "bridge-users")["pk"]
    username = register(browser, admin, identity, inbox, password)

    def user():
        return issuer.one("core/users/", "email", username + "@example.org")

    address = username + "@example.org"
    member_check(browser, admin, address, password, "Awaiting approval")

    def review_email(applicant):
        expected = (
            admin
            + "/admin/requests?review="
            + applicant["attributes"]["crystal_review"]["id"]
        )
        link = email_link(
            inbox, "operator@example.org", "New Crystal Lattice", expected
        )
        assert link == expected
        return link

    link = review_email(user())
    page = sign_in_portal(browser, link, password)
    row = page.get_by_role("article", name=address)
    row.wait_for()
    assert pending in user()["groups"] and access not in user()["groups"]
    row.get_by_role("button", name="Approve").click()
    row.get_by_role("button", name="Confirm").click()
    page.get_by_text(re.compile("Access approved")).wait_for()
    assert (
        email_link(inbox, address, "Your Crystal Lattice", admin + "/welcome")
        == admin + "/welcome"
    )
    assert pending not in user()["groups"] and access in user()["groups"]
    member_check(browser, admin, address, password, "Active")
    # Exercise the same signed-in interface at phone width, including Back.
    page.set_viewport_size({"width": 390, "height": 844})
    page.get_by_role("heading", name="Access requests").wait_for()
    assert not page.get_by_role("button", name="Invite user").count()
    page.get_by_role("button", name="Open menu").click()
    drawer = page.get_by_role("dialog", name="Administration menu")
    drawer.get_by_role("button", name="Users", exact=True).click()
    drawer.wait_for(state="hidden")
    page.get_by_role("button", name="Invite user").click()
    page.get_by_role("button", name="Back to users").click()
    page.get_by_role("searchbox").fill(address)
    row = open_entry(page, address)
    page.get_by_role("button", name="Back to users").click()
    assert page.get_by_role("searchbox").input_value() == address
    row = open_entry(page, address)
    row.get_by_role("button", name="Resend approval").click()
    assert (
        email_link(inbox, address, "Your Crystal Lattice", admin + "/welcome", 2)
        == admin + "/welcome"
    )
    assert user()["groups"].count(access) == 1
    extra = issuer.api("core/groups/", {"name": "separate"})["pk"]
    issuer.api(f"core/groups/{extra}/add_user/", {"pk": user()["pk"]})
    for label, enabled in [("Disable", False), ("Enable", True)]:
        row.get_by_role("button", name=label + " bridge access").click()
        row.get_by_role("button", name="Confirm").click()
        row.get_by_text("Enabled" if enabled else "Disabled", exact=True).wait_for()
        current = user()
        if not enabled:
            member_check(browser, admin, address, password, "Disabled")
        assert (
            (access in current["groups"]) == enabled
            and extra in current["groups"]
            and current["is_active"]
        )
    page.context.close()
    declined = register(browser, admin, identity, inbox, password)
    latest = review_email(issuer.one("core/users/", "email", declined + "@example.org"))
    assert latest != link
    page = sign_in_portal(browser, latest, password)
    row = page.get_by_role("article", name=declined + "@example.org")
    row.get_by_role("button", name="Decline").click()
    row.get_by_role("button", name="Confirm").click()
    page.get_by_text(re.compile("Request declined")).wait_for()
    page.context.close()
    member_check(
        browser, admin, declined + "@example.org", password, "Request declined"
    )
    assert not {pending, access}.intersection(
        issuer.one("core/users/", "email", declined + "@example.org")["groups"]
    )
    print(
        "Review link, approve, decline, mail and independent group changes passed",
        flush=True,
    )
    return username, declined


def mail_outage(browser, admin, issuer, inbox, password, compose):
    page = sign_in_portal(browser, admin, password)
    address = "retry-" + secrets.token_hex(4) + "@example.org"
    compose("stop", "inbox")
    try:
        row = send_invitation(page, address)
        page.reload()
        row.wait_for()
        row.get_by_role("button", name="Copy link").click()
        page.get_by_text("Invitation link copied.").wait_for()
        url = page.evaluate("navigator.clipboard.readText()")
    finally:
        # Docker can assign a new loopback port after a restart. AWS uses
        # a stable SSM port forward and returns no replacement URL.
        inbox = compose("start", "inbox") or inbox
    wait_for(lambda: requests.get(inbox + "/api/v1/messages", timeout=5).ok, 30)
    row.get_by_role("button", name="Send email").click()
    page.get_by_text(re.compile("Invitation saved")).wait_for()
    assert (
        email_link(
            inbox,
            address,
            "Join Crystal Lattice",
            issuer.base.removesuffix("/api/v3/") + "/if/flow/",
        )
        == url
    )
    invitations = issuer.api("stages/invitation/invitations/")["results"]
    assert [
        item["pk"] for item in invitations if item["fixed_data"].get("email") == address
    ] == parse_qs(urlsplit(url).query)["itoken"]
    row.get_by_role("button", name="Revoke").click()
    row.wait_for(state="detached")
    page.context.close()
    print("SMTP outage preserved the original invitation and retry link", flush=True)


def closed_check(browser, admin, origin, *, legacy=False):
    page = browser.new_page(locale="en-US")
    page.goto(admin)
    page.get_by_role("link", name="Sign in", exact=True).wait_for()
    assert page.get_by_role("link", name="Register").count() == 0
    if not legacy:
        page.goto(admin + "/register")
        page.wait_for_url(admin + "/")
    page.goto(origin + "/if/flow/crystal-bridge-request/")
    page.locator("ak-stage-access-denied").wait_for()
    page.context.close()
    print("Closed registration rejects direct enrollment", flush=True)


def sdk_check(root, env, origin, spki, owner, other, denied, password):
    from authentik_browser import grant
    from unittest.mock import patch

    trust = {}
    if spki:
        ca = str(root / "ca.pem")
        trust = dict(
            REQUESTS_CA_BUNDLE=ca,
            AUTHENTIK_E2E_TRUSTED_SPKI=spki,
            SSL_CERT_FILE=ca,
            NODE_EXTRA_CA_CERTS=ca,
        )
    client = env["BRIDGE_OIDC_CLIENT_ID"]
    with patch.dict(os.environ, trust):
        grants = {
            k: grant(origin, client, u + "@example.org", password)
            for k, u in [("owner", owner), ("other", other)]
        }
        assert (
            grant(
                origin,
                client,
                denied + "@example.org",
                password,
                denied=True,
                denied_callback=True,
            )
            is None
        )
        if spki and os.environ.get("PORTAL_SOCIAL_TESTS") == "1":
            from portal_social import social_grants

            grants["owner"] = social_grants(root, origin, client, grants["owner"])
        from portal_relay import check

        check(
            env["BRIDGE_PUBLIC_URL"],
            spki,
            other + "@example.org",
            password,
            grants["other"]["access_token"],
        )
    proxy_check(root, {**env, **trust}, grants)
    return grants


def proxy_check(root, env, grants):
    file = root / "grants.json"
    file.write_text(json.dumps(grants))
    file.chmod(0o600)
    sdk = PROFILE.parents[2] / "packages/frontend-sdk"
    args = [
        "npm",
        "exec",
        "--",
        "vitest",
        "run",
        "--config",
        "vitest.integration.config.ts",
        "src/integration/__tests__/bridge.hosted-auth.e2e.integration.test.ts",
    ]
    result = subprocess.run(
        args,
        cwd=sdk,
        capture_output=True,
        timeout=160,
        env={
            **env,
            "PYTHON": sys.executable,
            "BRIDGE_HOSTED_AUTH_E2E": "1",
            "BRIDGE_HOSTED_AUTH_TOKEN_FILE": str(file),
            "BRIDGE_E2E_URL": env["BRIDGE_PUBLIC_URL"].replace("https:", "wss:")
            + "/ws/websocket",
        },
    )
    if result.returncode or b"1 passed" not in re.sub(
        rb"\x1b\[[0-9;]*m", b"", result.stdout
    ):
        raise RuntimeError("Hosted bridge SDK test failed or did not run")
    print(
        "Python server, SDK discovery, proxy and account isolation passed", flush=True
    )


def disable_check(browser, admin, bridge, issuer, username, password, grants):
    grant = grants["other"]
    page = sign_in_portal(browser, admin, password, "reviewer")
    page.get_by_role("button", name="Users", exact=True).click()
    row = open_entry(page, username + "@example.org")
    row.get_by_role("button", name="Disable bridge access").click()
    row.get_by_role("button", name="Confirm").click()
    row.get_by_text("Disabled", exact=True).wait_for()
    page.context.close()
    current = issuer.one("core/users/", "email", username + "@example.org")
    assert (
        current["is_active"]
        and issuer.one("core/groups/", "name", "bridge-users")["pk"]
        not in current["groups"]
    )
    # The previously issued bearer is still usable until its real expiration.
    headers = {"x-crystal-bridge-access-token": grant["access_token"]}
    active = requests.get(
        bridge + "/bridge/v1/servers",
        headers=headers,
        verify=issuer.session.verify,
        timeout=10,
    )
    assert active.status_code == 200
    require_refresh_denied(issuer, grant)
    other = requests.post(
        issuer.base.removesuffix("/api/v3/") + "/application/o/token/",
        data={
            "grant_type": "refresh_token",
            "client_id": "crystal-bridge-public",
            "refresh_token": grants["owner"]["refresh_token"],
        },
        verify=issuer.session.verify,
        timeout=10,
    )
    assert other.status_code == 200 and "access_token" in other.json()
    print(
        "Disabled bridge access, existing bearer honored and renewal denied", flush=True
    )
    return other.json()


def require_refresh_denied(issuer, grant):
    refresh = requests.post(
        issuer.base.removesuffix("/api/v3/") + "/application/o/token/",
        data={
            "grant_type": "refresh_token",
            "client_id": "crystal-bridge-public",
            "refresh_token": grant["refresh_token"],
        },
        verify=issuer.session.verify,
        timeout=10,
    )
    if refresh.status_code == 200:
        raise RuntimeError(
            "Previously issued bridge refresh token was accepted after removal"
        )
    assert (
        refresh.status_code in (400, 401, 403)
        and refresh.json()["error"] == "invalid_grant"
    )


def disable_account_check(browser, issuer, username, password, grant):
    # Disable the other, still authorized identity through Authentik. This is
    # separate from portal membership removal and must leave the group intact.
    address = username + "@example.org"
    user = issuer.one("core/users/", "email", address)
    group = issuer.one("core/groups/", "name", "bridge-users")["pk"]
    assert user["is_active"] and group in user["groups"]
    res = issuer.session.patch(
        issuer.base + f"core/users/{user['pk']}/", json={"is_active": False}, timeout=10
    )
    res.raise_for_status()
    inactive = res.json()
    assert not inactive["is_active"] and group in inactive["groups"]
    require_refresh_denied(issuer, grant)
    page = browser.new_page(locale="en-US")
    origin = issuer.base.removesuffix("/api/v3/")
    page.goto(origin + "/if/flow/crystal-bridge-authentication/?next=/if/user/")
    sign_in(page, address, password)
    page.get_by_text(
        re.compile("Failed to authenticate|Unable to sign in|account is inactive", re.I)
    ).first.wait_for()
    assert page.evaluate(
        "async () => (await fetch('/api/v3/core/users/me/')).status"
    ) in (401, 403)
    page.context.close()
    print(
        "Disabled Authentik account denied login and renewal with group intact",
        flush=True,
    )


def wait_for_expiry(bridge, ca, token):
    claims = json.loads(base64.urlsafe_b64decode(token.split(".")[1] + "==="))
    wait = max(0, claims["exp"] + 31 - time.time())
    if wait > 680:
        raise RuntimeError("Unexpected bridge access lifetime")
    print("Waiting for real access-token expiry and configured clock skew", flush=True)
    time.sleep(wait)
    expired = requests.get(
        bridge + "/bridge/v1/servers",
        headers={"x-crystal-bridge-access-token": token},
        verify=ca,
        timeout=10,
    )
    assert (
        expired.status_code == 401 and expired.json()["error"] == "invalid_access_token"
    )
    print("Original bridge access rejected after expiry", flush=True)


def run(root: Path):
    spki = certificate(root)
    for name in ("branding", "blueprints", "portal"):
        shutil.copytree(
            PROFILE / name, root / name, ignore=shutil.ignore_patterns("__pycache__")
        )
    for name in ("compose.yml", "user_settings.py"):
        shutil.copyfile(PROFILE / name, root / name)
    for folder in ("authentik-data", "custom-templates", "certs"):
        (root / folder).mkdir(mode=0o777)
        (root / folder).chmod(0o777)
    for asset in root.rglob("*.yaml"):
        asset.chmod(0o644)
    ports = []
    for _ in range(2):
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        ports.append(sock)
    auth, web = (s.getsockname()[1] for s in ports)
    origin = f"https://issuer.localhost:{auth}"
    admin = f"https://127.0.0.1:{web}"
    name = "portal" + secrets.token_hex(5)
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("BRIDGE_", "AUTHENTIK_", "PG_", "COMPOSE_"))
    }
    for key in (
        "AUTHENTIK_SECRET_KEY",
        "AUTHENTIK_BOOTSTRAP_PASSWORD",
        "AUTHENTIK_BOOTSTRAP_TOKEN",
        "BRIDGE_TOKEN_SECRET",
        "PG_PASS",
        "BRIDGE_ADMIN_SECRET",
        "BRIDGE_ADMIN_CLIENT_SECRET",
        "BRIDGE_ADMIN_ACTION_KEY",
    ):
        env[key] = secrets.token_hex(40)
    env.update(
        AUTHENTIK_URL=origin,
        BRIDGE_ADMIN_URL=admin,
        BRIDGE_PUBLIC_URL=admin,
        BRIDGE_SHARED_ORIGIN="true",
        BRIDGE_ADMIN_OPEN_REGISTRATION="true",
        BRIDGE_ADMIN_IMAGE=os.environ.get(
            "BRIDGE_ADMIN_IMAGE", "crystal-lattice-bridge-admin:local"
        ),
        BRIDGE_OIDC_CLIENT_ID="crystal-bridge-public",
        BRIDGE_OIDC_AUDIENCE="crystal-bridge-public",
        BRIDGE_OIDC_ISSUER=origin + "/application/o/crystal-bridge/",
        AUTHENTIK_EMAIL__FROM="bridge@example.org",
        AUTHENTIK_EMAIL__HOST="inbox",
        AUTHENTIK_EMAIL__PORT="1025",
        AUTHENTIK_EMAIL__USE_TLS="false",
    )
    for key in (
        "COMPOSE_PORT_HTTP",
        "COMPOSE_PORT_HTTPS",
        "BRIDGE_ADMIN_PORT",
        "BRIDGE_PORT",
    ):
        env[key] = "127.0.0.1:0"
    (root / "test.yml").write_text(
        f"""services:
  postgresql:
    healthcheck:
      interval: 3s
      retries: 20
  bridge:
    image: {json.dumps(os.environ.get('BRIDGE_TEST_IMAGE','bridge-elixir-bridge:latest'))}
    volumes: ['./ca.pem:/app/deps/castore/priv/cacerts.pem:ro']
  inbox:
    image: axllent/mailpit:v1.27.8
    ports: ['127.0.0.1:0:8025']
  bridge-admin:
    environment:
      BRIDGE_ADMIN_CA_FILE: /cert/ca.pem
    volumes: ['./ca.pem:/cert/ca.pem:ro']
  edge:
    image: nginx:1.27-alpine
    networks:
      default:
        aliases: [issuer.localhost]
    ports: ['127.0.0.1:{auth}:{auth}','127.0.0.1:{web}:9002']
    volumes:
      - ./edge.conf:/etc/nginx/conf.d/default.conf:ro
      - ./tls.pem:/etc/nginx/tls.pem:ro
      - ./tls.key:/etc/nginx/tls.key:ro
"""
    )
    locations = (
        PROFILE.parent / "remote-docker/nginx-portal-locations.conf"
    ).read_text()
    (root / "edge.conf").write_text(
        f"""access_log off;
ssl_certificate /etc/nginx/tls.pem;
ssl_certificate_key /etc/nginx/tls.key;
proxy_set_header Host $http_host;
proxy_set_header X-Forwarded-Proto https;
proxy_set_header X-Forwarded-Host $http_host;
proxy_http_version 1.1;
server {{ listen {auth} ssl; resolver 127.0.0.11 valid=2s; location = / {{return 302 {admin}/;}} location / {{set $identity authentik-server:9000; proxy_pass http://$identity;}} }}
map $http_upgrade $bridge_connection_upgrade {{ default upgrade; '' close; }}
server {{ listen 9002 ssl; resolver 127.0.0.11 valid=2s;
    set $bridge_origin bridge:4000;
    set $portal_origin bridge-admin:4100;
    {locations}
}}
"""
    )

    social = os.environ.get("PORTAL_SOCIAL_TESTS") == "1"
    if social:
        import portal_social

        portal_social.prepare(root, PROFILE, env)

    def compose(*args, script=None):
        result = subprocess.run(
            [
                "docker",
                "compose",
                "-p",
                name,
                "-f",
                "compose.yml",
                "-f",
                "portal/compose.yml",
                *(["-f", "social.yml"] if social else []),
                "-f",
                "test.yml",
                *args,
            ],
            env=env,
            cwd=root,
            check=True,
            timeout=420,
            stdout=subprocess.PIPE if args[0] in ("port", "logs") or script else None,
            stderr=subprocess.PIPE if script else None,
            text=script is None,
            input=script,
        )
        if script:
            assert b"CRYSTAL_SOCIAL_SOURCES_READY" in result.stdout.splitlines()
        if args[0] == "logs":
            return result.stdout
        if args[0] == "port":
            bound = result.stdout.strip()
            if not re.fullmatch(r"127\.0\.0\.1:[0-9]+", bound):
                raise RuntimeError("Unexpected inbox interface")
            return "http://" + bound
        if args == ("start", "inbox"):
            return compose("port", "inbox", "8025")

    for sock in ports:
        sock.close()
    try:
        compose(
            "up",
            "-d",
            "--no-build",
            "inbox",
            "postgresql",
            "authentik-server",
            "authentik-worker",
            "bridge",
            "edge",
        )
        inbox = compose("port", "inbox", "8025")
        ca = str(root / "ca.pem")
        issuer = Issuer(
            f"https://localhost:{auth}", env["AUTHENTIK_BOOTSTRAP_TOKEN"], ca
        )

        wait_for_blueprints(issuer)
        password = secrets.token_urlsafe(27)
        operator = account(issuer, "operator", password)
        account(issuer, "ordinary", password)
        reviewer = account(issuer, "reviewer", password)
        group = issuer.one("core/groups/", "name", "bridge-administrators")["pk"]
        issuer.api(f"core/groups/{group}/add_user/", {"pk": reviewer})
        token = provision(issuer, "operator")
        env["BRIDGE_ADMIN_API_TOKEN"] = token
        reader = Issuer(f"https://localhost:{auth}", token, ca)
        assert reader.api("core/groups/")["pagination"]["count"] == 1
        compose("up", "-d", "--no-build", "--no-deps", "bridge-admin")

        def ready():
            return (
                requests.get(
                    admin + "/auth/login", verify=ca, allow_redirects=False, timeout=8
                ).status_code
                == 302
            )

        wait_for(ready, 60)
        # A legacy invitation ends at the issuer root, which now redirects
        # to the public site. Verify the destination and an actual bridge grant.
        from authentik_browser import enroll, grant
        from unittest.mock import patch

        slug = "crystal-bridge-invitation-enrollment"
        legacy = issuer.api(
            "stages/invitation/invitations/",
            dict(
                name="pre-portal",
                flow=issuer.one("flows/instances/", "slug", slug)["pk"],
                single_use=True,
                expiring=False,
            ),
        )
        with patch.dict(
            os.environ, REQUESTS_CA_BUNDLE=ca, AUTHENTIK_E2E_TRUSTED_SPKI=spki
        ):
            enroll(
                origin,
                slug,
                "itoken=" + legacy["pk"],
                "prior-user",
                password,
                portal=admin,
            )
            assert grant(
                origin,
                env["BRIDGE_OIDC_CLIENT_ID"],
                "prior-user@example.invalid",
                password,
            )
        print(
            "Prior invitation reached the public site and obtained a bridge grant",
            flush=True,
        )
        with sync_playwright() as driver, driver.chromium.launch(
            args=[f"--ignore-certificate-errors-spki-list={spki}"]
        ) as browser:
            public = Issuer(origin, env["AUTHENTIK_BOOTSTRAP_TOKEN"], ca)
            portal_session_check(browser, admin, origin, password)
            if social:
                portal_social.check(
                    browser, root, public, inbox, password, compose, PROFILE
                )
                portal_social.portal_callback_check(
                    browser, root, origin, admin, password
                )
                portal_social.registration_recovery(
                    browser, root, public, admin, inbox, password
                )
            registration_link_check(browser, admin, public, inbox, password)
            email_login_checks(
                browser, public, password, env["AUTHENTIK_BOOTSTRAP_PASSWORD"]
            )
            missing_email_check(browser, public, inbox, password)
            command_checks(public, token, env["BRIDGE_ADMIN_ACTION_KEY"])
            username_invitation_check(browser, admin, public, inbox, password)
            owner = enrollment_check(browser, admin, public, inbox, password)
            expired_invitation_check(browser, admin, public, inbox, password)
            if social:
                portal_social.link_checks(
                    browser, root, public, inbox, owner + "@example.org"
                )
            other, denied = request_check(browser, admin, public, inbox, password)
            competing_reviews(browser, admin, public, inbox, password)
            interrupted_check(browser, admin, public, inbox, password)
            mail_outage(browser, admin, public, inbox, password, compose)
            inbox = compose("port", "inbox", "8025")
            if social:
                portal_social.enrollment_checks(
                    browser, root, public, admin, inbox, password
                )
            login_checks(browser, admin, issuer, operator, password)
        previous = sdk_check(root, env, origin, spki, owner, other, denied, password)
        env["BRIDGE_ADMIN_OPEN_REGISTRATION"] = "false"
        compose(
            "up",
            "-d",
            "--no-build",
            "--no-deps",
            "authentik-server",
            "authentik-worker",
            "bridge-admin",
        )
        wait_for(ready, 120)
        with sync_playwright() as driver, driver.chromium.launch(
            args=[f"--ignore-certificate-errors-spki-list={spki}"]
        ) as browser:
            closed_check(browser, admin, origin)
            if social:
                page = portal_social.signin(browser, origin)
                assert (
                    portal_social.callback(
                        page,
                        root,
                        origin,
                        "google",
                        {
                            "id": "new-visitor",
                            "email": "unknown@gmail.com",
                            "verified_email": True,
                        },
                    )
                    == 403
                )
                assert (
                    public.api("core/users/", params={"email": "unknown@gmail.com"})[
                        "pagination"
                    ]["count"]
                    == 0
                )
                page.context.close()
                print(
                    "Closed registration rejected an unknown social identity",
                    flush=True,
                )
            active_owner = disable_check(
                browser,
                admin,
                env["BRIDGE_PUBLIC_URL"],
                public,
                other,
                password,
                previous,
            )
            disable_account_check(browser, public, owner, password, active_owner)
        from authentik_browser import grant
        from unittest.mock import patch

        with patch.dict(
            os.environ, REQUESTS_CA_BUNDLE=ca, AUTHENTIK_E2E_TRUSTED_SPKI=spki
        ):
            assert (
                grant(
                    origin,
                    env["BRIDGE_OIDC_CLIENT_ID"],
                    other + "@example.org",
                    password,
                    denied=True,
                    denied_callback=True,
                )
                is None
            )
        logs = compose(
            "logs",
            "--no-color",
            "authentik-server",
            "authentik-worker",
            "bridge",
            "bridge-admin",
        )
        for issued in (previous["other"], active_owner):
            for field in ("refresh_token", "access_token"):
                if issued[field] in logs:
                    raise AssertionError(f"Portal deployment logs exposed {field}")
        if os.environ.get("PORTAL_WAIT_FOR_EXPIRY") == "1":
            wait_for_expiry(
                env["BRIDGE_PUBLIC_URL"], ca, previous["other"]["access_token"]
            )
            wait_for_expiry(env["BRIDGE_PUBLIC_URL"], ca, active_owner["access_token"])
    finally:
        compose("down", "--volumes")


if __name__ == "__main__":
    try:
        with tempfile.TemporaryDirectory() as directory:
            run(Path(directory))
    except BrowserError as error:
        raise SystemExit(
            "Browser check failed: "
            + re.sub("https?://[^ ]+", "[URL]", str(error).splitlines()[0])[:160]
        ) from None
