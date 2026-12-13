"""Identity and Authentik's public account-switch entry point."""

import base64
import json
from typing import Any, Callable
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit


def identity(credential: dict[str, Any] | None) -> dict[str, str] | None:
    if not credential:
        return None
    if credential.get("identity"):
        return credential["identity"]
    # Migration: the private store contains grants obtained by this application.
    try:
        payload = credential["access_token"].split(".")[1]
        claims = json.loads(
            base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4))
        )
        if claims["iss"] != credential["issuer"] or not isinstance(claims["sub"], str):
            return None
        return {
            "sub": claims["sub"],
            "name": claims.get("preferred_username")
            or claims.get("name")
            or claims["sub"],
        }
    except (KeyError, ValueError, IndexError, TypeError):
        return None


def fresh_url(url: str, authorization_endpoint: str, read: Callable) -> str:
    """Use Authentik's configured user-switch flow; other issuers use OIDC prompt."""
    endpoint = urlsplit(authorization_endpoint)
    if endpoint.path != "/application/o/authorize/":
        target = urlsplit(url)
        query = [
            (key, value) for key, value in parse_qsl(target.query) if key != "prompt"
        ]
        query.append(("prompt", "login consent"))
        return urlunsplit(target._replace(query=urlencode(query)))
    origin = f"{endpoint.scheme}://{endpoint.netloc}"
    brand = read("GET", origin + "/api/v3/core/brands/current/")
    slug = brand.get("flow_user_switch")
    if (
        not isinstance(slug, str)
        or not slug
        or any(
            c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
            for c in slug
        )
    ):
        raise ValueError("bridge_auth_user_switch_flow_required")
    target = urlsplit(url)
    if (target.scheme, target.netloc) != (endpoint.scheme, endpoint.netloc):
        raise ValueError("bridge_auth_invalid_login_origin")
    return (
        origin
        + "/if/flow/"
        + slug
        + "/?"
        + urlencode(
            {"next": target.path + ("?" + target.query if target.query else "")}
        )
    )
