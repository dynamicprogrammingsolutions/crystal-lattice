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

import certifi
import requests

from agent_terminal_app.bridge_auth_registry import (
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
) -> dict[str, Any]:
    response = requests.request(
        method,
        url,
        data=data,
        headers={"Accept": "application/json"},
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
        self._lock = threading.RLock()

    def read(self) -> dict[str, Any] | None:
        with self._lock:
            try:
                payload = json.loads(self.path.read_text(encoding="utf-8"))
            except FileNotFoundError:
                return None
            except Exception:
                return None
            return payload if isinstance(payload, dict) else None

    def write(self, payload: dict[str, Any]) -> None:
        with self._lock:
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

    def delete(self) -> None:
        with self._lock:
            self.path.unlink(missing_ok=True)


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
        register_access_token_provider(provider)
        return state

    def close(self, state: dict[str, Any]) -> None:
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
            {
                "ui_type": "application_action",
                "id": "bridge_login",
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
        _ = (app, params, context)
        if action_id == "login_start":
            status = self._start_login(state)
        elif action_id == "check_status":
            status = self._check_status(state)
        elif action_id == "cancel_login":
            status = self._cancel(state)
        elif action_id == "refresh":
            status = self._saved_status(state, force_refresh=True)
        elif action_id == "logout":
            with self._lock:
                state["_store"].delete()
                state["_attempt"] = None
                state.pop("_refresh_error", None)
                status = {"state": "logged_out", "login_id": None, "error": None}
        else:
            raise KeyError(f"Unknown bridge auth action {action_id!r}")
        state["_last_status"] = status
        return {
            "status": "ok",
            "auth_status": status,
            "display": self._display(status),
        }

    def _start_login(self, state: dict[str, Any]) -> dict[str, Any]:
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
        device_endpoint = discovery.get("device_authorization_endpoint")
        token_endpoint = discovery.get("token_endpoint")
        if not isinstance(device_endpoint, str) or not isinstance(token_endpoint, str):
            raise RuntimeError("bridge_auth_device_flow_unavailable")
        scope = " ".join(item for item in scopes or [] if isinstance(item, str))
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
        now = _utcnow()
        expires_in = self._positive_int(response.get("expires_in"), 600)
        interval = self._positive_int(response.get("interval"), 5)
        attempt = {
            "login_id": uuid.uuid4().hex,
            "state": "pending",
            "device_code": device_code,
            "verification_url": verification_url,
            "user_code": response.get("user_code"),
            "expires_at": now + timedelta(seconds=expires_in),
            "next_poll_at": now,
            "interval": interval,
            "client_id": client_id,
            "token_endpoint": token_endpoint,
            "issuer": issuer,
        }
        with self._lock:
            state["_attempt"] = attempt
        return self._public_attempt(attempt)

    def _check_status(self, state: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            attempt = state.get("_attempt")
            if not isinstance(attempt, dict) or attempt.get("state") != "pending":
                return self._saved_status(state)
            now = _utcnow()
            if now >= attempt["expires_at"]:
                attempt["state"] = "expired"
                attempt["error"] = "device_code_expired"
                return self._public_attempt(attempt)
            if now < attempt["next_poll_at"]:
                return self._public_attempt(attempt)
            attempt["next_poll_at"] = now + timedelta(seconds=attempt["interval"])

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
        payload = response.json() if response.content else {}
        payload = payload if isinstance(payload, dict) else {}
        error = payload.get("error")
        if response.status_code >= 400:
            if error == "authorization_pending":
                return self._public_attempt(attempt)
            if error == "slow_down":
                attempt["interval"] += 5
                return self._public_attempt(attempt)
            attempt["state"] = "failed"
            attempt["error"] = (
                error if isinstance(error, str) else "token_exchange_failed"
            )
            return self._public_attempt(attempt)
        credential = self._credential_from_token_response(payload, attempt)
        state["_store"].write(credential)
        attempt["state"] = "authenticated"
        attempt["error"] = None
        return self._public_attempt(attempt)

    def _cancel(self, state: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            attempt = state.get("_attempt")
            if isinstance(attempt, dict) and attempt.get("state") == "pending":
                attempt["state"] = "canceled"
                attempt["error"] = None
                return self._public_attempt(attempt)
        return self._credential_status(state["_store"].read())

    def _current_access_token(
        self,
        state: dict[str, Any],
        *,
        force_refresh: bool = False,
    ) -> str | None:
        store: CredentialStore = state["_store"]
        with self._lock:
            credential = store.read()
            if not isinstance(credential, dict):
                return None
            expires_at = _parse_time(credential.get("expires_at"))
            if expires_at is None:
                return None
            obtained_at = _parse_time(credential.get("obtained_at"))
            margin: float = _DEFAULT_REFRESH_MARGIN_SECONDS
            if obtained_at is not None:
                margin = min(
                    margin, max(1, (expires_at - obtained_at).total_seconds() / 5)
                )
            refresh_needed = force_refresh or expires_at <= _utcnow() + timedelta(
                seconds=margin
            )
            if not refresh_needed:
                state.pop("_refresh_error", None)
                token = credential.get("access_token")
                return token if isinstance(token, str) and token else None
            refresh_token = credential.get("refresh_token")
            token_endpoint = credential.get("token_endpoint")
            client_id = credential.get("client_id")
            if not all(
                isinstance(value, str) and value
                for value in (refresh_token, token_endpoint, client_id)
            ):
                return None
            try:
                payload = _request_json(
                    "POST",
                    token_endpoint,
                    data={
                        "grant_type": "refresh_token",
                        "refresh_token": refresh_token,
                        "client_id": client_id,
                    },
                )
                refreshed = self._credential_from_token_response(
                    payload,
                    {
                        "issuer": credential.get("issuer"),
                        "client_id": client_id,
                        "token_endpoint": token_endpoint,
                    },
                    previous=credential,
                )
            except Exception as error:
                denied = isinstance(error, BridgeAuthRequestError) and error.code in {
                    "invalid_grant",
                    "invalid_token",
                    "access_denied",
                }
                state["_refresh_error"] = (
                    "reauthentication_required"
                    if denied
                    else "identity_provider_unavailable"
                )
                if not denied and expires_at > _utcnow():
                    token = credential.get("access_token")
                    return token if isinstance(token, str) and token else None
                return None
            store.write(refreshed)
            state.pop("_refresh_error", None)
            return refreshed["access_token"]

    def _saved_status(
        self, state: dict[str, Any], *, force_refresh: bool = False
    ) -> dict[str, Any]:
        with self._lock:
            token = self._current_access_token(state, force_refresh=force_refresh)
            status = self._credential_status(state["_store"].read())
            error = state.get("_refresh_error")
            if token is None and error == "identity_provider_unavailable":
                return {**status, "state": "temporarily_unavailable", "error": error}
            if token is None and error == "reauthentication_required":
                return {**status, "state": "expired", "error": error}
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
            "state": attempt.get("state"),
            "login_id": attempt.get("login_id"),
            "verification_url": attempt.get("verification_url"),
            "user_code": attempt.get("user_code"),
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
            "pending_states": ["pending"],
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
        if state == "pending":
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
            if isinstance(code, str) and code:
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
