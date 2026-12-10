"""Anthropic OAuth application lifecycle and deferred provider feature."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .auth import (
    AnthropicAuthRequiredError,
    OAuthRuntimeAuth,
    is_official_anthropic_base_url,
    register_application_credentials_path,
    resolve_credentials_path,
    resolve_runtime_auth,
    unregister_application_credentials_path,
)
from .attempts import AttemptLifecycleError, AttemptStatus
from .credentials import (
    CredentialStore,
    CredentialStoreError,
    DEFAULT_CREDENTIALS_RELATIVE_PATH,
)
from .lifecycle import (
    LoginLifecycle,
    LoginLifecycleConfig,
    LoginLifecycleError,
)
from .protocol import (
    ANTHROPIC_AUTHORIZE_ENDPOINT,
    ANTHROPIC_CALLBACK_BIND_HOST,
    ANTHROPIC_CALLBACK_PATH,
    ANTHROPIC_CALLBACK_PORT,
    ANTHROPIC_CLIENT_ID,
    ANTHROPIC_SCOPES,
    ANTHROPIC_TOKEN_ENDPOINT,
    OAuthProtocolClient,
    OAuthProtocolConfig,
)

_AUTH_NOTIFICATION_KEY = "anthropic-auth:authentication-required"


def _configured_credentials_path(config: dict[str, Any]) -> Path:
    raw = config.get("anthropic_oauth_credentials_path") or config.get(
        "credentials_path"
    )
    if isinstance(raw, str) and raw.strip():
        return Path(raw).expanduser().absolute()
    config_dir = os.environ.get("CONFIG_DIR")
    root = Path(config_dir).expanduser() if config_dir else Path.cwd()
    return (root / DEFAULT_CREDENTIALS_RELATIVE_PATH).absolute()


def _fixture_config(config: dict[str, Any]) -> dict[str, Any]:
    raw = config.get("fixture")
    return raw if isinstance(raw, dict) else {}


def _string(value: Any, fallback: str) -> str:
    return value if isinstance(value, str) and value else fallback


def _positive_int(value: Any, fallback: int) -> int:
    return (
        value
        if isinstance(value, int) and not isinstance(value, bool) and value > 0
        else fallback
    )


def _positive_float(value: Any, fallback: float) -> float:
    return (
        float(value)
        if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0
        else fallback
    )


def _build_lifecycle(
    config: dict[str, Any],
    credential_path: Path,
) -> LoginLifecycle:
    fixture = _fixture_config(config)
    callback_port = _positive_int(
        fixture.get("callback_port"),
        ANTHROPIC_CALLBACK_PORT,
    )
    callback_path = _string(
        fixture.get("callback_path"),
        ANTHROPIC_CALLBACK_PATH,
    )
    advertised_host = _string(
        fixture.get("advertised_host"),
        "localhost",
    )
    lifecycle_config = LoginLifecycleConfig(
        callback_bind_host=_string(
            fixture.get("callback_bind_host"),
            ANTHROPIC_CALLBACK_BIND_HOST,
        ),
        callback_port=callback_port,
        callback_path=callback_path,
        advertised_host=advertised_host,
        login_timeout_seconds=_positive_int(
            config.get("login_timeout_seconds"),
            10 * 60,
        ),
    )
    raw_scopes = fixture.get("scopes")
    scopes = (
        tuple(raw_scopes)
        if isinstance(raw_scopes, list)
        and raw_scopes
        and all(isinstance(value, str) and value for value in raw_scopes)
        else ANTHROPIC_SCOPES
    )
    protocol_config = OAuthProtocolConfig(
        client_id=_string(fixture.get("client_id"), ANTHROPIC_CLIENT_ID),
        scopes=scopes,
        authorize_endpoint=_string(
            fixture.get("authorize_endpoint"),
            ANTHROPIC_AUTHORIZE_ENDPOINT,
        ),
        token_endpoint=_string(
            fixture.get("token_endpoint"),
            ANTHROPIC_TOKEN_ENDPOINT,
        ),
        redirect_uri=_string(
            fixture.get("redirect_uri"),
            lifecycle_config.redirect_uri,
        ),
        timeout_seconds=_positive_float(
            fixture.get("timeout_seconds"),
            30.0,
        ),
        max_response_bytes=_positive_int(
            fixture.get("max_response_bytes"),
            64 * 1024,
        ),
    )
    return LoginLifecycle(
        credential_path,
        protocol=OAuthProtocolClient(protocol_config),
        config=lifecycle_config,
    )


class AnthropicAuthAppPlugin:
    """Application plugin implementing Anthropic subscription OAuth lifecycle."""

    name = "anthropic_auth"
    version = "0.2.0"

    def get_config_schema(self) -> dict[str, Any]:
        return {
            "anthropic_auth": {
                "type": "object",
                "description": "Anthropic subscription OAuth settings.",
            }
        }

    def init(self, app_config: dict[str, Any]) -> dict[str, Any]:
        application = app_config.get("application")
        application = application if isinstance(application, dict) else {}
        raw = application.get("anthropic_auth")
        config = raw if isinstance(raw, dict) else {}
        credential_path = _configured_credentials_path(config)
        lifecycle = _build_lifecycle(config, credential_path)
        register_application_credentials_path(credential_path)
        return {
            "config": config,
            "credentials_path": str(credential_path),
            "_registered_credentials_path": str(credential_path),
            "_lifecycle": lifecycle,
        }

    def close(self, state: dict[str, Any]) -> None:
        lifecycle = state.get("_lifecycle")
        if isinstance(lifecycle, LoginLifecycle):
            lifecycle.close()
        registered_path = state.get("_registered_credentials_path")
        if isinstance(registered_path, str) and registered_path:
            unregister_application_credentials_path(registered_path)
            state["_registered_credentials_path"] = None

    def get_actions(self, state: dict[str, Any]) -> list[dict[str, Any]]:
        _ = state
        return [
            {
                "id": "login_start",
                "label": "Sign in to Anthropic",
                "description": "Start browser or manual Anthropic OAuth login.",
                "inputs": {
                    "method": {
                        "type": "string",
                        "required": False,
                        "default": "browser",
                    },
                    "redirect_uri": {
                        "type": "string",
                        "required": False,
                    },
                },
            },
            {
                "id": "complete_login_callback",
                "label": "Complete Anthropic browser login",
                "description": "Complete the active login from its callback URL.",
                "inputs": {
                    "redirect_url": {"type": "string", "required": True},
                },
            },
            {
                "id": "complete_manual_login",
                "label": "Complete manual Anthropic login",
                "description": "Complete one attempt from state-bearing secret input.",
                "inputs": {
                    "login_id": {"type": "string", "required": True},
                    "manual_input": {"type": "string", "required": True},
                },
            },
            {
                "id": "check_status",
                "label": "Show Anthropic login status",
                "description": "Return current or attempt-specific login status.",
                "inputs": {
                    "login_id": {"type": "string", "required": False},
                },
            },
            {
                "id": "cancel_login",
                "label": "Cancel Anthropic login",
                "description": "Cancel one pending Anthropic login attempt.",
                "inputs": {
                    "login_id": {"type": "string", "required": False},
                },
            },
            {
                "id": "refresh",
                "label": "Refresh Anthropic login",
                "description": "Refresh saved Anthropic OAuth credentials.",
                "inputs": {},
            },
            {
                "id": "logout",
                "label": "Log out of Anthropic",
                "description": "Cancel login and delete saved Anthropic credentials.",
                "inputs": {},
            },
            {
                "id": "sync_auth_notification",
                "label": "Synchronize Anthropic authentication notification",
                "description": "Internal request-lifecycle authentication notification synchronization.",
                "inputs": {},
                "trigger": [
                    "request_prepare",
                    "request_error",
                    "request_complete",
                ],
                "internal": True,
            },
        ]

    def get_ui_elements(
        self,
        state: dict[str, Any],
        config: dict[str, Any] | None = None,
        context: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        command_elements = [
            {
                "ui_type": "cli_command",
                "id": "anthropic_login_cli",
                "label": "Sign in to Anthropic",
                "description": "Sign in with Anthropic Claude Pro/Max.",
                "path": ["auth", "login", "anthropic"],
                "scope": "application",
                "action_id": "login_start",
                "param_map": {"method": "$dialog.method"},
                "dialog": self._method_dialog(),
                "foreground": self._foreground_contract(),
                "browser": self._browser_contract(),
            }
        ]
        if not self._session_applicable(config, context):
            return command_elements
        lifecycle = self._lifecycle(state)
        return [
            *command_elements,
            {
                "ui_type": "slash_command",
                "id": "anthropic_login_slash",
                "label": "Sign in to Anthropic",
                "description": "Sign in with Anthropic Claude Pro/Max.",
                "path": ["login", "anthropic"],
                "scope": "session",
                "action_id": "login_start",
                "param_map": {"method": "$dialog.method"},
                "dialog": self._method_dialog(),
                "foreground": self._foreground_contract(),
                "browser": self._browser_contract(),
            },
            {
                "ui_type": "slash_command",
                "id": "anthropic_logout_slash",
                "label": "Log out of Anthropic",
                "description": "Delete saved Anthropic account credentials.",
                "path": ["logout"],
                "scope": "session",
                "action_id": "logout",
                "dialog": {"kind": "none"},
            },
            {
                "ui_type": "session_action_callback",
                "id": "anthropic_oauth_callback",
                "label": "Complete Anthropic browser login",
                "action_id": "complete_login_callback",
                "param_map": {"redirect_url": "$callback.redirect_url"},
            },
            self._session_browser_auth_element(lifecycle),
            {
                "ui_type": "session_action",
                "id": "anthropic_login_status",
                "label": "Show Anthropic login status",
                "icon": "shield",
                "order": 6,
                "action_id": "check_status",
                "dialog": {"kind": "none"},
            },
            {
                "ui_type": "session_action",
                "id": "anthropic_login_cancel",
                "label": "Cancel Anthropic login",
                "icon": "x-circle",
                "order": 7,
                "action_id": "cancel_login",
                "dialog": {"kind": "none"},
            },
            {
                "ui_type": "session_action",
                "id": "anthropic_login_refresh",
                "label": "Refresh Anthropic login",
                "icon": "refresh-cw",
                "order": 8,
                "action_id": "refresh",
                "dialog": {"kind": "none"},
            },
            {
                "ui_type": "session_action",
                "id": "anthropic_logout",
                "label": "Log out of Anthropic",
                "icon": "log-out",
                "order": 9,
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
        if action_id == "sync_auth_notification":
            return self._sync_request_auth_notification(app, state, context)
        lifecycle = self._lifecycle(state)
        try:
            if action_id == "login_start":
                method = params.get("method") or "browser"
                if method not in {"browser", "manual"}:
                    raise LoginLifecycleError("invalid_method")
                redirect_uri = params.get("redirect_uri")
                if redirect_uri is not None and (
                    not isinstance(redirect_uri, str) or not redirect_uri
                ):
                    raise LoginLifecycleError("invalid_redirect_uri")
                started = lifecycle.start(
                    str(method),
                    redirect_uri=redirect_uri,
                )
                return self._sync_action_auth_notification(
                    app,
                    state,
                    context,
                    self._result(
                        started.status,
                        authorization_url=started.authorization_url,
                    ),
                    source_action="login_start",
                )
            if action_id == "complete_login_callback":
                redirect_url = params.get("redirect_url")
                if not isinstance(redirect_url, str) or not redirect_url:
                    raise LoginLifecycleError("callback_url_required")
                return self._sync_action_auth_notification(
                    app,
                    state,
                    context,
                    self._result(lifecycle.complete_callback_url(redirect_url)),
                    source_action="complete_login_callback",
                )
            if action_id == "complete_manual_login":
                login_id = params.get("login_id")
                manual_input = params.get("manual_input")
                if not isinstance(login_id, str) or not login_id:
                    raise LoginLifecycleError("login_id_required")
                if not isinstance(manual_input, str) or not manual_input:
                    raise LoginLifecycleError("manual_input_required")
                return self._sync_action_auth_notification(
                    app,
                    state,
                    context,
                    self._result(lifecycle.complete_manual(login_id, manual_input)),
                    source_action="complete_manual_login",
                )
            if action_id == "check_status":
                login_id = params.get("login_id")
                if login_id is not None and not isinstance(login_id, str):
                    raise LoginLifecycleError("invalid_login_id")
                status = lifecycle.check_status(login_id=login_id)
                return self._sync_action_auth_notification(
                    app,
                    state,
                    context,
                    self._mapping_result(status),
                    source_action="check_status",
                )
            if action_id == "cancel_login":
                login_id = params.get("login_id")
                if login_id is not None and not isinstance(login_id, str):
                    raise LoginLifecycleError("invalid_login_id")
                return self._sync_action_auth_notification(
                    app,
                    state,
                    context,
                    self._result(lifecycle.cancel(login_id=login_id)),
                    source_action="cancel_login",
                )
            if action_id == "refresh":
                return self._sync_action_auth_notification(
                    app,
                    state,
                    context,
                    self._mapping_result(lifecycle.refresh()),
                    source_action="refresh",
                )
            if action_id == "logout":
                return self._sync_action_auth_notification(
                    app,
                    state,
                    context,
                    self._mapping_result(lifecycle.logout()),
                    source_action="logout",
                )
        except (AttemptLifecycleError, LoginLifecycleError) as exc:
            raise ValueError(str(exc)) from None
        raise KeyError(f"Unknown action_id {action_id!r}")

    @staticmethod
    def _method_dialog() -> dict[str, Any]:
        return {
            "kind": "form",
            "title": "Choose Anthropic login method",
            "inputs": [
                {
                    "name": "method",
                    "type": "select",
                    "label": "Login method",
                    "default": "browser",
                    "required": False,
                    "options": [
                        {"value": "browser", "label": "Browser (same host)"},
                        {"value": "manual", "label": "Manual callback"},
                    ],
                }
            ],
        }

    @staticmethod
    def _foreground_contract() -> dict[str, Any]:
        return {
            "attempt_id_path": "auth_status.login_id",
            "state_path": "auth_status.state",
            "expires_at_path": "auth_status.expires_at",
            "pending_states": ["pending_callback"],
            "success_states": ["authenticated"],
            "failure_states": ["failed", "superseded"],
            "cancelled_states": ["canceled"],
            "expired_states": ["expired"],
            "poll_interval_seconds": 0.2,
            "status": {
                "action_id": "check_status",
                "attempt_param": "login_id",
            },
            "cancel": {
                "action_id": "cancel_login",
                "attempt_param": "login_id",
            },
            "continuation": {
                "states": ["manual_input_required"],
                "action_id": "complete_manual_login",
                "attempt_param": "login_id",
                "input_param": "manual_input",
                "prompt": "Paste the callback URL or code#state",
                "secret": True,
            },
        }

    def _session_browser_auth_element(
        self,
        lifecycle: LoginLifecycle,
    ) -> dict[str, Any]:
        return {
            "ui_type": "session_browser_auth",
            "id": "anthropic_browser_login",
            "label": "Sign in to Anthropic in browser",
            "icon": "log-in",
            "order": 4,
            "start": {
                "action_id": "login_start",
                "fixed_params": {"method": "browser"},
                "result_condition": {
                    "path": "auth_status.method",
                    "eq": "browser",
                },
            },
            "authorization_url_path": "authorization_url",
            "foreground": self._foreground_contract(),
            "callback": {
                "plugin": self.name,
                "element_id": "anthropic_oauth_callback",
            },
            "loopback_receiver": {
                "owner": "ui",
                "bind_host": lifecycle.config.callback_bind_host,
                "advertised_host": lifecycle.config.advertised_host,
                "ports": [lifecycle.config.callback_port],
                "path": lifecycle.config.callback_path,
                "bind_before_start": True,
                "redirect_uri_param": "redirect_uri",
                "one_shot": True,
            },
            "presentation": {
                "ios": {
                    "kind": "as_web_authentication_session",
                    "prefers_ephemeral": False,
                },
                "android": {
                    "kind": "custom_tabs",
                },
                "macos": {
                    "kind": "default_system_browser",
                },
            },
        }

    @staticmethod
    def _browser_contract() -> dict[str, Any]:
        return {
            "auto_open_local": True,
            "when": {
                "result_path": "auth_status.method",
                "equals": "browser",
            },
        }

    @staticmethod
    def _session_applicable(
        config: dict[str, Any] | None,
        context: dict[str, Any] | None,
    ) -> bool:
        if not isinstance(config, dict):
            return False
        tags = (context or {}).get("tags")
        provider_match = config.get("provider") == "anthropic"
        tag_match = isinstance(tags, list) and "provider:anthropic" in tags
        mode = str(config.get("auth_mode") or "api").strip().lower()
        return (
            (provider_match or tag_match)
            and mode in {"oauth", "auto"}
            and is_official_anthropic_base_url(config.get("base_url"))
        )

    @staticmethod
    def _context_session_id(context: dict[str, Any] | None) -> str | None:
        session_id = (context or {}).get("session_id")
        return session_id if isinstance(session_id, str) and session_id else None

    @staticmethod
    def _credentials_path(state: dict[str, Any]) -> Path:
        raw = state.get("credentials_path")
        if not isinstance(raw, str) or not raw:
            raise RuntimeError("Anthropic OAuth credential path is unavailable")
        return Path(raw).expanduser().absolute()

    def _session_uses_app_credentials(
        self,
        state: dict[str, Any],
        config: dict[str, Any],
    ) -> bool:
        return resolve_credentials_path(config) == self._credentials_path(state)

    def _authentication_required(
        self,
        state: dict[str, Any],
        config: dict[str, Any],
    ) -> bool:
        if not self._session_applicable(config, None):
            return False
        if not self._session_uses_app_credentials(state, config):
            return False
        path = self._credentials_path(state)
        credential = None
        invalid = False
        try:
            credential = CredentialStore(path).read()
        except CredentialStoreError:
            invalid = True
        mode = str(config.get("auth_mode") or "api").strip().lower()
        if credential is not None and not credential.needs_refresh():
            return False
        if mode == "oauth":
            return True
        if mode != "auto":
            return False
        if invalid or path.exists():
            return True
        api_key = config.get("api_key") or os.environ.get("ANTHROPIC_API_KEY")
        return not isinstance(api_key, str) or not api_key.strip()

    def _notification_payload(
        self,
        *,
        session_id: str,
        auth_status: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        status = auth_status if isinstance(auth_status, dict) else {}
        state = str(status.get("state") or "logged_out")
        pending = state in {"pending_callback", "manual_input_required"}
        body = (
            "Anthropic sign-in is in progress. Complete it in the selected login surface."
            if pending
            else "This session needs direct Anthropic authentication before it can continue."
        )
        actions: list[dict[str, Any]] = []
        if pending:
            login_id = status.get("login_id")
            fixed_params = (
                {"login_id": login_id} if isinstance(login_id, str) and login_id else {}
            )
            actions.extend(
                [
                    {
                        "kind": "run_action",
                        "id": "anthropic-auth-check-status",
                        "label": "Check status",
                        "plugin": self.name,
                        "action_id": "check_status",
                        "fixed_params": fixed_params,
                        "preserve_display": True,
                    },
                    {
                        "kind": "run_action",
                        "id": "anthropic-auth-cancel",
                        "label": "Cancel login",
                        "plugin": self.name,
                        "action_id": "cancel_login",
                        "fixed_params": fixed_params,
                        "preserve_display": True,
                    },
                ]
            )
        else:
            actions.append(
                {
                    "kind": "invoke_ui_element",
                    "id": "anthropic-auth-browser-login",
                    "label": "Sign in in browser",
                    "plugin": self.name,
                    "element_id": "anthropic_browser_login",
                    "ui_type": "session_browser_auth",
                }
            )
        actions.append(
            {
                "kind": "run_action",
                "id": "anthropic-auth-logout",
                "label": "Log out",
                "plugin": self.name,
                "action_id": "logout",
                "preserve_display": True,
            }
        )
        return {
            "key": _AUTH_NOTIFICATION_KEY,
            "severity": "info" if pending else "warning",
            "title": "Anthropic authentication required",
            "body": body,
            "source": {"plugin": self.name, "subsystem": "authentication"},
            "display": {
                "format": "text",
                "title": "Anthropic authentication required",
                "body": body,
                "variant": "info" if pending else "warning",
                "presentation": "inline",
                "dismissible": True,
                "actions": actions,
            },
            "ui_effects": {"reload_session_ids": [session_id]},
            "model_visibility": "hidden",
        }

    @staticmethod
    def _active_notification(
        app: Any,
        session_id: str,
    ) -> dict[str, Any] | None:
        try:
            notifications = app.list_session_notifications(session_id)
        except Exception:
            return None
        return next(
            (
                item
                for item in notifications
                if isinstance(item, dict)
                and item.get("key") == _AUTH_NOTIFICATION_KEY
                and item.get("status") == "pending"
            ),
            None,
        )

    def _resolve_session_auth_notification(
        self,
        app: Any,
        session_id: str,
        *,
        action_id: str,
    ) -> bool:
        current = self._active_notification(app, session_id)
        if current is None:
            return False
        try:
            app.resolve_session_notification(
                session_id,
                current["id"],
                {"action_id": action_id},
            )
        except Exception:
            return False
        return True

    def _resolve_all_auth_notifications(
        self,
        app: Any,
        *,
        action_id: str,
    ) -> list[str]:
        try:
            summaries = app.list_session_summaries()
        except Exception:
            return []
        resolved: list[str] = []
        for summary in summaries:
            session_id = (
                summary.get("session_id") if isinstance(summary, dict) else None
            )
            if not isinstance(session_id, str) or not session_id:
                continue
            if self._resolve_session_auth_notification(
                app, session_id, action_id=action_id
            ):
                resolved.append(session_id)
        return resolved

    def _sync_request_auth_notification(
        self,
        app: Any,
        state: dict[str, Any],
        context: dict[str, Any] | None,
    ) -> dict[str, Any]:
        session_id = self._context_session_id(context)
        if session_id is None:
            return {"notification_status": "not_applicable"}
        lifecycle = (context or {}).get("lifecycle")
        config = (context or {}).get("config")
        config = config if isinstance(config, dict) else {}
        if lifecycle == "request_complete":
            resolved = self._resolve_session_auth_notification(
                app, session_id, action_id="request_complete"
            )
            return {"notification_status": "resolved" if resolved else "unchanged"}
        if lifecycle not in {"request_prepare", "request_error"} or not (
            self._authentication_required(state, config)
        ):
            return {"notification_status": "unchanged"}
        try:
            stored = app.create_session_notification(
                session_id,
                self._notification_payload(session_id=session_id),
            )
        except Exception:
            return {"notification_status": "unavailable"}
        return {
            "notification_status": "published",
            "notification_id": stored.get("id"),
        }

    def _sync_action_auth_notification(
        self,
        app: Any,
        state: dict[str, Any],
        context: dict[str, Any] | None,
        result: dict[str, Any],
        *,
        source_action: str,
    ) -> dict[str, Any]:
        auth_status = result.get("auth_status")
        if not isinstance(auth_status, dict):
            return result
        status_state = str(auth_status.get("state") or "")
        session_id = self._context_session_id(context)
        affected: list[str] = []
        if status_state == "authenticated":
            affected = self._resolve_all_auth_notifications(
                app, action_id="login_completed"
            )
        elif status_state == "logged_out" and source_action == "logout":
            affected = self._resolve_all_auth_notifications(app, action_id="logout")
        elif session_id is not None:
            try:
                app.create_session_notification(
                    session_id,
                    self._notification_payload(
                        session_id=session_id,
                        auth_status=auth_status,
                    ),
                )
                affected = [session_id]
            except Exception:
                affected = []
        if not affected:
            return result
        existing_effects = result.get("ui_effects")
        effects = dict(existing_effects) if isinstance(existing_effects, dict) else {}
        reload_ids = effects.get("reload_session_ids")
        merged_ids = list(reload_ids) if isinstance(reload_ids, list) else []
        for affected_id in affected:
            if affected_id not in merged_ids:
                merged_ids.append(affected_id)
        return {
            **result,
            "ui_effects": {
                **effects,
                "reload_session_ids": merged_ids,
                "reload_application_actions": True,
            },
        }

    @staticmethod
    def _lifecycle(state: dict[str, Any]) -> LoginLifecycle:
        lifecycle = state.get("_lifecycle")
        if not isinstance(lifecycle, LoginLifecycle):
            raise RuntimeError("Anthropic OAuth lifecycle is unavailable")
        return lifecycle

    def _result(
        self,
        status: AttemptStatus,
        *,
        authorization_url: str | None = None,
    ) -> dict[str, Any]:
        return self._mapping_result(
            status.to_dict(),
            authorization_url=authorization_url,
        )

    def _mapping_result(
        self,
        status: dict[str, Any],
        *,
        authorization_url: str | None = None,
    ) -> dict[str, Any]:
        result: dict[str, Any] = {
            "auth_status": status,
            "display": self._display(status, authorization_url=authorization_url),
        }
        if authorization_url is not None:
            result["authorization_url"] = authorization_url
        return result

    def _display(
        self,
        status: dict[str, Any],
        *,
        authorization_url: str | None,
    ) -> dict[str, Any]:
        state = str(status.get("state") or "failed")
        method = status.get("method")
        variant = (
            "success"
            if state == "authenticated"
            else (
                "info"
                if state in {"pending_callback", "manual_input_required"}
                else (
                    "warning"
                    if state in {"canceled", "expired", "superseded", "logged_out"}
                    else "error"
                )
            )
        )
        body_by_state = {
            "pending_callback": "Complete Anthropic sign-in in the browser.",
            "manual_input_required": (
                "Complete sign-in, then paste the state-bearing callback "
                "URL or code#state."
            ),
            "authenticated": "Anthropic subscription login is ready.",
            "failed": "Anthropic login failed. Start a new login attempt.",
            "canceled": "Anthropic login was canceled.",
            "expired": "Anthropic login expired. Start a new attempt.",
            "superseded": "Anthropic login was replaced by a newer attempt.",
            "logged_out": "Saved Anthropic credentials are not present.",
        }
        display: dict[str, Any] = {
            "format": "text",
            "title": "Anthropic Login",
            "body": body_by_state.get(state, f"Anthropic login state: {state}."),
            "variant": variant,
            "presentation": "inline",
            "dismissible": True,
            "display_id": "anthropic-oauth-login",
        }
        actions: list[dict[str, Any]] = []
        if authorization_url is not None and state in {
            "pending_callback",
            "manual_input_required",
        }:
            actions.extend(
                [
                    {
                        "kind": "open_url",
                        "id": "open-anthropic-login",
                        "label": "Open Anthropic login",
                        "url": authorization_url,
                    },
                    {
                        "kind": "copy_text",
                        "id": "copy-anthropic-login",
                        "label": "Copy login URL",
                        "text": authorization_url,
                    },
                ]
            )
        if state == "manual_input_required":
            display["form"] = {
                "kind": "form",
                "inputs": [
                    {
                        "name": "manual_input",
                        "type": "secret",
                        "label": "Callback URL or code#state",
                        "required": True,
                    }
                ],
            }
            actions.append(
                {
                    "kind": "run_action",
                    "id": "complete-anthropic-manual-login",
                    "label": "Complete login",
                    "plugin": self.name,
                    "action_id": "complete_manual_login",
                    "fixed_params": {"login_id": status.get("login_id")},
                    "param_map": {"manual_input": "$form.manual_input"},
                    "preserve_display": True,
                }
            )
        if actions:
            display["actions"] = actions
        if method is not None:
            display["method"] = method
        return display


class AnthropicOAuthFeature:
    """Request-time credential owner for the direct Anthropic provider."""

    name = "anthropic_oauth_auth"
    version = "0.2.0"
    priority = 10

    def get_config_schema(self) -> dict[str, Any]:
        return {
            "anthropic_oauth_credentials_path": {
                "type": "string",
                "description": "Path to the versioned Anthropic OAuth credential file.",
            }
        }

    def required_tags(self) -> list[str]:
        return ["provider:anthropic"]

    def init(
        self,
        config: dict[str, Any],
        state: dict[str, Any],
    ) -> dict[str, Any]:
        try:
            runtime_auth = resolve_runtime_auth(config)
        except AnthropicAuthRequiredError as exc:
            runtime_auth = OAuthRuntimeAuth.required(exc.classification)
        updated = {
            **state,
            "_anthropic_oauth_foundation": {
                "credentials_path": str(_configured_credentials_path(config)),
            },
        }
        updated["_anthropic_oauth_runtime"] = runtime_auth
        return updated

    def initialize_request(
        self,
        native_messages: list[dict[str, Any]],
        state: dict[str, Any],
        *,
        context: dict[str, Any] | None = None,
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        _ = context
        config = state.get("config")
        config = config if isinstance(config, dict) else {}
        try:
            runtime_auth = resolve_runtime_auth(config)
        except AnthropicAuthRequiredError as exc:
            runtime_auth = OAuthRuntimeAuth.required(exc.classification)
        return list(native_messages), {
            **state,
            "_anthropic_oauth_runtime": runtime_auth,
        }
