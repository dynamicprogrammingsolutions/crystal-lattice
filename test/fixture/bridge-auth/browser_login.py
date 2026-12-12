"""Exercise the connection-scoped browser declaration over the public Python API."""

from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

import requests

from fixture import authentik_browser, eventually
from recovery import proxy


def check_browser_login(fixture):
    first = _sign_in(fixture)
    second = _sign_in(fixture)
    assert first != second, (
        "A subsequent logout must create a new notification occurrence"
    )


def _sign_in(
    fixture, *, page=None, account=None, logout=True, prompt=True, confirm=None
):
    base = fixture.state["baseUrl"]

    def action(action_id, **inputs):
        response = requests.post(
            base + "/actions",
            json={"plugin": "bridge_auth", "action_id": action_id, "inputs": inputs},
            timeout=30,
        )
        response.raise_for_status()
        result = response.json()
        if result.get("status") != "ok":
            raise AssertionError("Bridge action failed: " + action_id)
        return result["result"]

    def notice(include_terminal=False):
        response = requests.get(
            base + "/application/notifications",
            params={"include_terminal": include_terminal},
            timeout=5,
        )
        response.raise_for_status()
        return [
            r
            for r in response.json()["notifications"]
            if r["key"] == "bridge_auth:server_login"
        ]

    if logout:
        action("logout")
    initial = eventually(
        lambda: next((r for r in notice() if r["status"] == "pending"), None)
    )
    (button,) = initial["display"]["actions"]
    assert button["kind"] == "invoke_ui_element"
    elements = requests.get(base + "/application/ui-schema", timeout=5).json()[
        "elements"
    ]
    (element,) = [
        e
        for e in elements
        if (e["plugin"], e["id"], e["ui_type"])
        == (button["plugin"], button["element_id"], button["ui_type"])
    ]
    receiver = element["loopback_receiver"]
    callbacks = []

    class Callback(BaseHTTPRequestHandler):
        def do_GET(self):
            if urlsplit(self.path).path != receiver["path"]:
                self.send_error(404)
                return
            callbacks.append(self.path)
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    for port in receiver["ports"]:
        try:
            listener = HTTPServer((receiver["bind_host"], port), Callback)
            break
        except OSError:
            continue
    else:
        raise RuntimeError("No declared loopback port available")
    browser = authentik_browser()
    authority = f"http://{receiver['advertised_host']}:{port}"
    with listener:
        thread = Thread(target=listener.serve_forever, daemon=True)
        thread.start()
        try:
            started = action(
                element["start"]["action_id"], redirect_uri=authority + receiver["path"]
            )
            (pending,) = notice()
            assert (
                pending["id"] == initial["id"]
                and pending["revision"] > initial["revision"]
            )

            def complete(page):
                page.goto(started["authorization_url"])
                if prompt:
                    credentials = account or json.loads(
                        (fixture.directory / "accounts/owner-login.json").read_text()
                    )
                    browser.sign_in(page, **credentials)
                page.wait_for_url(authority + receiver["path"] + "?**")

            if page is not None:
                complete(page)
            else:
                with browser.page_session(
                    fixture.state["authUrl"], "application browser login"
                ) as disposable_page:
                    complete(disposable_page)
        finally:
            listener.shutdown()
            thread.join()
    (callback,) = callbacks
    result = action(
        element["callback"]["action_id"],
        login_id=started["auth_status"]["login_id"],
        redirect_url=authority + callback,
    )
    if confirm is not None:
        assert result["auth_status"]["state"] == "confirmation_required"
        assert result["auth_status"]["confirmation_name"]
        saved_before = fixture.credential()
        assert "staged_credential" not in result
        result = action(
            "confirm_login", login_id=started["auth_status"]["login_id"], accept=confirm
        )
        if not confirm:
            assert result["auth_status"]["state"] == "canceled"
            assert fixture.credential().get("identity") == saved_before.get("identity")
            return initial["id"]
    assert result["auth_status"]["state"] == "authenticated"
    assert not notice()
    assert any(
        r["id"] == initial["id"] and r["status"] == "resolved" for r in notice(True)
    )
    eventually(lambda: proxy(fixture, fixture.state["serverId"]), timeout=60)
    return initial["id"]


def check_login_policy(fixture):
    """Use a warm browser and real grants for repeated switching and recovery."""
    import secrets
    from datetime import datetime, timedelta, timezone
    from fixture import save

    fixture.stop_backend()
    fixture.start_backend()
    base = fixture.state["authUrl"]
    values = dict(
        line.split("=", 1)
        for line in (fixture.directory / "runtime.env").read_text().splitlines()
        if "=" in line
    )
    admin = requests.Session()
    admin.headers["Authorization"] = "Bearer " + values["AUTHENTIK_BOOTSTRAP_TOKEN"]

    def api(method, route, **kwargs):
        response = admin.request(
            method, base + "/api/v3/" + route, timeout=30, **kwargs
        )
        response.raise_for_status()
        return response.json() if response.content else None

    group = api("GET", "core/groups/", params={"name": "bridge-users"})["results"][0]
    account = {
        "username": "second-" + secrets.token_hex(4),
        "password": secrets.token_urlsafe(24),
    }
    user = api(
        "POST",
        "core/users/",
        json={
            "username": account["username"],
            "name": "Bob",
            "is_active": True,
            "groups": [group["pk"]],
        },
    )
    api(
        "POST",
        f"core/users/{user['pk']}/set_password/",
        json={"password": account["password"]},
    )
    owner = json.loads((fixture.directory / "accounts/owner-login.json").read_text())
    discovery = requests.get(
        fixture.state["issuer"] + ".well-known/openid-configuration", timeout=10
    ).json()

    def lose_grant():
        credential = fixture.credential()
        response = requests.post(
            discovery["revocation_endpoint"],
            data={
                "client_id": credential["client_id"],
                "token": credential["refresh_token"],
                "token_type_hint": "refresh_token",
            },
            timeout=10,
        )
        response.raise_for_status()
        credential["expires_at"] = (
            datetime.now(timezone.utc) - timedelta(seconds=1)
        ).isoformat()
        save(Path(fixture.state["credential"]), credential)
        eventually(lambda: fixture.status()["state"] == "expired", timeout=45)
        fixture.wait_for_sign_in_required()

    with authentik_browser().page_session(
        base, "persistent browser login policy"
    ) as page:
        _sign_in(fixture, page=page, account=account)
        _sign_in(fixture, page=page, account=owner)
        _sign_in(fixture, page=page, account=owner)
        print("Repeated explicit logout and account switching required credentials.")
        lose_grant()
        _sign_in(fixture, page=page, logout=False, prompt=False)
        print("Recovery used the existing browser session without credentials.")
        page.goto(base + "/if/flow/crystal-bridge-authentication/?next=/if/user/")
        authentik_browser().sign_in(page, **account)
        page.wait_for_url(base + "/if/user/**")
        page.wait_for_load_state("networkidle")
        lose_grant()
        _sign_in(fixture, page=page, logout=False, prompt=False, confirm=False)
        _sign_in(fixture, page=page, logout=False, prompt=False, confirm=True)
        assert fixture.credential()["identity"]["name"] == "Bob"
        print(
            "Different-account recovery preserved the old profile on cancel and changed it only on confirmation."
        )
        page.context.clear_cookies()
        lose_grant()
        _sign_in(fixture, page=page, account=account, logout=False)
        print("Recovery with an expired browser session asked for credentials.")
        _sign_in(fixture, page=page, account=owner)
        from device_login import check_device_login

        check_device_login(fixture, page, owner, account)
    api("DELETE", f"core/users/{user['pk']}/")
