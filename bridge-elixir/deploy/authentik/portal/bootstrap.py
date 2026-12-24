"""One-time portal sign-in bootstrap using Authentik's public operator API."""

import argparse
import os
from pathlib import Path
import secrets
import sys
import time
from urllib.parse import urlsplit

import requests


class Issuer:
    def __init__(self, origin: str, token: str, ca: str | bool = True):
        url = urlsplit(origin)
        if (
            url.scheme != "https"
            or not url.hostname
            or url.username is not None
            or url.path not in ("", "/")
            or url.query
            or url.fragment
            or not token
        ):
            raise ValueError("Provide the HTTPS Authentik origin and bootstrap token")
        self.base = origin.rstrip("/") + "/api/v3/"
        self.session = requests.Session()
        self.session.trust_env = False
        self.session.verify = ca
        self.session.headers["Authorization"] = f"Bearer {token}"

    def api(self, path, data=None, *, params=None):
        res = self.session.request(
            "GET" if data is None else "POST",
            self.base + path,
            json=data,
            params=params,
            timeout=20,
            allow_redirects=False,
        )
        if not 200 <= res.status_code < 300:
            raise RuntimeError(
                f"Authentik {path.split('/')[0]} operation failed ({res.status_code})"
            )
        return res.json() if res.content else None

    def one(self, path, field, value):
        result = self.api(path, params={field: value})
        if result["pagination"]["count"] != 1 or result["results"][0][field] != value:
            raise ValueError(f"Expected exactly one matching {path} record")
        return result["results"][0]


def wait_for_blueprints(issuer: Issuer, timeout: int = 360) -> None:
    """The worker discovers blueprints asynchronously, sometimes before defaults."""
    deadline = time.monotonic() + timeout
    for path in (
        "custom/crystal-bridge.yaml",
        "custom/crystal-lattice-login.yaml",
        "bridge-admin/portal.yaml",
        "bridge-admin/enrollment.yaml",
        "bridge-admin/operations.yaml",
    ):
        retry_at = 0
        while time.monotonic() < deadline:
            try:
                r = issuer.session.get(
                    issuer.base + "managed/blueprints/",
                    params={"path": path},
                    timeout=8,
                    allow_redirects=False,
                )
            except requests.exceptions.SSLError:
                raise
            except (requests.ConnectionError, requests.Timeout):
                time.sleep(2)
                continue
            if r.status_code == 200:
                rows = [
                    row
                    for row in r.json()["results"]
                    if row["path"] == path and row["enabled"]
                ]
                if len(rows) == 1:
                    row = rows[0]
                    if row["status"] == "successful":
                        print("Applied", path, flush=True)
                        break
                    if row["status"] == "error" and time.monotonic() >= retry_at:
                        issuer.api("managed/blueprints/" + row["pk"] + "/apply/", {})
                        retry_at = time.monotonic() + 15
            elif r.status_code not in (401, 403, 502, 503, 504):
                raise RuntimeError(f"Blueprint readiness failed ({r.status_code})")
            time.sleep(2)
        else:
            raise RuntimeError(f"Check the deployment token and blueprint {path}")


def provision(issuer: Issuer, username: str) -> str:
    """Return a new service token. Never adopt an existing service account or role."""
    operator = issuer.one("core/users/", "username", username)
    if (
        operator["type"] not in ("internal", "external")
        or operator["is_superuser"]
        or not operator["is_active"]
    ):
        raise ValueError("Choose an active human operator without superuser access")
    group = issuer.one("core/groups/", "name", "bridge-administrators")
    if group["is_superuser"] or group["parents"] or group["roles"]:
        raise ValueError("Expected an isolated administrator group")
    group_id = group["pk"]
    identifier = "bridge-portal-" + secrets.token_hex(8)
    role = issuer.api("rbac/roles/", {"name": identifier})["pk"]
    issuer.api(
        f"rbac/permissions/assigned_by_roles/{role}/assign/",
        {
            "permissions": ["authentik_core.view_group"],
            "model": "authentik_core.group",
            "object_pk": group_id,
        },
    )
    account = issuer.api(
        "core/users/",
        {
            "username": identifier,
            "name": "Bridge portal membership reader",
            "type": "service_account",
            "path": "service-accounts/bridge",
        },
    )
    if (
        account["is_superuser"]
        or account["groups"]
        or account["roles"]
        or account["type"] != "service_account"
    ):
        raise ValueError("Unexpected permissions on new portal service identity")
    issuer.api(f"rbac/roles/{role}/add_user/", {"pk": account["pk"]})
    issuer.api(
        "core/tokens/",
        {
            "identifier": identifier,
            "user": account["pk"],
            "intent": "api",
            "expiring": False,
        },
    )
    token = issuer.api(f"core/tokens/{identifier}/view_key/")["key"]
    limited = Issuer(issuer.base.removesuffix("/api/v3/"), token, issuer.session.verify)
    if limited.one("core/groups/", "name", "bridge-administrators")["pk"] != group_id:
        raise ValueError("Unexpected group binding")
    if operator["pk"] not in group["users"]:
        issuer.api(f"core/groups/{group_id}/add_user/", {"pk": operator["pk"]})
    members = limited.one("core/groups/", "name", "bridge-administrators")["users_obj"]
    if not any(u["uid"] == operator["uid"] and u["is_active"] for u in members):
        raise RuntimeError("Operator membership could not be verified")
    return token


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--operator", required=True, help="Existing non-superuser username"
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="New private environment file outside the repository",
    )
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(Path(__file__).resolve().parents[4]):
        parser.error("Choose an output path outside the repository")
    issuer = Issuer(
        os.environ["AUTHENTIK_URL"],
        os.environ["AUTHENTIK_BOOTSTRAP_TOKEN"],
        os.environ.get("BRIDGE_ADMIN_CA_FILE", True),
    )
    wait_for_blueprints(issuer)
    with os.fdopen(
        os.open(args.output, os.O_EXCL | os.O_CREAT | os.O_WRONLY, 0o600), "w"
    ) as stream:
        token = provision(issuer, args.operator)
        stream.write("BRIDGE_ADMIN_API_TOKEN=" + token + "\n")
    print("Created a portal membership reader. Keep the output file private.")


if __name__ == "__main__":
    try:
        main()
    except (
        requests.RequestException,
        ValueError,
        RuntimeError,
        OSError,
        KeyError,
    ) as exc:
        sys.exit(
            f"Bootstrap failed ({type(exc).__name__}). Check the issuer and completed setup steps before retrying."
        )
