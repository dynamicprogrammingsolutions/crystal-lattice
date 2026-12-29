"""Browser checks using real Authentik and synthetic upstream OAuth responses."""

import json
import re
import secrets
import shutil
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec, rsa
import requests


def prepare(root, profile, env):
    fixture = root / "fixture"
    fixture.mkdir()
    fixture.chmod(0o777)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    (fixture / "key.pem").write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    (fixture / "key.pem").chmod(0o644)
    shutil.copyfile(
        Path(__file__).with_name("social_provider_fixture.py"),
        fixture / "social_provider_fixture.py",
    )
    (fixture / "social_provider_fixture.py").chmod(0o644)
    with (root / "portal/social/user_settings.py").open("a") as f:
        f.write("\nfrom data.social_provider_fixture import install\ninstall()\n")
    for path in (root / "portal/social").glob("*.py"):
        path.chmod(0o644)
    shutil.copyfile(profile / "social.yml", root / "social.yml")
    (root / "blueprints/social-sources.yaml.example").chmod(0o644)
    env.update(
        BRIDGE_GOOGLE_CLIENT_ID="test-google",
        BRIDGE_GOOGLE_CLIENT_SECRET="fixture-google-secret",
        BRIDGE_APPLE_SERVICES_ID="test-apple",
        BRIDGE_APPLE_TEAM_ID="fixture-team",
        BRIDGE_APPLE_KEY_ID="fixture-key",
        BRIDGE_APPLE_PRIVATE_KEY=ec.generate_private_key(ec.SECP256R1())
        .private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        .decode(),
    )
    with (root / "test.yml").open("a") as f:
        for svc in ("authentik-server", "authentik-worker"):
            f.write(
                f"""  {svc}:
    volumes:
      - ./fixture:/fixture
      - ./fixture/social_provider_fixture.py:/data/social_provider_fixture.py:ro
"""
            )


def callback(page, root, origin, provider, claims, flow="crystal-social-sign-in"):
    slug = "crystal-bridge-" + provider
    # Obtain the real issuer-generated state. No browser request leaves the fixture.
    session = requests.Session()
    session.verify = str(root / "ca.pem")
    session.trust_env = False
    for c in page.context.cookies(origin):
        session.cookies.set(c["name"], c["value"], domain=c["domain"], path=c["path"])
    r = session.get(
        origin + "/source/oauth/login/" + slug + "/", allow_redirects=False, timeout=10
    )
    assert r.status_code == 302
    url = urlsplit(r.headers["Location"])
    params = parse_qs(url.query)
    assert url.hostname == (
        "accounts.google.com" if provider == "google" else "appleid.apple.com"
    )
    assert params["redirect_uri"] == [origin + "/source/oauth/callback/" + slug + "/"]
    if claims is None:
        data = {
            "error": (
                "user_cancelled_authorize" if provider == "apple" else "access_denied"
            )
        }
    else:
        code = secrets.token_hex(16)
        f = root / "fixture" / code
        f.write_text(json.dumps({"provider": provider, **claims}))
        f.chmod(0o644)
        data = {"code": code}
    data["state"] = params["state"][0]
    kwargs = {"params" if provider == "google" else "data": data}
    reply = session.request(
        "GET" if provider == "google" else "POST",
        params["redirect_uri"][0],
        allow_redirects=False,
        timeout=12,
        **kwargs,
    )
    if reply.status_code == 403:
        return 403
    assert reply.status_code in (302, 303), reply.status_code
    page.context.add_cookies(
        [
            {"name": c.name, "value": c.value, "url": origin}
            for c in session.cookies
            if c.domain
        ]
    )
    assert reply.headers["Location"] == f"/if/flow/{flow}/", urlsplit(
        reply.headers["Location"]
    ).path
    page.goto(origin + reply.headers["Location"])
    return reply.status_code


def check(browser, root, issuer, inbox, password, compose, profile):
    from authentik_browser import sign_in
    from portal_login import wait_for

    origin = issuer.base.removesuffix("/api/v3/")

    def ready():
        data = issuer.api("managed/blueprints/", params={"page_size": 100})
        row = next(
            (x for x in data["results"] if x["path"] == "bridge-social/sources.yaml"),
            None,
        )
        if row and row["status"] == "error":
            issuer.api("managed/blueprints/" + row["pk"] + "/apply/", {})
        return row and row["status"] == "successful"

    wait_for(ready, 120)
    compose(
        "exec",
        "-T",
        "authentik-server",
        "ak",
        "shell",
        script=(profile / "enable_social.py").read_bytes(),
    )
    print("Managed social chooser enabled", flush=True)
    page = browser.new_page(locale="en-US")
    page.goto(origin + "/if/flow/crystal-bridge-authentication/?next=/if/user/")
    for label in ("Google", "Apple"):
        page.get_by_role("button", name="Continue with " + label, exact=True).wait_for()
    assert (
        callback(
            page,
            root,
            origin,
            "google",
            {
                "id": "google-operator",
                "verified_email": True,
                "email": "operator@example.org",
            },
        )
        == 302
    )
    page.get_by_text(
        "Enter your Crystal Lattice password to connect Google", exact=True
    ).first.wait_for()
    assert (
        page.locator("ak-stage-password input[name=username]").input_value()
        == "operator@example.org"
    )
    field = page.locator("ak-stage-password input[type=password]")
    field.fill("intentionally-wrong")
    page.locator("ak-stage-password button[type=submit]:visible").click()
    page.get_by_text("Invalid password", exact=False).first.wait_for()
    field.fill(password)
    page.locator("ak-stage-password button[type=submit]:visible").click()
    page.wait_for_url(origin + "/if/user/**")
    assert (
        page.evaluate(
            "async()=> (await (await fetch('/api/v3/core/users/me/')).json()).user.email"
        )
        == "operator@example.org"
    )
    print("Provider callback and existing operator proof passed", flush=True)
    page.context.close()

    # A completed local password login in this browser can prove the next link.
    address = "reviewer@example.org"
    owner = issuer.one("core/users/", "email", address)["uid"]
    page = signin(browser, origin)
    sign_in(page, address, password)
    page.wait_for_url(origin + "/if/user/**")
    page.goto(origin + "/if/flow/crystal-bridge-authentication/?next=/if/user/")
    page.get_by_role("button", name="Continue with Apple", exact=True).wait_for()
    apple = {"sub": "apple-reviewer", "email": address, "email_verified": "true"}
    assert callback(page, root, origin, "apple", apple) == 302
    same_account(page, origin, owner)
    # A fresh browser with only the Apple subject must resolve the saved link.
    page = signin(browser, origin)
    assert callback(page, root, origin, "apple", {"sub": apple["sub"]}) == 302
    same_account(page, origin, owner)
    # Explicit account switching in a browser with another password session.
    page = signin(browser, origin)
    sign_in(page, "operator@example.org", password)
    page.wait_for_url(origin + "/if/user/**")
    page.goto(origin + "/if/flow/crystal-bridge-authentication/?next=/if/user/")
    page.get_by_role("button", name="Continue with Apple", exact=True).wait_for()
    assert callback(page, root, origin, "apple", {"sub": apple["sub"]}) == 302
    same_account(page, origin, owner)
    print("Linked Apple account replaced an unrelated browser session", flush=True)
    callback_failures(browser, root, origin)
    # A new browser must still prove the password for the other provider.
    page = signin(browser, origin)
    google = {"id": "google-reviewer", "email": address, "verified_email": True}
    assert callback(page, root, origin, "google", google) == 302
    page.locator("ak-stage-password input[type=password]").wait_for()
    page.context.close()
    print("Recent password proof is scoped to the signed-in browser", flush=True)

    # The operator is already linked. Reject a second Google subject with the same address.
    page = browser.new_page(locale="en-US")
    page.goto(origin + "/if/flow/default-authentication-flow/?next=/if/user/")
    page.locator("input[name=uidField]").wait_for()
    assert (
        callback(
            page,
            root,
            origin,
            "google",
            {
                "id": "other-operator",
                "verified_email": True,
                "email": "operator@example.org",
            },
        )
        == 403
    )
    page.context.close()


def callback_failures(browser, root, origin):
    """Use the real Apple JS challenge, including its session-bound state."""
    mobile = "crystal-lattice://bridge-auth/callback"
    for target in (
        mobile,
        "http://localhost:1457/auth/callback",
        "https://unregistered.invalid/",
    ):
        page = browser.new_page(locale="en-US")
        state = secrets.token_urlsafe(24)
        params = dict(
            client_id="crystal-bridge-public",
            redirect_uri=target,
            state=state,
            response_type="code",
            scope="openid profile email offline_access",
            code_challenge=secrets.token_urlsafe(32),
            code_challenge_method="S256",
        )
        url = (
            origin
            + "/if/flow/crystal-bridge-authentication/?"
            + urlencode({"next": "/application/o/authorize/?" + urlencode(params)})
        )
        with page.expect_response(
            lambda r: "/flows/executor/crystal-bridge-authentication/" in r.url
            and r.status == 200
        ) as response:
            page.goto(url)
        sources = response.value.json()["sources"]
        challenge = next(
            x["challenge"]
            for x in sources
            if x["challenge"]["component"] == "ak-source-oauth-apple"
        )
        session = requests.Session()
        session.verify = str(root / "ca.pem")
        session.trust_env = False
        for cookie in page.context.cookies(origin):
            session.cookies.set(
                cookie["name"],
                cookie["value"],
                domain=cookie["domain"],
                path=cookie["path"],
            )

        def cancel(value):
            return session.post(
                origin + "/source/oauth/callback/crystal-bridge-apple/",
                data={"error": "user_cancelled_authorize", "state": value},
                allow_redirects=False,
                timeout=10,
            )

        assert cancel("wrong").status_code == 403
        result = cancel(challenge["state"])
        if target.startswith("https:"):
            assert result.status_code == 403 and "Location" not in result.headers
        else:
            assert result.status_code == 302
            assert result.headers["Location"].partition("?")[0] == target
            assert parse_qs(urlsplit(result.headers["Location"]).query) == {
                "error": ["access_denied"],
                "state": [state],
            }
            assert cancel(challenge["state"]).status_code == 403
        page.context.close()
    print("Apple cancellation returned to the registered app only", flush=True)


def portal_callback_check(browser, root, origin, admin, password):
    from authentik_browser import sign_in

    # Denial at the final linking stage must not offer generic invalidation.
    page = signin(browser, origin)
    sign_in(page, "operator@example.org", password)
    page.wait_for_url(origin + "/if/user/**")
    page.goto(admin + "/login")
    page.get_by_role("button", name="Continue with Google", exact=True).wait_for()
    google = {
        "id": "google-reviewer",
        "email": "reviewer@example.org",
        "verified_email": True,
    }
    assert callback(page, root, origin, "google", google) == 302
    stage = page.locator("ak-stage-password")
    stage.get_by_text("Not you?", exact=False).first.click()
    page.wait_for_url(admin + "/?login=failed")
    page.get_by_role("link", name="Sign in", exact=True).click()
    page.get_by_role("button", name="Continue with Google", exact=True).wait_for()
    assert callback(page, root, origin, "google", google) == 302
    stage.locator("input[type=password]").fill(password)
    stage.locator("button[type=submit]:visible").click()
    page.wait_for_url(admin + "/?login=failed")
    page.get_by_text("Sign-in failed", exact=False).first.wait_for()
    page.get_by_role("link", name="Sign in", exact=True).click()
    page.get_by_role("button", name="Continue with Apple", exact=True).wait_for()
    assert callback(page, root, origin, "apple", {"sub": "apple-reviewer"}) == 302
    page.wait_for_url(admin + "/portal")
    page.get_by_text("reviewer@example.org", exact=True).first.wait_for()
    page.context.close()
    print(
        "Portal returned home after first-link refusal and switched to linked Apple",
        flush=True,
    )


def email_content(inbox, address, subject):
    from portal_login import branded_mail, wait_for

    def find():
        rows = requests.get(inbox + "/api/v1/messages", timeout=6).json()["messages"]
        for row in rows:
            if (
                row["Subject"].startswith(subject)
                and row["To"][0]["Address"] == address
            ):
                return branded_mail(inbox, row["ID"])

    return wait_for(find, 25)


def verify_code(page, inbox, address):
    field = page.locator("input[name=verification_code]")
    field.wait_for()
    body = email_content(inbox, address, "Confirm your Crystal Lattice")
    code = re.search(r"<strong>([A-F0-9]{10})</strong>", body)
    assert code
    field.fill(code[1])
    page.locator("button[type=submit]:visible").click()


def signin(browser, origin):
    page = browser.new_page(locale="en-US")
    page.goto(origin + "/if/flow/crystal-bridge-authentication/?next=/if/user/")
    page.get_by_role("button", name="Continue with Google", exact=True).wait_for()
    return page


def same_account(page, origin, expected):
    page.wait_for_url(origin + "/if/user/**")
    assert (
        page.evaluate(
            "async()=> (await (await fetch('/api/v3/core/users/me/')).json()).user.uid"
        )
        == expected
    )
    page.context.close()


def link_checks(browser, root, issuer, inbox, address):
    origin = issuer.base.removesuffix("/api/v3/")
    owner = issuer.one("core/users/", "email", address)["uid"]
    google = {
        "id": "google-guest",
        "email": address,
        "verified_email": True,
        "hd": "example.org",
    }
    page = signin(browser, origin)
    assert callback(page, root, origin, "google", google) == 302
    verify_code(page, inbox, address)
    same_account(page, origin, owner)
    assert "Google" in email_content(inbox, address, "New sign-in method")
    # Once connected, provider identifier takes precedence even if the provider's email changes.
    page = signin(browser, origin)
    assert (
        callback(
            page, root, origin, "google", {**google, "email": "operator@example.org"}
        )
        == 302
    )
    same_account(page, origin, owner)
    print("Mailbox proof, notification and stable provider subject passed", flush=True)
    apple = {"sub": "apple-guest", "email": address, "email_verified": "true"}
    page = signin(browser, origin)
    assert callback(page, root, origin, "apple", apple) == 302
    same_account(page, origin, owner)
    print("Verified shared Apple address linked automatically", flush=True)
    page = signin(browser, origin)
    assert (
        callback(
            page, root, origin, "apple", {**apple, "iss": "https://invalid.example"}
        )
        == 403
    )
    page.context.close()
    page = signin(browser, origin)
    assert (
        callback(page, root, origin, "apple", {**apple, "aud": "wrong-service"}) == 403
    )
    page.context.close()
    print("Mismatched issuer and audience refused", flush=True)


def leave_for_provider(page, origin, provider):
    # Capture the actual authorization redirect before contacting either provider.
    # Browser routing does not intercept requests after an HTTP redirect.
    page.route(
        "**/source/oauth/login/**",
        lambda r: r.fulfill(
            status=200, content_type="text/html", body="<p>Authorization</p>"
        ),
    )
    page.locator("button[type=submit]:visible").click()
    page.wait_for_url(origin + "/source/oauth/login/crystal-bridge-" + provider + "/")
    page.unroute("**/source/oauth/login/**")


def registration_recovery(browser, root, issuer, admin, inbox, password):
    from portal_login import email_link

    origin = issuer.base.removesuffix("/api/v3/")
    flow = "crystal-bridge-request"
    address = "retry-" + secrets.token_hex(5) + "@example.org"
    page = browser.new_page(locale="en-US")
    page.set_default_timeout(10000)
    page.goto(admin + "/register")
    page.locator("input[name=email]:visible").fill(address)
    page.locator("button[type=submit]:visible").click()
    page.locator("ak-stage-email").wait_for()
    url = email_link(inbox, address, "Verify", origin + "/if/flow/" + flow + "/?")
    page.goto(url)
    page.locator("ak-stage-consent button[name=continue]").click()

    def select(provider):
        page.get_by_text("Continue with " + provider.title(), exact=True).first.click()
        leave_for_provider(page, origin, provider)

    select("apple")
    # The issuer has already connected this subject to the reviewer in check().
    assert (
        callback(page, root, origin, "apple", {"sub": "apple-reviewer"}, flow) == 302
    ), "An existing Apple link stranded the applicant"
    page.get_by_text(re.compile("already connected"), exact=False).first.wait_for()
    assert not page.get_by_text("reviewer@example.org", exact=False).count()
    select("apple")
    assert (
        callback(
            page,
            root,
            origin,
            "apple",
            {"sub": "unknown", "aud": "wrong-service"},
            flow,
        )
        == 302
    )
    page.get_by_text(re.compile("Could not connect Apple")).first.wait_for()
    select("apple")
    assert callback(page, root, origin, "apple", None, flow) == 302
    page.get_by_text(re.compile("cancelled"), exact=False).first.wait_for()
    select("google")
    assert callback(page, root, origin, "google", None, flow) == 302
    page.get_by_text(re.compile("cancelled"), exact=False).first.wait_for()
    select("apple")
    # Leave the provider without returning a callback, then reopen registration.
    page.route("**/source/oauth/login/**", lambda route: route.abort())
    page.goto(admin + "/register")
    page.get_by_text("Email and password", exact=True).first.wait_for()
    current = issuer.one("core/users/", "email", address)
    assert not current["is_active"] and not current["groups"]
    page.get_by_text("Email and password", exact=True).first.click()
    page.locator("button[type=submit]:visible").click()
    from portal_login import finish_profile, check_password_account
    finish_profile(page, "Retry")
    check_password_account(page, address)
    for key, value in [
        ("password", password),
        ("password_repeat", password),
    ]:
        page.locator(f"input[name={key}]:visible").fill(value)
    page.locator("button[type=submit]:visible").click()
    page.wait_for_url(admin + "/request-received")
    page.context.close()
    applicant = issuer.one("core/users/", "email", address)
    assert applicant["pk"] == current["pk"] and applicant["groups"] == [
        issuer.one("core/groups/", "name", "bridge-pending")["pk"]
    ]
    page = signin(browser, origin)
    assert callback(page, root, origin, "apple", {"sub": "apple-reviewer"}) == 302
    same_account(
        page, origin, issuer.one("core/users/", "email", "reviewer@example.org")["uid"]
    )
    print(
        "Provider conflict, cancellation, abandoned redirect and password fallback passed",
        flush=True,
    )


def enroll_social(
    browser,
    root,
    issuer,
    admin,
    inbox,
    password,
    provider,
    address,
    claims,
    invited,
    *,
    alias=None,
):
    from portal_login import (
        create_invitation,
        email_link,
        sign_in_portal,
        send_invitation,
    )

    origin = issuer.base.removesuffix("/api/v3/")
    flow = "crystal-bridge-join" if invited else "crystal-bridge-request"
    prefix = origin + "/if/flow/" + flow + "/?"
    page = browser.new_page(locale="en-US")
    if invited:
        operator = sign_in_portal(browser, admin, password)
        if alias:
            entry = create_invitation(operator, alias, username=True)
            link = entry.get_by_label("Invitation link").input_value()
        else:
            send_invitation(operator, address)
            link = email_link(inbox, address, "Join Crystal Lattice", prefix)
        operator.context.close()
        page.goto(link)
        page.locator("button[type=submit]:visible").click()
        if alias:
            page.locator("input[name=email]:visible").fill(address)
        else:
            page.locator("input[name=email]:visible").wait_for()
    else:
        page.goto(admin)
        page.get_by_role("link", name="Register").click()
        page.locator("input[name=email]:visible").fill(address)
    page.locator("button[type=submit]:visible").click()
    page.locator("ak-stage-email").wait_for()
    page.context.close()
    page = browser.new_page(locale="en-US")
    page.goto(email_link(inbox, address, "Verify", prefix))
    page.locator("ak-stage-consent button[name=continue]").click()
    page.get_by_text("Continue with " + provider.title(), exact=True).first.click()

    leave_for_provider(page, origin, provider)
    assert callback(page, root, origin, provider, claims, flow) == 302
    page.locator("input[name=name]:visible").fill("New member")
    assert not page.locator("input[type=password]").count()
    assert (
        page.locator("input[name=link_account]").input_value()
        == provider.title() + " • " + address
    )
    page.locator("input[name=consent]").check()
    page.locator("button[type=submit]:visible").click()
    page.wait_for_url(admin + ("/welcome" if invited else "/request-received"))
    page.context.close()
    user = issuer.one("core/users/", "email", address)
    if alias:
        assert user["username"] == alias
    assert user["groups"] == [
        issuer.one(
            "core/groups/", "name", "bridge-users" if invited else "bridge-pending"
        )["pk"]
    ]
    page = signin(browser, origin)
    if invited:
        assert callback(page, root, origin, provider, claims) == 302
        same_account(page, origin, user["uid"])
    else:
        assert callback(page, root, origin, provider, claims) == 403
        page.context.close()
    print("Social enrollment passed", provider, flow, flush=True)
    return user


def enrollment_checks(browser, root, issuer, admin, inbox, password):
    origin = issuer.base.removesuffix("/api/v3/")
    enroll_social(
        browser,
        root,
        issuer,
        admin,
        inbox,
        password,
        "google",
        "alias-social@gmail.com",
        {
            "id": "social-alias",
            "email": "alias-social@gmail.com",
            "verified_email": True,
        },
        True,
        alias="SocialAlias",
    )
    invited = enroll_social(
        browser,
        root,
        issuer,
        admin,
        inbox,
        password,
        "apple",
        "invited-social@gmail.com",
        {
            "sub": "relay-invited",
            "email": "guest@privaterelay.appleid.com",
            "email_verified": True,
            "is_private_email": True,
        },
        True,
    )
    # The portal shows only the linked method for an Apple-only invitation.
    page = browser.new_page(locale="en-US")
    page.goto(admin + "/portal/account")
    page.get_by_role("link", name="Sign in", exact=True).click()
    page.get_by_role("button", name="Continue with Apple", exact=True).wait_for()
    assert callback(page, root, origin, "apple", {"sub": "relay-invited"}) == 302
    page.wait_for_url(admin + "/portal/account")
    page.get_by_text(invited["email"], exact=True).wait_for()
    assert page.get_by_role("listitem").all_text_contents() == ["Apple"]
    page.context.close()
    print("Portal Apple-only account and sign-in methods passed", flush=True)
    page = signin(browser, origin)
    assert (
        callback(
            page,
            root,
            origin,
            "google",
            {"id": "gmail-invited", "email": invited["email"], "verified_email": True},
        )
        == 302
    )
    same_account(page, origin, invited["uid"])
    print("Automatic Gmail link to verified invitation passed", flush=True)
    applicant = enroll_social(
        browser,
        root,
        issuer,
        admin,
        inbox,
        password,
        "google",
        "request-social@example.org",
        {
            "id": "request-social",
            "email": "request-social@example.org",
            "verified_email": True,
        },
        False,
    )

    from portal_login import sign_in_portal

    page = sign_in_portal(
        browser,
        admin
        + "/admin/requests?review="
        + applicant["attributes"]["crystal_review"]["id"],
        password,
    )
    row = page.get_by_role("article", name=applicant["email"])
    row.get_by_role("button", name="Approve").click()
    row.get_by_role("button", name="Confirm").click()
    page.get_by_text("Access approved", exact=False).first.wait_for()
    page.context.close()
    page = signin(browser, origin)
    assert (
        callback(
            page,
            root,
            origin,
            "google",
            {
                "id": "request-social",
                "email": applicant["email"],
                "verified_email": True,
            },
        )
        == 302
    )
    same_account(page, origin, applicant["uid"])
    print("Approved social applicant signed in", flush=True)
    relay = {
        "sub": "second-relay",
        "email": "alt@privaterelay.appleid.com",
        "email_verified": True,
        "is_private_email": True,
    }
    page = signin(browser, origin)
    assert callback(page, root, origin, "apple", relay) == 302
    page.locator("input[name=account_address]").fill(applicant["email"])
    # Exercise server enforcement even when client-side required validation
    # is disabled. A normal browser also blocks this submission locally.
    page.locator("input[name=relay_consent]").evaluate(
        "field => { field.required=false; field.form.noValidate=true; }"
    )
    page.locator("button[type=submit]:visible").click()
    page.get_by_text(
        "Unable to connect this sign-in method", exact=False
    ).first.wait_for()
    print("Missing relay consent refused", flush=True)
    page.context.close()
    page = signin(browser, origin)
    assert callback(page, root, origin, "apple", relay) == 302
    page.locator("input[name=account_address]").fill(applicant["email"])
    page.locator("input[name=relay_consent]").check()
    page.locator("button[type=submit]:visible").click()
    verify_code(page, inbox, applicant["email"])
    same_account(page, origin, applicant["uid"])
    print("Apple relay consent and proof of original mailbox passed", flush=True)


def social_grants(root, origin, client, local):
    from authentik_browser import grant
    from base64 import urlsafe_b64decode

    def subject(tokens):
        return json.loads(
            urlsafe_b64decode(tokens["access_token"].split(".")[1] + "===")
        )["sub"]

    for provider, claims in [
        (
            "google",
            {
                "id": "google-guest",
                "email": "changed@example.org",
                "verified_email": True,
            },
        ),
        ("apple", {"sub": "apple-guest"}),
    ]:

        def authenticate(page):
            page.get_by_role(
                "button", name="Continue with " + provider.title(), exact=True
            ).wait_for()
            assert callback(page, root, origin, provider, claims) == 302

        tokens = grant(origin, client, None, None, authenticate=authenticate)
        assert subject(tokens) == subject(local)
        reply = requests.post(
            origin + "/application/o/token/",
            data={
                "grant_type": "refresh_token",
                "client_id": client,
                "refresh_token": tokens["refresh_token"],
            },
            timeout=15,
        )
        reply.raise_for_status()
        renewed = reply.json()
        assert subject(renewed) == subject(local)
        print(
            provider,
            "OAuth PKCE callback, shared subject and refresh passed",
            flush=True,
        )
    return renewed
