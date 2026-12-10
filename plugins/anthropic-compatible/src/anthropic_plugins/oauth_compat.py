"""Narrow Anthropic OAuth runtime-state and request-compatibility helpers."""

from __future__ import annotations

from typing import Any


OAUTH_USER_AGENT = "claude-cli/2.1.251"
OAUTH_X_APP = "cli"
OAUTH_BETAS = ("claude-code-20250219", "oauth-2025-04-20")
OAUTH_SYSTEM_IDENTITY = "You are Claude Code, Anthropic's official CLI for Claude."
_TOOL_NAMES = (
    "Read",
    "Write",
    "Edit",
    "Bash",
    "Grep",
    "Glob",
    "AskUserQuestion",
    "EnterPlanMode",
    "ExitPlanMode",
    "KillShell",
    "NotebookEdit",
    "Skill",
    "Task",
    "TaskOutput",
    "TodoWrite",
    "WebFetch",
    "WebSearch",
)
_TOOL_LOOKUP = {name.lower(): name for name in _TOOL_NAMES}


def runtime_auth(state: dict[str, Any]) -> Any | None:
    runtime = state.get("_anthropic_oauth_runtime")
    if getattr(runtime, "effective_mode", None) in {
        "api",
        "oauth",
        "auth_required",
    }:
        return runtime
    return None


def runtime_is_oauth(runtime: Any) -> bool:
    return getattr(runtime, "effective_mode", None) == "oauth"


def require_usable_runtime_auth(
    config: dict[str, Any],
    runtime: Any | None,
) -> None:
    mode = str(config.get("auth_mode") or "api").strip().lower()
    effective = getattr(runtime, "effective_mode", None)
    if effective == "auth_required":
        classification = getattr(runtime, "auth_error", None) or "credential_missing"
        raise RuntimeError(
            "Anthropic OAuth authentication required: "
            f"{classification}. Run `crystal-lattice auth login anthropic`."
        )
    if mode == "oauth" and effective != "oauth":
        raise RuntimeError(
            "Anthropic OAuth authentication required: credential unavailable. "
            "Run `crystal-lattice auth login anthropic`."
        )


def runtime_access_token(runtime: Any) -> str:
    token = getattr(runtime, "access_token", None)
    if not isinstance(token, str) or not token:
        raise RuntimeError(
            "Anthropic OAuth authentication required: access token unavailable. "
            "Run `crystal-lattice auth login anthropic`."
        )
    return token


def refresh_runtime_auth(runtime: Any) -> Any:
    refresh = getattr(runtime, "refreshed", None)
    if not callable(refresh):
        raise RuntimeError(
            "Anthropic OAuth authentication required: refresh unavailable. "
            "Run `crystal-lattice auth login anthropic`."
        )
    return refresh()


def resolve_model_discovery_auth(config: dict[str, Any]) -> Any | None:
    mode = str(config.get("auth_mode") or "api").strip().lower()
    if mode in {"api", "api_key"}:
        return None
    try:
        from anthropic_auth_app import resolve_runtime_auth
    except ImportError:
        if mode == "oauth":
            raise RuntimeError(
                "Anthropic OAuth authentication requires anthropic-auth-app"
            ) from None
        return None
    return resolve_runtime_auth(config)


def canonicalize_tool_name(name: str) -> str:
    return _TOOL_LOOKUP.get(name.lower(), name)


def exception_status_code(exc: BaseException) -> int | None:
    status = getattr(exc, "status_code", None)
    if isinstance(status, int):
        return status
    response = getattr(exc, "response", None)
    response_status = getattr(response, "status_code", None)
    return response_status if isinstance(response_status, int) else None


def is_unauthorized(exc: BaseException) -> bool:
    return exception_status_code(exc) == 401


__all__ = [
    "OAUTH_BETAS",
    "OAUTH_SYSTEM_IDENTITY",
    "OAUTH_USER_AGENT",
    "OAUTH_X_APP",
    "canonicalize_tool_name",
    "is_unauthorized",
    "require_usable_runtime_auth",
    "refresh_runtime_auth",
    "resolve_model_discovery_auth",
    "runtime_access_token",
    "runtime_auth",
    "runtime_is_oauth",
]
