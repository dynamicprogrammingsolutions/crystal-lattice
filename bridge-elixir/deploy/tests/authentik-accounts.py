#!/usr/bin/env python3
"""Prepare disposable users through Authentik's public API and real PKCE flow."""

import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import secrets
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit

import requests


class AuthorizationDenied(RuntimeError):
    """The provider rejected the current account's application access."""


def checked(session, method, url, **kwargs):
    response = session.request(method, url, timeout=30, **kwargs)
    if not response.ok:
        raise RuntimeError(
            f"{method} {urlsplit(url).path}: HTTP {response.status_code}"
        )
    return response


def flow_step(session, base, slug, query="", data=None):
    headers = {"Referer": f"{base}/if/flow/{slug}/?{query}"}
    if data is not None:
        csrf = session.cookies.get("authentik_csrf")
        if csrf:
            headers["X-authentik-csrf"] = csrf
    return checked(
        session,
        "GET" if data is None else "POST",
        f"{base}/api/v3/flows/executor/{slug}/",
        params={"query": query},
        headers=headers,
        **({} if data is None else {"json": data}),
    ).json()


def authorization_code(session, base, client):
    discovery = checked(
        session,
        "GET",
        f"{base}/application/o/crystal-bridge/.well-known/openid-configuration",
    ).json()
    verifier = secrets.token_urlsafe(48)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .decode()
        .rstrip("=")
    )
    state = secrets.token_urlsafe(24)
    callback = "http://localhost:1455/auth/callback"
    target = (
        discovery["authorization_endpoint"]
        + "?"
        + urlencode(
            {
                "response_type": "code",
                "client_id": client,
                "redirect_uri": callback,
                "scope": "openid profile email offline_access",
                "state": state,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            }
        )
    )
    for _ in range(12):
        if target.startswith(callback + "?"):
            query = parse_qs(urlsplit(target).query)
            if query.get("state") != [state] or "code" not in query:
                raise RuntimeError("OAuth callback lacks the expected state/code")
            return checked(
                session,
                "POST",
                discovery["token_endpoint"],
                data={
                    "grant_type": "authorization_code",
                    "client_id": client,
                    "redirect_uri": callback,
                    "code": query["code"][0],
                    "code_verifier": verifier,
                },
            ).json()
        parts = urlsplit(target)
        if parts.netloc != urlsplit(base).netloc:
            raise RuntimeError("Unexpected cross-origin authorization redirect")
        if parts.path.startswith("/if/flow/"):
            slug = parts.path.strip("/").split("/")[-1]
            # Load the same shell a browser uses so Authentik issues its CSRF cookie.
            checked(session, "GET", target)
            result = flow_step(session, base, slug, parts.query)
            if result.get("component") == "ak-stage-access-denied":
                raise AuthorizationDenied("Application authorization denied")
            if result.get("component") == "ak-stage-consent":
                result = flow_step(
                    session,
                    base,
                    slug,
                    parts.query,
                    data={"component": "ak-stage-consent", "token": result["token"]},
                )
            if result.get("component") != "xak-flow-redirect":
                raise RuntimeError(
                    f"Authorization did not complete: {result.get('component')}"
                )
            target = urljoin(base, result["to"])
        else:
            response = checked(session, "GET", target, allow_redirects=False)
            if "Request has been denied." in response.text:
                raise AuthorizationDenied("Application authorization denied")
            if "Location" not in response.headers:
                raise RuntimeError("Authorization endpoint did not redirect")
            target = urljoin(base, response.headers["Location"])
    raise RuntimeError("Authorization redirect limit reached")


def login(base, username, password):
    session = requests.Session()
    session.headers["Accept-Language"] = "en"
    flow_step(session, base, "default-authentication-flow")
    result = flow_step(
        session, base, "default-authentication-flow", data={"uid_field": username}
    )
    if result.get("component") != "ak-stage-password":
        raise RuntimeError("Expected the real password challenge")
    result = flow_step(
        session, base, "default-authentication-flow", data={"password": password}
    )
    if result.get("component") != "xak-flow-redirect":
        raise RuntimeError("Local-password login did not complete")
    return session


def save_private(path, value):
    with open(
        path, "w", opener=lambda name, flags: os.open(name, flags, 0o600)
    ) as stream:
        json.dump(value, stream)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "refresh", "cleanup"])
    parser.add_argument("--url", required=True)
    parser.add_argument("--admin-token-file", type=Path, required=True)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--client-id", default="crystal-bridge-public")
    parser.add_argument(
        "--browser", action="store_true", help="Use Chromium for enrollment and PKCE"
    )
    args = parser.parse_args()
    base = args.url.rstrip("/")
    if not (
        base.startswith("https://")
        or urlsplit(base).hostname in ("127.0.0.1", "localhost")
    ):
        parser.error("Use HTTPS; HTTP is allowed only for a local fixture")
    admin = requests.Session()
    admin.headers["Authorization"] = (
        "Bearer " + args.admin_token_file.read_text().strip()
    )
    api = base + "/api/v3/"
    directory = args.directory
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    manifest_path = directory / "accounts.json"

    if args.action == "refresh":
        tokens_path = directory / "tokens.json"
        tokens = json.loads(tokens_path.read_text())
        discovery = checked(
            requests.Session(),
            "GET",
            f"{base}/application/o/crystal-bridge/.well-known/openid-configuration",
        ).json()
        for account in ("owner", "other"):
            tokens[account] = checked(
                requests.Session(),
                "POST",
                discovery["token_endpoint"],
                data={
                    "grant_type": "refresh_token",
                    "client_id": args.client_id,
                    "refresh_token": tokens[account]["refresh_token"],
                },
            ).json()
            save_private(tokens_path, tokens)
        print("Both accounts refreshed through the provider token endpoint.")
        return

    if args.action == "cleanup":
        manifest = json.loads(manifest_path.read_text())
        for user in manifest["users"]:
            response = admin.get(api + f"core/users/{user['pk']}/", timeout=30)
            if response.status_code == 404:
                continue
            response.raise_for_status()
            if response.json()["username"] != user["username"]:
                raise RuntimeError("Fixture ownership changed; refusing deletion")
            checked(admin, "DELETE", api + f"core/users/{user['pk']}/")
        invite = admin.delete(
            api + f"stages/invitation/invitations/{manifest['invitation']}/", timeout=30
        )
        if invite.status_code not in (204, 404):
            raise RuntimeError("Fixture invitation cleanup failed")
        for key, route, field in (
            ("registration_flow", "flows/instances", "slug"),
            ("registration_stage", "stages/user_write", "name"),
        ):
            item = manifest.get(key)
            if not item:
                continue
            url = api + f"{route}/{item['pk']}/"
            response = admin.get(url, timeout=30)
            if response.status_code == 404:
                continue
            response.raise_for_status()
            if response.json()[field] != item[field]:
                raise RuntimeError("Fixture flow/stage ownership changed")
            checked(admin, "DELETE", url)
        print(
            "Removed only the recorded disposable accounts, invitation and registration flow."
        )
        return

    if manifest_path.exists():
        raise RuntimeError("Use a fresh directory; fixture state already exists")
    prefix = "cl175-" + secrets.token_hex(5)
    group = checked(
        admin, "GET", api + "core/groups/", params={"name": "bridge-users"}
    ).json()
    group_id = next(
        item["pk"] for item in group["results"] if item["name"] == "bridge-users"
    )
    flows = checked(
        admin,
        "GET",
        api + "flows/instances/",
        params={"slug": "crystal-bridge-invitation-enrollment"},
    ).json()
    flow_id = flows["results"][0]["pk"]
    manifest = {"users": [], "invitation": None}
    save_private(manifest_path, manifest)
    invitation = checked(
        admin,
        "POST",
        api + "stages/invitation/invitations/",
        json={"name": prefix, "flow": flow_id, "single_use": True, "expiring": False},
    ).json()
    invitation_id = invitation["pk"]
    manifest["invitation"] = invitation_id
    save_private(manifest_path, manifest)

    owner_name = prefix + "-invited"
    owner_password = secrets.token_urlsafe(24)
    query = urlencode({"itoken": invitation_id})
    session = requests.Session()
    slug = "crystal-bridge-invitation-enrollment"
    if args.browser:
        import authentik_browser

        authentik_browser.enroll(base, slug, query, owner_name, owner_password)
    else:
        result = flow_step(session, base, slug, query)
        if result.get("component") != "ak-stage-prompt":
            raise RuntimeError("Invitation did not reach enrollment")
        result = flow_step(
            session,
            base,
            slug,
            query,
            {
                "username": owner_name,
                "password": owner_password,
                "password_repeat": owner_password,
            },
        )
        if result.get("component") != "ak-stage-prompt":
            raise RuntimeError("Invitation did not reach the details prompt")
        result = flow_step(
            session,
            base,
            slug,
            query,
            {"name": owner_name, "email": owner_name + "@example.invalid"},
        )
    owners = checked(
        admin, "GET", api + "core/users/", params={"username": owner_name}
    ).json()["results"]
    owner = next(user for user in owners if user["username"] == owner_name)
    manifest["users"].append({"pk": owner["pk"], "username": owner_name})
    save_private(manifest_path, manifest)
    if not owner["is_active"] or group_id not in owner["groups"]:
        raise RuntimeError("Invitation did not grant active bridge membership")
    reused = flow_step(requests.Session(), base, slug, query)
    if reused.get("component") != "ak-stage-access-denied":
        raise RuntimeError("Consumed invitation was reusable")

    other_name = prefix + "-direct"
    other_password = secrets.token_urlsafe(24)
    other = checked(
        admin,
        "POST",
        api + "core/users/",
        json={
            "username": other_name,
            "name": other_name,
            "email": other_name + "@example.invalid",
            "is_active": True,
            "type": "external",
            "path": "users/bridge-test",
            "groups": [group_id],
        },
    ).json()
    manifest["users"].append({"pk": other["pk"], "username": other_name})
    save_private(manifest_path, manifest)
    checked(
        admin,
        "POST",
        api + f"core/users/{other['pk']}/set_password/",
        json={"password": other_password},
    )

    registration_slug = prefix + "-registration"
    registration = checked(
        admin,
        "POST",
        api + "flows/instances/",
        json={
            "name": registration_slug,
            "slug": registration_slug,
            "title": "Disposable registration acceptance",
            "designation": "enrollment",
            "authentication": "require_unauthenticated",
        },
    ).json()
    manifest["registration_flow"] = {
        "pk": registration["pk"],
        "slug": registration_slug,
    }
    save_private(manifest_path, manifest)
    stage_name = prefix + "-registration-write"
    write = checked(
        admin,
        "POST",
        api + "stages/user_write/",
        json={
            "name": stage_name,
            "user_creation_mode": "always_create",
            "create_users_as_inactive": False,
            "create_users_group": None,
            "user_type": "external",
            "user_path_template": "users/bridge-pending",
        },
    ).json()
    manifest["registration_stage"] = {"pk": write["pk"], "name": stage_name}
    save_private(manifest_path, manifest)
    existing = checked(
        admin, "GET", api + "stages/all/", params={"page_size": 100}
    ).json()
    stages = {row["name"]: row["pk"] for row in existing["results"]}
    for order, stage_id in (
        (10, stages["crystal-bridge-invitation-credentials"]),
        (15, stages["crystal-bridge-invitation-details"]),
        (20, write["pk"]),
        (100, stages["crystal-bridge-invitation-user-login"]),
    ):
        checked(
            admin,
            "POST",
            api + "flows/bindings/",
            json={"target": registration["pk"], "stage": stage_id, "order": order},
        )
    pending_name = prefix + "-registered"
    pending_password = secrets.token_urlsafe(24)
    pending_session = requests.Session()
    if args.browser:
        authentik_browser.enroll(
            base, registration_slug, "", pending_name, pending_password
        )
    else:
        flow_step(pending_session, base, registration_slug)
        flow_step(
            pending_session,
            base,
            registration_slug,
            data={
                "username": pending_name,
                "password": pending_password,
                "password_repeat": pending_password,
            },
        )
        flow_step(
            pending_session,
            base,
            registration_slug,
            data={"name": pending_name, "email": pending_name + "@example.invalid"},
        )
    pending = checked(
        admin, "GET", api + "core/users/", params={"username": pending_name}
    ).json()["results"][0]
    manifest["users"].append({"pk": pending["pk"], "username": pending_name})
    save_private(manifest_path, manifest)
    if not pending["is_active"] or group_id in pending["groups"]:
        raise RuntimeError("Self-registration unexpectedly granted bridge access")

    def grant(username, password, denied=False):
        if args.browser:
            return authentik_browser.grant(
                base, args.client_id, username, password, denied=denied
            )
        try:
            result = authorization_code(
                login(base, username, password), base, args.client_id
            )
        except AuthorizationDenied:
            if denied:
                return None
            raise
        if denied:
            raise RuntimeError("Unapproved registrant obtained a bridge token")
        return result

    grant(pending_name, pending_password, denied=True)
    checked(
        admin,
        "PATCH",
        api + f"core/users/{pending['pk']}/",
        json={"groups": [group_id]},
    )
    grant(pending_name, pending_password)
    owner_tokens = grant(owner_name, owner_password)
    other_tokens = grant(other_name, other_password)
    if args.browser:
        save_private(
            directory / "owner-login.json",
            {"username": owner_name, "password": owner_password},
        )
    save_private(
        directory / "tokens.json", {"owner": owner_tokens, "other": other_tokens}
    )
    print(
        "Invitation, single-use rejection, direct creation, registration/approval and real PKCE grants passed."
    )
    print("Credentials saved only in the private fixture directory.")


if __name__ == "__main__":
    try:
        main()
    except requests.RequestException:
        raise SystemExit(
            "Auth service HTTP request failed; credential-bearing URLs are omitted."
        ) from None
