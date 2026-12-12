"""Bridge account authentication application plugin."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import tempfile
import threading
import uuid
from typing import Any
from urllib.parse import urlsplit, urlunsplit

from . import browser, login_policy
from agent_app.notifications import NotificationTransitionError
from agent_terminal_app.bridge_login_notification import publish_bridge_login_state

import certifi
import requests
from filelock import FileLock

from agent_terminal_app.bridge_auth_registry import (
    BridgeCredential,
    retry_delay,
    register_access_token_provider,
    unregister_access_token_provider,
)


_DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"
_DEFAULT_CREDENTIAL_PATH = "auth/bridge-oauth.json"
_DEFAULT_TIMEOUT_SECONDS = 20.0
_DEFAULT_REFRESH_MARGIN_SECONDS = 60


class BridgeAuthRequestError(RuntimeError):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(f"bridge_auth_{code}")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value:
        return None
    text = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.astimezone(timezone.utc)


def _refresh_margin(lifetime: float) -> float:
    return min(_DEFAULT_REFRESH_MARGIN_SECONDS, max(1.0, lifetime / 5))


def _bridge_http_base(bridge_url: str) -> str:
    parsed = urlsplit(bridge_url if "://" in bridge_url else f"https://{bridge_url}")
    scheme = {"ws": "http", "wss": "https"}.get(parsed.scheme, parsed.scheme)
    if scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("bridge_url must be an HTTP(S) or WS(S) URL")
    path = parsed.path.rstrip("/")
    for suffix in ("/ws/websocket", "/ws"):
        if path.endswith(suffix):
            path = path[: -len(suffix)]
            break
    return urlunsplit((scheme, parsed.netloc, path, "", "")).rstrip("/")


def _request_json(
    method: str,
    url: str,
    *,
    data: dict[str, Any] | None = None,
    timeout: float = _DEFAULT_TIMEOUT_SECONDS,
    access_token: str | None = None,
) -> dict[str, Any]:
    response = requests.request(
        method,
        url,
        data=data,
        headers={
            "Accept": "application/json",
            **({"Authorization": "Bearer " + access_token} if access_token else {}),
        },
        timeout=timeout,
        allow_redirects=False,
        verify=os.environ.get("REQUESTS_CA_BUNDLE") or certifi.where(),
    )
    if response.status_code < 200 or response.status_code >= 300:
        error = None
        try:
            payload = response.json()
            if isinstance(payload, dict):
                error = payload.get("error")
        except Exception:
            pass
        classification = (
            (
                error
                if error
                in {
                    "invalid_grant",
                    "invalid_token",
                    "access_denied",
                    "invalid_client",
                    "temporarily_unavailable",
                    "server_error",
                }
                else "http_error"
            )
            if isinstance(error, str)
            else "http_error"
        )
        raise BridgeAuthRequestError(classification)
    payload = response.json()
    if not isinstance(payload, dict):
        raise RuntimeError("bridge_auth_invalid_response")
    return payload


class CredentialStore:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.pending_login = path.with_name(path.name + ".pending-login")
        self.history_path = path.with_name(path.name + ".history")
        self._lock = FileLock(str(path) + ".lock", mode=0o600)

    def transaction(self):
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        return self._lock

    def revision(self):
        try:
            info = self.path.stat()
            return info.st_ino, info.st_mtime_ns
        except FileNotFoundError:
            return None

    def owns_login(self, login_id: str) -> bool:
        try:
            return self.pending_login.read_text(encoding="ascii") == login_id
        except FileNotFoundError:
            return False

    def read(self) -> dict[str, Any] | None:
        with self.transaction():
            try:
                payload = json.loads(self.path.read_text(encoding="utf-8"))
            except FileNotFoundError:
                return None
            except Exception:
                return None
            return payload if isinstance(payload, dict) else None

    def write(self, payload: dict[str, Any]) -> None:
        with self.transaction():
            self.path.parent.mkdir(parents=True, exist_ok=True)
            if os.name != "nt":
                os.chmod(self.path.parent, 0o700)
            fd, name = tempfile.mkstemp(
                prefix=self.path.name + ".",
                suffix=".tmp",
                dir=str(self.path.parent),
            )
            temp_path = Path(name)
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    json.dump(payload, handle, sort_keys=True)
                    handle.flush()
                    os.fsync(handle.fileno())
                if os.name != "nt":
                    os.chmod(temp_path, 0o600)
                os.replace(temp_path, self.path)
            finally:
                temp_path.unlink(missing_ok=True)

    def history(self, issuer: str, client_id: str) -> dict[str, Any] | None:
        with self.transaction():
            credential = self.read()
            if (
                credential
                and credential.get("issuer") == issuer
                and credential.get("client_id") == client_id
            ):
                return {
                    "issuer": issuer,
                    "client_id": client_id,
                    "identity": login_policy.identity(credential),
                }
            try:
                history = json.loads(self.history_path.read_text())
                if (
                    history.get("issuer") == issuer
                    and history.get("client_id") == client_id
                ):
                    return history
            except (FileNotFoundError, ValueError, AttributeError):
                pass
            return None

    def save_login(self, credential: dict[str, Any]) -> None:
        with self.transaction():
            self.write(credential)
            history = {
                key: credential.get(key) for key in ("issuer", "client_id", "identity")
            }
            # Reuse the private, atomic writer for the token-free history sidecar.
            CredentialStore(self.history_path).write(history)

    def delete(self) -> None:
        with self.transaction():
            self.pending_login.unlink(missing_ok=True)
            self.path.unlink(missing_ok=True)
            self.history_path.unlink(missing_ok=True)


class BridgeAuthAppPlugin:
    name = "bridge_auth"
    version = "0.1.0"

    def __init__(self) -> None:
        self._lock = threading.RLock()

    def get_config_schema(self) -> dict[str, Any]:
        return {
            "bridge_auth": {
                "type": "object",
                "description": "Bridge account OAuth settings.",
            }
        }

    def init(self, app_config: dict[str, Any]) -> dict[str, Any]:
        application = app_config.get("application")
        application = application if isinstance(application, dict) else {}
        raw = application.get("bridge_auth")
        config = raw if isinstance(raw, dict) else {}
        bridge_url = application.get("bridge_url")
        if not isinstance(bridge_url, str) or not bridge_url.strip():
            bridge_url = ""
        config_dir = os.environ.get("CONFIG_DIR")
        root = Path(config_dir).expanduser() if config_dir else Path.cwd()
        raw_path = config.get("credentials_path")
        path = (
            Path(raw_path).expanduser()
            if isinstance(raw_path, str) and raw_path.strip()
            else root / _DEFAULT_CREDENTIAL_PATH
        )
        store = CredentialStore(path.absolute())
        state: dict[str, Any] = {
            "bridge_url": bridge_url.strip(),
            "config": config,
            "_store": store,
            "_attempt": None,
            "_last_status": self._credential_status(store.read()),
        }

        def provider() -> str | None:
            return self._current_access_token(state)

        state["_provider"] = provider
        register_access_token_provider(
            provider,
            lambda rejected: self._credential(state, rejected_token=rejected),
            store.revision,
        )
        return state

    def close(self, state: dict[str, Any]) -> None:
        store = state["_store"]
        with self._lock, store.transaction():
            self._stop_attempt(state)
            attempt = state.get("_attempt")
            if attempt and store.owns_login(attempt["login_id"]):
                store.pending_login.unlink()
        provider = state.get("_provider")
        if callable(provider):
            unregister_access_token_provider(provider)

    def get_actions(self, state: dict[str, Any]) -> list[dict[str, Any]]:
        _ = state
        return [
            {
                "id": "login_start",
                "label": "Log in to bridge",
                "description": "Start bridge account device authorization.",
                "inputs": {},
            },
            {
                "id": "browser_login_start",
                "label": "Start bridge browser login",
                "inputs": {"redirect_uri": {"type": "string", "required": True}},
            },
            {
                "id": "browser_login_callback",
                "label": "Complete bridge browser login",
                "inputs": {
                    "redirect_url": {"type": "string", "required": True},
                    "login_id": {"type": "string", "required": True},
                },
            },
            {
                "id": "confirm_login",
                "label": "Confirm bridge account",
                "inputs": {
                    "login_id": {"type": "string", "required": True},
                    "accept": {"type": "boolean", "required": True},
                },
            },
            {
                "id": "confirm_login_cli",
                "label": "Confirm bridge account in terminal",
                "inputs": {
                    "login_id": {"type": "string", "required": True},
                    "decision": {"type": "string", "required": True},
                },
            },
            {
                "id": "check_status",
                "label": "Show bridge login status",
                "description": "Poll or report bridge account login status.",
                "inputs": {"login_id": {"type": "string", "required": False}},
            },
            {
                "id": "cancel_login",
                "label": "Cancel bridge login",
                "description": "Cancel the current bridge login attempt.",
                "inputs": {"login_id": {"type": "string", "required": False}},
            },
            {
                "id": "refresh",
                "label": "Refresh bridge login",
                "description": "Refresh the saved bridge account credential.",
                "inputs": {},
            },
            {
                "id": "logout",
                "label": "Log out of bridge",
                "description": "Delete the saved bridge account credential.",
                "inputs": {},
            },
        ]

    def get_ui_elements(
        self,
        state: dict[str, Any],
        config: dict[str, Any] | None = None,
        context: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        _ = (config, context)
        disabled = not bool(state.get("bridge_url"))
        reason = "Configure application.bridge_url before bridge login."
        return [
            {
                "ui_type": "cli_command",
                "id": "bridge_login_cli",
                "label": "Log in to bridge",
                "description": "Log in to the configured bridge account.",
                "path": ["auth", "login", "bridge"],
                "scope": "application",
                "action_id": "login_start",
                "dialog": {"kind": "none"},
                "foreground": self._foreground_contract(),
                "browser": {
                    "auto_open_local": True,
                    "when": {
                        "result_path": "auth_status.state",
                        "equals": "pending",
                    },
                },
                "disabled": disabled,
                "disabled_reason": reason if disabled else None,
            },
            browser.declaration(
                self.name,
                self._foreground_contract(),
                disabled,
                reason if disabled else None,
            ),
            {
                "ui_type": "application_action",
                "id": "bridge_login",
                "browser_auth_element_id": "bridge_login",
                "label": "Log in to bridge",
                "icon": "log-in",
                "order": 10,
                "action_id": "login_start",
                "dialog": {"kind": "none"},
                "disabled": disabled,
                "disabled_reason": reason if disabled else None,
            },
            {
                "ui_type": "application_action",
                "id": "bridge_login_status",
                "label": "Bridge login status",
                "icon": "shield",
                "order": 11,
                "action_id": "check_status",
                "dialog": {"kind": "none"},
            },
            {
                "ui_type": "application_action",
                "id": "bridge_logout",
                "label": "Log out of bridge",
                "icon": "log-out",
                "order": 12,
                "action_id": "logout",
                "dialog": {"kind": "none"},
            },
        ]

    def get_commands(self, state: dict[str, Any]) -> list[dict[str, Any]]:
        _ = state
        return []

    def execute_action(
        self,
        app: Any,
        action_id: str,
        params: dict[str, Any],
        context: dict[str, Any] | None,
        state: dict[str, Any],
    ) -> dict[str, Any]:
        if action_id == "browser_login_start":
            return self._start_browser(state, params.get("redirect_uri"), app)
        if action_id == "browser_login_callback":
            return self._complete_browser(state, params, app)
        if action_id in {"confirm_login", "confirm_login_cli"}:
            status = self._confirm_login(state, params, app)
        elif action_id == "login_start":
            status = self._start_login(state, app)
        elif action_id == "check_status":
            status = self._check_status(state, params.get("login_id"))
        elif action_id == "cancel_login":
            status = self._cancel(state, params.get("login_id"))
        elif action_id == "refresh":
            status = self._saved_status(state, force_refresh=True)
        elif action_id == "logout":
            with self._lock:
                self._stop_attempt(state)
                state["_store"].delete()
                state["_attempt"] = None
                status = {"state": "logged_out", "login_id": None, "error": None}
        else:
            raise KeyError(f"Unknown bridge auth action {action_id!r}")
        if action_id == "logout" or (
            action_id == "cancel_login"
            and status.get("login_id") == (state.get("_attempt") or {}).get("login_id")
        ):
            publish_bridge_login_state(
                app,
                "authenticated"
                if self._saved_status(state)["state"] == "authenticated"
                else "sign_in_required",
            )
        state["_last_status"] = status
        return {
            "status": "ok",
            "auth_status": status,
            "display": self._display(status),
        }

    def _discovery(self, state: dict[str, Any]) -> tuple[str, str, str, dict[str, Any]]:
        bridge_url = state.get("bridge_url")
        if not isinstance(bridge_url, str) or not bridge_url:
            raise RuntimeError("bridge_auth_bridge_url_required")
        descriptor = _request_json(
            "GET",
            _bridge_http_base(bridge_url) + "/bridge/v1/authentication",
        )
        authentication = descriptor.get("authentication")
        if not isinstance(authentication, dict) or authentication.get("mode") != "oidc":
            raise RuntimeError("bridge_auth_oidc_not_enabled")
        issuer = authentication.get("issuer")
        client_id = authentication.get("client_id")
        scopes = authentication.get("scopes")
        if not isinstance(issuer, str) or not isinstance(client_id, str):
            raise RuntimeError("bridge_auth_invalid_descriptor")
        discovery = _request_json(
            "GET",
            issuer.rstrip("/") + "/.well-known/openid-configuration",
        )
        scope = " ".join(item for item in scopes or [] if isinstance(item, str))
        return issuer, client_id, scope, discovery

    def _start_browser(
        self, state: dict[str, Any], redirect_uri: str | None, app: Any
    ) -> dict[str, Any]:
        issuer, client_id, scope, discovery = self._discovery(state)
        if discovery.get("issuer") != issuer or not all(
            isinstance(discovery.get(key), str) and discovery[key]
            for key in ("authorization_endpoint", "token_endpoint")
        ):
            raise ValueError("bridge_auth_invalid_discovery")
        url, private = browser.authorization(
            discovery["authorization_endpoint"], redirect_uri, client_id, scope
        )
        previous = state["_store"].history(issuer, client_id)
        if previous is None:
            url = login_policy.fresh_url(
                url, discovery["authorization_endpoint"], _request_json
            )
        attempt = {
            **private,
            "previous_identity": (previous or {}).get("identity"),
            "userinfo_endpoint": discovery.get("userinfo_endpoint"),
            "app": app,
            "requires_user_code": False,
            "login_id": uuid.uuid4().hex,
            "state": "pending",
            "issuer": issuer,
            "client_id": client_id,
            "token_endpoint": discovery["token_endpoint"],
            "expires_at": _utcnow() + timedelta(minutes=10),
            "stop": threading.Event(),
        }
        store = state["_store"]
        with self._lock, store.transaction():
            self._stop_attempt(state)
            store.pending_login.write_text(attempt["login_id"], encoding="ascii")
            state["_attempt"] = attempt
            publish_bridge_login_state(app, "pending")
            threading.Thread(
                target=self._expire_browser,
                args=(state, attempt, app),
                daemon=True,
                name="bridge-browser-login",
            ).start()
            return {
                "status": "ok",
                "auth_status": self._public_attempt(attempt),
                "authorization_url": url,
            }

    def _expire_browser(
        self, state: dict[str, Any], attempt: dict[str, Any], app: Any
    ) -> None:
        if attempt["stop"].wait(
            max(0, (attempt["expires_at"] - _utcnow()).total_seconds())
        ):
            return
        store = state["_store"]
        with self._lock, store.transaction():
            if attempt["state"] == "pending" and store.owns_login(attempt["login_id"]):
                attempt["state"] = "expired"
                attempt.pop("staged_credential", None)
                self._resolve_confirmation(attempt)
                store.pending_login.unlink()
                publish_bridge_login_state(app, "sign_in_required")

    def _complete_browser(
        self, state: dict[str, Any], params: dict[str, Any], app: Any
    ) -> dict[str, Any]:
        store: CredentialStore = state["_store"]
        with self._lock, store.transaction():
            attempt = state.get("_attempt")
            if (
                not attempt
                or "verifier" not in attempt
                or attempt["state"] != "pending"
                or attempt["login_id"] != params.get("login_id")
                or not store.owns_login(attempt["login_id"])
                or attempt["expires_at"] <= _utcnow()
            ):
                raise ValueError("bridge_auth_inactive_attempt")
            code = browser.callback_code(attempt, params.get("redirect_url"))
            verifier = attempt.pop("verifier")
        try:
            tokens = _request_json(
                "POST",
                attempt["token_endpoint"],
                data={
                    "grant_type": "authorization_code",
                    "client_id": attempt["client_id"],
                    "code": code,
                    "code_verifier": verifier,
                    "redirect_uri": attempt["redirect_uri"],
                },
            )
            credential = self._login_credential(tokens, attempt)
        except Exception:
            with self._lock, store.transaction():
                if attempt["state"] == "pending" and store.owns_login(
                    attempt["login_id"]
                ):
                    attempt["state"] = "failed"
                    attempt["stop"].set()
                    store.pending_login.unlink()
                    publish_bridge_login_state(app, "sign_in_required")
            raise
        with self._lock, store.transaction():
            # Logout, replacement and expiry can all happen during the issuer round trip.
            if (
                attempt["state"] != "pending"
                or not store.owns_login(attempt["login_id"])
                or attempt["expires_at"] <= _utcnow()
            ):
                raise ValueError("bridge_auth_inactive_attempt")
            self._accept_credential(state, attempt, credential)
            return {"status": "ok", "auth_status": self._public_attempt(attempt)}

    def _start_login(self, state: dict[str, Any], app: Any = None) -> dict[str, Any]:
        issuer, client_id, scope, discovery = self._discovery(state)
        device_endpoint = discovery.get("device_authorization_endpoint")
        token_endpoint = discovery.get("token_endpoint")
        if not isinstance(device_endpoint, str) or not isinstance(token_endpoint, str):
            raise RuntimeError("bridge_auth_device_flow_unavailable")
        response = _request_json(
            "POST",
            device_endpoint,
            data={"client_id": client_id, "scope": scope},
        )
        device_code = response.get("device_code")
        verification_url = response.get("verification_uri_complete") or response.get(
            "verification_uri"
        )
        if not isinstance(device_code, str) or not isinstance(verification_url, str):
            raise RuntimeError("bridge_auth_invalid_device_response")
        previous = state["_store"].history(issuer, client_id)
        if previous is None:
            verification_url = login_policy.fresh_url(
                verification_url, discovery["authorization_endpoint"], _request_json
            )
        now = _utcnow()
        expires_in = self._positive_int(response.get("expires_in"), 600)
        interval = self._positive_int(response.get("interval"), 5)
        attempt = {
            "login_id": uuid.uuid4().hex,
            "state": "pending",
            "device_code": device_code,
            "previous_identity": (previous or {}).get("identity"),
            "userinfo_endpoint": discovery.get("userinfo_endpoint"),
            "app": app,
            "verification_url": verification_url,
            "user_code": response.get("user_code"),
            "requires_user_code": not bool(response.get("verification_uri_complete")),
            "expires_at": now + timedelta(seconds=expires_in),
            "stop": threading.Event(),
            "interval": interval,
            "client_id": client_id,
            "token_endpoint": token_endpoint,
            "issuer": issuer,
        }
        store: CredentialStore = state["_store"]
        with self._lock, store.transaction():
            self._stop_attempt(state)
            store.pending_login.write_text(attempt["login_id"], encoding="ascii")
            state["_attempt"] = attempt
            pending = self._public_attempt(attempt)
            threading.Thread(
                target=self._finish_login,
                args=(state, attempt),
                name="bridge-device-login",
                daemon=True,
            ).start()
        return pending

    def _stop_attempt(self, state: dict[str, Any]) -> None:
        with self._lock:
            attempt = state.get("_attempt")
            if attempt and attempt["state"] == "pending":
                attempt["state"] = "canceled"
                attempt["stop"].set()
                attempt.pop("staged_credential", None)
                self._resolve_confirmation(attempt)

    def _check_status(
        self, state: dict[str, Any], login_id: str | None = None
    ) -> dict[str, Any]:
        with self._lock:
            attempt = state.get("_attempt")
            if login_id and (not attempt or attempt["login_id"] != login_id):
                return {"login_id": login_id, "state": "canceled", "error": None}
            if (
                attempt
                and attempt["state"] == "pending"
                and not state["_store"].owns_login(attempt["login_id"])
            ):
                self._stop_attempt(state)
            if attempt and (login_id or attempt["state"] == "pending"):
                return self._public_attempt(attempt)
            return self._saved_status(state)

    def _finish_login(self, state: dict[str, Any], attempt: dict[str, Any]) -> None:
        store: CredentialStore = state["_store"]
        try:
            while attempt["state"] == "pending":
                remaining = (attempt["expires_at"] - _utcnow()).total_seconds()
                if attempt["stop"].wait(min(attempt["interval"], max(0, remaining))):
                    return
                if _utcnow() >= attempt["expires_at"]:
                    attempt.pop("staged_credential", None)
                    self._resolve_confirmation(attempt)
                    attempt.update(state="expired", error="device_code_expired")
                    return
                if not store.owns_login(attempt["login_id"]):
                    attempt.update(state="canceled", error=None)
                    return
                try:
                    self._poll_device(state, attempt)
                except (requests.Timeout, requests.ConnectionError):
                    attempt["interval"] = min(60, attempt["interval"] * 2)
        except Exception:
            attempt.update(state="failed", error="token_exchange_failed")
        finally:
            with store.transaction():
                if attempt["state"] != "pending":
                    attempt.pop("staged_credential", None)
                    self._resolve_confirmation(attempt)
                if store.owns_login(attempt["login_id"]):
                    store.pending_login.unlink()

    def _poll_device(self, state: dict[str, Any], attempt: dict[str, Any]) -> None:
        if attempt.get("staged_credential"):
            return
        response = requests.post(
            attempt["token_endpoint"],
            data={
                "grant_type": _DEVICE_GRANT,
                "device_code": attempt["device_code"],
                "client_id": attempt["client_id"],
            },
            headers={"Accept": "application/json"},
            timeout=_DEFAULT_TIMEOUT_SECONDS,
            allow_redirects=False,
            verify=os.environ.get("REQUESTS_CA_BUNDLE") or certifi.where(),
        )
        if response.status_code >= 500 or response.status_code == 429:
            attempt["interval"] = min(60, attempt["interval"] * 2)
            return
        payload = response.json() if response.content else {}
        payload = payload if isinstance(payload, dict) else {}
        error = payload.get("error")
        if response.status_code >= 400:
            if error == "authorization_pending":
                return
            if error == "slow_down":
                attempt["interval"] += 5
                return
            attempt["state"] = "failed"
            attempt["error"] = (
                error if isinstance(error, str) else "token_exchange_failed"
            )
            return
        credential = self._login_credential(payload, attempt)
        store: CredentialStore = state["_store"]
        with self._lock, store.transaction():
            # A different CLI can sign in or log out while the issuer responds.
            if store.owns_login(attempt["login_id"]) and attempt["state"] == "pending":
                self._accept_credential(state, attempt, credential)
            elif attempt["state"] == "pending":
                attempt["state"] = "canceled"
            attempt["error"] = None

    def _login_credential(self, payload, attempt):
        credential = self._credential_from_token_response(payload, attempt)
        endpoint = attempt.get("userinfo_endpoint")
        if endpoint:
            info = _request_json(
                "GET", endpoint, access_token=credential["access_token"]
            )
            if not isinstance(info.get("sub"), str) or not info["sub"]:
                raise ValueError("bridge_auth_identity_required")
            credential["identity"] = {
                "sub": info["sub"],
                "name": info.get("name")
                or info.get("preferred_username")
                or info["sub"],
            }
        return credential

    def _accept_credential(self, state, attempt, credential):
        previous = attempt.get("previous_identity")
        current = credential.get("identity")
        if previous and (not current or previous["sub"] != current["sub"]):
            if not current:
                raise ValueError("bridge_auth_identity_required")
            attempt["staged_credential"] = credential
            attempt["confirmation_name"] = current["name"]
            app = attempt.get("app")
            if app is not None and attempt.get("redirect_uri"):
                title = "Continue as " + current["name"] + "?"
                notice = app.create_application_notification(
                    {
                        "key": "bridge_auth:account_change:" + attempt["login_id"],
                        "source": {"plugin": self.name},
                        "title": title,
                        "display": {
                            "format": "text",
                            "presentation": "modal",
                            "title": title,
                            "body": "This server was signed in as "
                            + previous["name"]
                            + ". Confirm to use the account returned by your browser.",
                            "actions": [
                                {
                                    "kind": "run_action",
                                    "id": choice,
                                    "label": label,
                                    "plugin": self.name,
                                    "action_owner": "application",
                                    "action_id": "confirm_login",
                                    "fixed_params": {
                                        "login_id": attempt["login_id"],
                                        "accept": accept,
                                    },
                                }
                                for choice, label, accept in [
                                    ("continue", title[:-1], True),
                                    ("cancel", "Cancel", False),
                                ]
                            ],
                        },
                    }
                )
                attempt["confirmation_notice"] = notice["id"]
            return
        self._commit_login(state, attempt, credential)

    def _commit_login(self, state, attempt, credential):
        state["_store"].save_login(credential)
        attempt.pop("staged_credential", None)
        attempt["state"] = "authenticated"
        attempt["stop"].set()
        state["_store"].pending_login.unlink(missing_ok=True)
        self._resolve_confirmation(attempt)
        publish_bridge_login_state(attempt.get("app"), "authenticated")

    @staticmethod
    def _resolve_confirmation(attempt):
        notice = attempt.pop("confirmation_notice", None)
        if notice and attempt.get("app") is not None:
            try:
                attempt["app"].resolve_application_notification(notice)
            except NotificationTransitionError:
                # Dismissing a confirmation must not make cancellation or expiry fail.
                pass

    def _confirm_login(self, state, params, app):
        store = state["_store"]
        with self._lock, store.transaction():
            attempt = state.get("_attempt")
            if (
                not attempt
                or attempt["login_id"] != params.get("login_id")
                or attempt["state"] != "pending"
                or not store.owns_login(attempt["login_id"])
                or attempt["expires_at"] <= _utcnow()
                or not attempt.get("staged_credential")
            ):
                raise ValueError("bridge_auth_inactive_attempt")
            if (
                params.get("accept") is True
                or params.get("decision", "").strip().lower() == "yes"
            ):
                self._commit_login(state, attempt, attempt["staged_credential"])
            else:
                self._cancel(state, attempt["login_id"])
                publish_bridge_login_state(app, "sign_in_required")
            return self._public_attempt(attempt)

    def _cancel(
        self, state: dict[str, Any], login_id: str | None = None
    ) -> dict[str, Any]:
        with self._lock:
            attempt = state.get("_attempt")
            if login_id and (not attempt or attempt["login_id"] != login_id):
                return {"login_id": login_id, "state": "canceled", "error": None}
            if isinstance(attempt, dict) and attempt.get("state") == "pending":
                store: CredentialStore = state["_store"]
                with store.transaction():
                    if store.owns_login(attempt["login_id"]):
                        store.pending_login.unlink()
                self._stop_attempt(state)
                attempt["error"] = None
                return self._public_attempt(attempt)
        return self._credential_status(state["_store"].read())

    def _current_access_token(
        self,
        state: dict[str, Any],
        *,
        force_refresh: bool = False,
    ) -> str | None:
        return self._credential(state, force_refresh=force_refresh).token

    def _credential(
        self,
        state: dict[str, Any],
        *,
        rejected_token: str | None = None,
        force_refresh: bool = False,
    ) -> BridgeCredential:
        store: CredentialStore = state["_store"]
        with self._lock, store.transaction():
            credential = store.read()
            if not credential:
                return BridgeCredential()
            expires = _parse_time(credential.get("expires_at"))
            obtained = _parse_time(credential.get("obtained_at"))
            if expires is None or credential.get("refresh_denied"):
                return BridgeCredential()
            margin = _DEFAULT_REFRESH_MARGIN_SECONDS
            if obtained:
                margin = _refresh_margin((expires - obtained).total_seconds())
            remaining = (expires - _utcnow()).total_seconds()
            token = credential.get("access_token")
            if not isinstance(token, str) or not token:
                token = None
            retry_at = _parse_time(credential.get("refresh_retry_at"))
            if retry_at and retry_at > _utcnow():
                return BridgeCredential(
                    token if remaining > 0 and token != rejected_token else None,
                    "identity_provider_unavailable",
                    (retry_at - _utcnow()).total_seconds(),
                )
            if (
                token
                and remaining > margin
                and not force_refresh
                and token != rejected_token
            ):
                return BridgeCredential(token, "available", remaining - margin)
            if not all(
                isinstance(credential.get(k), str) and credential[k]
                for k in ("refresh_token", "token_endpoint", "client_id")
            ):
                return BridgeCredential()
            try:
                payload = _request_json(
                    "POST",
                    credential["token_endpoint"],
                    data={
                        "grant_type": "refresh_token",
                        "refresh_token": credential["refresh_token"],
                        "client_id": credential["client_id"],
                    },
                )
                refreshed = self._credential_from_token_response(
                    payload, credential, previous=credential
                )
            except Exception as error:
                if isinstance(error, BridgeAuthRequestError) and error.code in {
                    "invalid_grant",
                    "invalid_token",
                    "access_denied",
                }:
                    CredentialStore(store.history_path).write(
                        {
                            "issuer": credential.get("issuer"),
                            "client_id": credential.get("client_id"),
                            "identity": login_policy.identity(credential),
                        }
                    )
                    store.write(
                        {
                            "version": 1,
                            "refresh_denied": True,
                            "expires_at": credential.get("expires_at"),
                        }
                    )
                    return BridgeCredential()
                failures = credential.get("refresh_failures", 0) + 1
                delay = retry_delay(failures)
                store.write(
                    {
                        **credential,
                        "refresh_failures": failures,
                        "refresh_retry_at": _iso(_utcnow() + timedelta(seconds=delay)),
                    }
                )
                return BridgeCredential(
                    token if expires > _utcnow() and token != rejected_token else None,
                    "identity_provider_unavailable",
                    delay,
                )
            store.write(refreshed)
            lifetime = self._positive_int(payload.get("expires_in"), 600)
            return BridgeCredential(
                refreshed["access_token"],
                "available",
                max(0.5, lifetime - _refresh_margin(lifetime)),
            )

    def _saved_status(
        self, state: dict[str, Any], *, force_refresh: bool = False
    ) -> dict[str, Any]:
        store: CredentialStore = state["_store"]
        with self._lock, store.transaction():
            result = self._credential(state, force_refresh=force_refresh)
            status = self._credential_status(store.read())
            if result.token is None and result.state == "identity_provider_unavailable":
                return {
                    **status,
                    "state": "temporarily_unavailable",
                    "error": result.state,
                }
            if result.token is None and status["state"] != "logged_out":
                return {
                    **status,
                    "state": "expired",
                    "error": "reauthentication_required",
                }
            return status

    def _credential_from_token_response(
        self,
        payload: dict[str, Any],
        source: dict[str, Any],
        *,
        previous: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        access_token = payload.get("access_token")
        refresh_token = payload.get("refresh_token") or (previous or {}).get(
            "refresh_token"
        )
        expires_in = self._positive_int(payload.get("expires_in"), 600)
        if not isinstance(access_token, str) or not isinstance(refresh_token, str):
            raise RuntimeError("bridge_auth_token_response_incomplete")
        now = _utcnow()
        return {
            **(
                {"identity": previous["identity"]}
                if previous and previous.get("identity")
                else {}
            ),
            "version": 1,
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": payload.get("token_type") or "Bearer",
            "scope": payload.get("scope"),
            "obtained_at": _iso(now),
            "expires_at": _iso(now + timedelta(seconds=expires_in)),
            "issuer": source.get("issuer"),
            "client_id": source.get("client_id"),
            "token_endpoint": source.get("token_endpoint"),
        }

    @staticmethod
    def _credential_status(credential: dict[str, Any] | None) -> dict[str, Any]:
        if not isinstance(credential, dict):
            return {"state": "logged_out", "login_id": None, "error": None}
        expires_at = _parse_time(credential.get("expires_at"))
        if expires_at is None or expires_at <= _utcnow():
            return {
                "state": "expired",
                "login_id": None,
                "expires_at": credential.get("expires_at"),
                "error": "reauthentication_required",
            }
        return {
            "state": "authenticated",
            "login_id": None,
            "expires_at": credential.get("expires_at"),
            "issuer": credential.get("issuer"),
            "error": None,
        }

    @staticmethod
    def _public_attempt(attempt: dict[str, Any]) -> dict[str, Any]:
        return {
            "state": "confirmation_required"
            if attempt.get("staged_credential")
            else attempt.get("state"),
            "login_id": attempt.get("login_id"),
            "verification_url": attempt.get("verification_url"),
            "confirmation_name": attempt.get("confirmation_name"),
            "user_code": attempt.get("user_code"),
            "requires_user_code": attempt.get("requires_user_code", True),
            "expires_at": (
                _iso(attempt["expires_at"])
                if isinstance(attempt.get("expires_at"), datetime)
                else None
            ),
            "error": attempt.get("error"),
        }

    @staticmethod
    def _foreground_contract() -> dict[str, Any]:
        return {
            "attempt_id_path": "auth_status.login_id",
            "state_path": "auth_status.state",
            "expires_at_path": "auth_status.expires_at",
            "pending_states": ["pending", "confirmation_required"],
            "continuation": {
                "states": ["confirmation_required"],
                "action_id": "confirm_login_cli",
                "attempt_param": "login_id",
                "input_param": "decision",
                "secret": True,
                "prompt": "Continue with the account shown above? Type yes to continue",
            },
            "success_states": ["authenticated"],
            "failure_states": ["failed"],
            "cancelled_states": ["canceled"],
            "expired_states": ["expired"],
            "poll_interval_seconds": 1,
            "status": {
                "action_id": "check_status",
                "attempt_param": "login_id",
            },
            "cancel": {
                "action_id": "cancel_login",
                "attempt_param": "login_id",
            },
        }

    @staticmethod
    def _display(status: dict[str, Any]) -> dict[str, Any]:
        state = status.get("state")
        actions: list[dict[str, Any]] = []
        if state == "confirmation_required":
            title = "Continue as " + str(status.get("confirmation_name")) + "?"
            variant = "warning"
            body = "The browser returned a different account. Confirm before changing this server's account."
            actions = [
                {
                    "kind": "run_action",
                    "id": choice,
                    "label": label,
                    "plugin": "bridge_auth",
                    "action_owner": "application",
                    "action_id": "confirm_login",
                    "fixed_params": {
                        "login_id": status["login_id"],
                        "accept": accepted,
                    },
                }
                for choice, label, accepted in [
                    ("continue", title[:-1], True),
                    ("cancel", "Cancel", False),
                ]
            ]
        elif state == "pending":
            title = "Bridge login"
            body = "Complete sign-in in the system browser."
            url = status.get("verification_url")
            if isinstance(url, str) and url:
                actions.append(
                    {
                        "kind": "open_url",
                        "id": "open-bridge-login",
                        "label": "Open login",
                        "url": url,
                    }
                )
            code = status.get("user_code")
            if (
                status.get("requires_user_code", True)
                and isinstance(code, str)
                and code
            ):
                body += f"\n\nDevice code: `{code}`"
                actions.append(
                    {
                        "kind": "copy_text",
                        "id": "copy-bridge-login-code",
                        "label": "Copy code",
                        "text": code,
                    }
                )
            variant = "info"
        elif state == "authenticated":
            title = "Bridge login complete"
            body = "This Crystal server can register with the authenticated bridge."
            variant = "success"
        elif state == "logged_out":
            title = "Bridge logout complete"
            body = "The saved bridge account credential was removed."
            variant = "success"
        elif state == "temporarily_unavailable":
            title = "Bridge login temporarily unavailable"
            body = (
                "The identity provider could not be reached. Your saved login "
                "is retained; try again when the service is available."
            )
            variant = "warning"
        else:
            title = "Bridge login"
            body = f"Bridge login state: {state or 'unknown'}."
            variant = "error" if state in {"failed", "expired"} else "info"
        return {
            "format": "markdown",
            "title": title,
            "body": body,
            "variant": variant,
            "presentation": "modal",
            "actions": actions,
        }

    @staticmethod
    def _positive_int(value: Any, default: int) -> int:
        return (
            value
            if isinstance(value, int) and not isinstance(value, bool) and value > 0
            else default
        )


__all__ = ["BridgeAuthAppPlugin", "CredentialStore"]
