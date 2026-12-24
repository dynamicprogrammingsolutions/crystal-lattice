"""Server-owned authorization-code inputs for the Desktop loopback receiver."""

import base64
import hashlib
import secrets
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit


PORTS = [1455, 1457]
PATH = "/auth/callback"


def declaration(
    plugin: str, foreground: dict[str, Any], disabled: bool, reason: str | None
) -> dict[str, Any]:
    return {
        "ui_type": "application_browser_auth",
        "id": "bridge_login",
        "label": "Log in to bridge",
        "disabled": disabled,
        **({"disabled_reason": reason} if reason else {}),
        "start": {
            "action_id": "browser_login_start",
            "result_condition": {"path": "auth_status.state", "eq": "pending"},
        },
        "foreground": foreground,
        "authorization_url_path": "authorization_url",
        "callback": {"plugin": plugin, "action_id": "browser_login_callback"},
        "loopback_receiver": {
            "owner": "ui",
            "bind_host": "127.0.0.1",
            "advertised_host": "localhost",
            "ports": PORTS,
            "path": PATH,
            "bind_before_start": True,
            "redirect_uri_param": "redirect_uri",
            "one_shot": True,
        },
        "presentation": {
            "macos": {"kind": "default_system_browser"},
            "ios": {
                "kind": "as_web_authentication_session",
                "prefers_ephemeral": False,
            },
            "android": {"kind": "custom_tabs"},
        },
    }


def authorization(
    endpoint: str, redirect_uri: str | None, client_id: str, scope: str
) -> tuple[str, dict[str, str]]:
    if redirect_uri is None or redirect_uri not in [
        f"http://localhost:{port}{PATH}" for port in PORTS
    ]:
        raise ValueError("bridge_auth_invalid_redirect")
    verifier = secrets.token_urlsafe(48)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .decode()
        .rstrip("=")
    )
    state = secrets.token_urlsafe(32)
    url = (
        endpoint
        + ("&" if "?" in endpoint else "?")
        + urlencode(
            {
                "response_type": "code",
                # Authentik decides whether this request reused a browser session.
                **(
                    {}
                    if urlsplit(endpoint).path == "/application/o/authorize/"
                    else {"prompt": "consent"}
                ),
                "client_id": client_id,
                "scope": scope,
                "redirect_uri": redirect_uri,
                "state": state,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
            }
        )
    )
    return url, {
        "redirect_uri": redirect_uri,
        "oauth_state": state,
        "verifier": verifier,
    }


class AuthorizationFailure(Exception):
    """A valid terminal OAuth response for the pending login."""


def callback_code(attempt: dict[str, Any], redirect_url: object) -> str:
    if (
        not isinstance(redirect_url, str)
        or len(redirect_url) > 16384
        or "#" in redirect_url
    ):
        raise ValueError("bridge_auth_invalid_callback")
    if redirect_url.partition("?")[0] != attempt["redirect_uri"]:
        raise ValueError("bridge_auth_invalid_callback")
    query = parse_qs(
        urlsplit(redirect_url).query, keep_blank_values=True, max_num_fields=16
    )
    states = query.get("state", [])
    if len(states) != 1 or not secrets.compare_digest(
        states[0].encode(), attempt["oauth_state"].encode()
    ):
        raise ValueError("bridge_auth_invalid_callback")
    codes = query.get("code", [])
    if "iss" in query and query["iss"] != [attempt["issuer"]]:
        raise ValueError("bridge_auth_invalid_callback")
    errors = query.get("error", [])
    if len(errors) == 1 and errors[0] and not codes:
        raise AuthorizationFailure(
            "access_denied" if errors[0] == "access_denied" else "authorization_failed"
        )
    if len(codes) != 1 or not codes[0] or errors:
        raise ValueError("bridge_auth_invalid_callback")
    return codes[0]
