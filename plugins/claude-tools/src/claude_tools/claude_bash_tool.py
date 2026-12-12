# Copyright 2026 Dynamic Programming Solutions Kft.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from __future__ import annotations

import asyncio
import concurrent.futures
import os
import re
import shlex
from pathlib import Path
from typing import Any, Dict, List, Optional, cast

from agent_core.tool_result_payloads import (
    FORMAT_ANTHROPIC_MESSAGES,
    make_provider_native_tool_result,
)
from agent_core.types import ToolPlugin
from tool_compat_shared.background_processes import (
    DEFAULT_BACKGROUND_OWNERSHIP_MODE,
    DEFAULT_BACKGROUND_SHUTDOWN_POLICY,
    BackgroundProcessOwnershipMode,
    BackgroundProcessShutdownPolicy,
    ensure_background_process_registry,
)
from tool_compat_shared.shell_engine import (
    ShellInfo,
    detect_shell,
    run_shell_command,
)

from .instructions import (
    build_tool_schema,
    default_tool_schema,
    instruction_config_schema,
    limit_bash_output,
)
from .interop import claude_tool_interop_contribution

BASH_DESCRIPTION = build_tool_schema("Bash", {})["description"]

BASH_DESCRIPTION = build_tool_schema("Bash", {})["description"]

BASH_SCHEMA = default_tool_schema("Bash")

# Segments of the upstream ``BASH_DESCRIPTION`` that vary with the cwd
# persistence and permissive-cd-guidance config options. The constants must
# match the upstream text exactly; tests assert their presence so upstream
# description changes are caught.


def _bash_description_for_options(
    *, cwd_persistence: bool, permissive_cd_guidance: bool
) -> str:
    return build_tool_schema(
        "Bash",
        {
            "bash_cwd_persistence": cwd_persistence,
            "bash_permissive_cd_guidance": permissive_cd_guidance,
        },
    )["description"]


DEFAULT_TIMEOUT_MS = 120_000
MAX_TIMEOUT_MS = 600_000
SENTINEL_STATUS = "__CLAUDE_BASH_STATUS__:"
SENTINEL_CWD = "__CLAUDE_BASH_CWD__:"
SENTINEL_RE = re.compile(
    rf"\r?\n{re.escape(SENTINEL_STATUS)}(?P<status>-?\d+)\r?\n"
    rf"{re.escape(SENTINEL_CWD)}(?P<cwd>[^\r\n]*)\r?\n?$",
    re.S,
)


def _detect_login_shell() -> ShellInfo:
    shell = detect_shell()
    if shell.name in {"bash", "zsh"}:
        return ShellInfo(name=shell.name, path=shell.path, args=("-lc",))
    return shell


def _run_async(awaitable: Any) -> Any:
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(awaitable)
    with concurrent.futures.ThreadPoolExecutor() as executor:
        future = executor.submit(asyncio.run, awaitable)
        return future.result()


def _tool_result_block(
    tool_use_id: str,
    content: str,
    *,
    is_error: bool,
) -> Dict[str, Any]:
    return {
        "type": "tool_result",
        "tool_use_id": tool_use_id,
        "content": content,
        "is_error": is_error,
    }


def _wrap_foreground_command(command: str, *, shell: ShellInfo) -> str:
    if shell.name == "powershell":
        quoted = "'" + command.replace("'", "''") + "'"
        return (
            f"$__crystal_command = {quoted}; "
            "$global:LASTEXITCODE = 0; "
            "Invoke-Expression $__crystal_command; "
            "$__crystal_success = $?; "
            "$__crystal_status = if ($__crystal_success) { "
            "$LASTEXITCODE "
            "} elseif ($LASTEXITCODE -ne 0) { "
            "$LASTEXITCODE "
            "} else { 1 }; "
            "if ($null -eq $__crystal_status) { $__crystal_status = 0 }; "
            "$__crystal_cwd = (Get-Location).Path; "
            f'[Console]::Out.Write("`n{SENTINEL_STATUS}'
            f'$__crystal_status`n{SENTINEL_CWD}$__crystal_cwd`n"); '
            "exit 0"
        )
    if shell.name == "cmd":
        return (
            f"{command}\r\n"
            'set "__CRYSTAL_STATUS=%ERRORLEVEL%"\r\n'
            'set "__CRYSTAL_CWD=%CD%"\r\n'
            f"echo.\r\necho {SENTINEL_STATUS}%__CRYSTAL_STATUS%\r\n"
            f"echo {SENTINEL_CWD}%__CRYSTAL_CWD%\r\n"
            "exit /b 0"
        )

    quoted = shlex.quote(command)
    return (
        'ORIG_PWD="$PWD"; '
        f"eval {quoted}; "
        'STATUS=$?; FINAL_PWD="$PWD"; '
        f'printf "\\n{SENTINEL_STATUS}%s\\n{SENTINEL_CWD}%s\\n" "$STATUS" "$FINAL_PWD"; '
        "exit 0"
    )


def _parse_wrapped_output(output: str, *, working_directory: str) -> dict[str, Any]:
    match = SENTINEL_RE.search(output)
    if match is None:
        return {
            "exit_code": 0,
            "output": output.rstrip("\n"),
            "cwd": working_directory,
        }
    content = output[: match.start()]
    if content.endswith("\n"):
        content = content[:-1]
    cwd_raw = match.group("cwd")
    cwd = cwd_raw if isinstance(cwd_raw, str) and cwd_raw else working_directory
    return {
        "exit_code": int(match.group("status")),
        "output": content,
        "cwd": cwd,
    }


def _cwd_for_storage(end_cwd: str, configured_wd: str) -> str:
    """Compute the cwd for storage, relative to ``configured_wd`` when inside the tree.

    Returns:
        - ``"."`` when ``end_cwd`` is the configured working directory
        - a relative path (e.g. ``"subdir"``, ``"subdir/nested"``) when inside the tree
        - an absolute path when outside the tree (best effort; not portable)
    """
    try:
        resolved_end = Path(end_cwd).resolve()
        resolved_cfg = Path(configured_wd).resolve()
    except Exception:
        return end_cwd
    try:
        rel = resolved_end.relative_to(resolved_cfg)
        rel_str = str(rel)
        return rel_str if rel_str else "."
    except ValueError:
        # Outside the tree → store absolute path
        return str(resolved_end)


def _resolve_stored_cwd(stored: Any, configured_wd: str) -> str:
    """Resolve a stored cwd against the configured working directory.

    Falls back to the configured working directory when the stored value is
    missing, empty, or resolves to a nonexistent path.
    """
    if not isinstance(stored, str) or not stored or stored == ".":
        return str(Path(configured_wd).resolve())
    if os.path.isabs(stored):
        candidate = str(Path(stored).resolve())
    else:
        candidate = str((Path(configured_wd) / stored).resolve())
    if not Path(candidate).exists():
        return str(Path(configured_wd).resolve())
    return candidate


def _apply_cwd_lines(
    message: str,
    *,
    start_cwd: str,
    end_cwd: str,
    cwd_persistence: bool,
) -> str:
    """Wrap a bash result message with cwd visibility lines for the model.

    The initial cwd always appears as the first line. The end cwd is noted as
    the last line only when the command changed it and the change persists.
    """
    parts = [f"[cwd: {start_cwd}]", message]
    if cwd_persistence and end_cwd != start_cwd:
        parts.append(f"[cwd: {end_cwd}]")
    return "\n".join(parts)


def _last_bash_end_cwd_from_context(
    context: Optional[Dict[str, Any]],
) -> Optional[str]:
    """Scan session messages for the most recent bash tool-result ``end_cwd``."""
    if not isinstance(context, dict):
        return None
    session = context.get("session")
    if not isinstance(session, dict):
        return None
    messages = session.get("messages")
    if not isinstance(messages, list):
        return None
    for message in reversed(messages):
        if not isinstance(message, dict):
            continue
        if message.get("role") != "tool":
            continue
        metadata = message.get("metadata")
        if not isinstance(metadata, dict):
            continue
        if metadata.get("tool_name") != "Bash":
            continue
        if metadata.get("tool_plugin") != "claude_bash_tool":
            continue
        bash_meta = metadata.get("bash")
        if not isinstance(bash_meta, dict):
            continue
        end_cwd = bash_meta.get("end_cwd")
        if isinstance(end_cwd, str) and end_cwd:
            return end_cwd
    return None


def _runtime_state_root_from_context(
    context: Optional[Dict[str, Any]],
    *,
    working_directory: str,
) -> Path:
    if isinstance(context, dict):
        root = context.get("runtime_state_root")
        if isinstance(root, (str, os.PathLike)):
            return Path(root).expanduser().resolve()
    return (Path(working_directory).resolve() / ".crystal" / "runtime").resolve()


def _tool_runtime_from_context(context: Optional[Dict[str, Any]]) -> Any | None:
    if isinstance(context, dict):
        return context.get("tool_runtime") or context.get("runtime_store")
    return None


def _session_id_from_context(context: Optional[Dict[str, Any]]) -> str | None:
    if not isinstance(context, dict):
        return None
    value = context.get("session_id")
    return value if isinstance(value, str) and value else None


def _agent_id_from_context(context: Optional[Dict[str, Any]]) -> str | None:
    if not isinstance(context, dict):
        return None
    session = context.get("session")
    if not isinstance(session, dict):
        return None
    metadata = session.get("metadata")
    if not isinstance(metadata, dict):
        return None
    value = metadata.get("agent_id")
    return value if isinstance(value, str) and value else None


class ClaudeBashTool(ToolPlugin):
    name = "claude_bash_tool"
    version = "0.1.0"

    def get_config_schema(self) -> Dict[str, Any]:
        return instruction_config_schema("Bash")

    def init(self, config: Dict[str, Any]) -> Dict[str, Any]:
        working_directory = str(config.get("working_directory") or os.getcwd())
        return {
            "config": config,
            "working_directory": str(Path(working_directory).resolve()),
            "timeout_ms": int(config.get("shell_timeout_ms") or DEFAULT_TIMEOUT_MS),
            "max_timeout_ms": int(config.get("shell_max_timeout_ms") or MAX_TIMEOUT_MS),
            "cwd_persistence": bool(config.get("bash_cwd_persistence", True)),
            "include_cwd_in_result": bool(
                config.get("bash_include_cwd_in_result", False)
            ),
            "permissive_cd_guidance": bool(
                config.get("bash_permissive_cd_guidance", False)
            ),
            "background_ownership_mode": str(
                config.get("background_process_ownership_mode")
                or DEFAULT_BACKGROUND_OWNERSHIP_MODE
            ),
            "background_shutdown_policy": str(
                config.get("background_process_shutdown_policy")
                or DEFAULT_BACKGROUND_SHUTDOWN_POLICY
            ),
        }

    def get_tool_interop_contribution(self, state: Dict[str, Any]):
        return claude_tool_interop_contribution()

    def get_tool_schemas(
        self, state: Dict[str, Any], *, prepared: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        return [build_tool_schema("Bash", state.get("config", {}))]

    def can_handle_tool_call(
        self,
        tool_name: Optional[str],
        payload: Any,
        state: Dict[str, Any],
        **_: Any,
    ) -> Optional[bool]:
        return tool_name == "Bash"

    def _result(
        self,
        *,
        tool_use_id: str,
        message: str,
        success: bool,
        extra: Optional[Dict[str, Any]] = None,
        max_output_chars: int = 10000,
    ) -> Dict[str, Any]:
        message = limit_bash_output(message, max_output_chars)
        data = {
            "success": success,
            "anthropic_content": [
                _tool_result_block(tool_use_id, message, is_error=not success)
            ],
            "text": message,
        }
        if extra:
            data.update(extra)
        return data

    def _format_success_output(self, output: str) -> str:
        cleaned = output.rstrip("\n")
        if not cleaned:
            return "(Bash completed with no output)"
        return cleaned

    def _format_failure_output(self, *, exit_code: int, output: str) -> str:
        payload = f"Exit code {exit_code}"
        cleaned = output.rstrip("\n")
        if cleaned:
            payload = f"{payload}\n{cleaned}"
        return payload

    def _execute_foreground(
        self,
        command: str,
        *,
        timeout_ms: int,
        working_directory: str,
        cancellation: Any | None = None,
    ) -> Dict[str, Any]:
        shell = _detect_login_shell()
        wrapped = _wrap_foreground_command(command, shell=shell)
        result = _run_async(
            run_shell_command(
                wrapped,
                workdir=working_directory,
                timeout_seconds=timeout_ms / 1000.0,
                shell=shell,
                cancellation=cancellation,
            )
        )
        if result.get("timed_out") or result.get("cancelled"):
            return {
                "exit_code": 143,
                "output": str(result.get("output") or "").rstrip("\n"),
                "success": False,
                "cwd": working_directory,
                "cancelled": bool(result.get("cancelled")),
            }
        parsed = _parse_wrapped_output(
            str(result.get("output") or ""),
            working_directory=working_directory,
        )
        exit_code = int(parsed["exit_code"])
        return {
            "exit_code": exit_code,
            "output": str(parsed["output"]),
            "success": exit_code == 0,
            "cwd": str(parsed.get("cwd") or working_directory),
        }

    def execute_tool(
        self,
        tool_name: Optional[str],
        payload: Any,
        state: Dict[str, Any],
        *,
        tool_call: Optional[Dict[str, Any]] = None,
        context: Optional[Dict[str, Any]] = None,
        cancellation: Any | None = None,
        **_: Any,
    ) -> Dict[str, Any]:
        if tool_name != "Bash":
            return {"success": False, "error": f"Unknown tool: {tool_name}"}
        if not isinstance(payload, dict):
            return {"success": False, "error": "Bash input must be an object"}

        command = payload.get("command")
        if not isinstance(command, str) or not command.strip():
            return {"success": False, "error": "command must be a non-empty string"}

        tool_use_id = "call_Bash"
        if isinstance(tool_call, dict):
            raw_id = tool_call.get("id")
            if isinstance(raw_id, str) and raw_id:
                tool_use_id = raw_id

        default_timeout_ms = int(state.get("timeout_ms") or DEFAULT_TIMEOUT_MS)
        max_timeout_ms = int(state.get("max_timeout_ms") or MAX_TIMEOUT_MS)
        timeout_raw = payload.get("timeout")
        if isinstance(timeout_raw, (int, float)):
            timeout_ms = max(1, min(int(timeout_raw), max_timeout_ms))
        else:
            timeout_ms = min(default_timeout_ms, max_timeout_ms)

        working_directory = str(state.get("working_directory") or os.getcwd())
        cwd_persistence = bool(state.get("cwd_persistence", True))
        include_cwd = bool(state.get("include_cwd_in_result", False))
        if bool(payload.get("run_in_background")):
            registry = ensure_background_process_registry(
                runtime_state_root=_runtime_state_root_from_context(
                    context,
                    working_directory=working_directory,
                ),
                tool_runtime=_tool_runtime_from_context(context),
            )
            background = registry.start_background_command(
                command.strip(),
                working_directory=working_directory,
                shell=_detect_login_shell(),
                ownership_mode=cast(
                    BackgroundProcessOwnershipMode,
                    str(
                        state.get("background_ownership_mode")
                        or DEFAULT_BACKGROUND_OWNERSHIP_MODE
                    ),
                ),
                shutdown_policy=cast(
                    BackgroundProcessShutdownPolicy,
                    str(
                        state.get("background_shutdown_policy")
                        or DEFAULT_BACKGROUND_SHUTDOWN_POLICY
                    ),
                ),
                agent_id=_agent_id_from_context(context),
                session_id=_session_id_from_context(context),
                request_id=(
                    context.get("request_id")
                    if isinstance(context, dict)
                    and isinstance(context.get("request_id"), str)
                    else None
                ),
            )
            if background.status == "running":
                output_path = str(background.output_path)
                background_id = background.process_id
                message = (
                    f"Command running in background with ID: {background_id}. "
                    f"Output is being written to: {output_path}"
                )
                if include_cwd:
                    message = _apply_cwd_lines(
                        message,
                        start_cwd=working_directory,
                        end_cwd=working_directory,
                        cwd_persistence=False,
                    )
                return self._result(
                    max_output_chars=int(
                        state["config"].get("max_output_chars", 10000)
                    ),
                    tool_use_id=tool_use_id,
                    message=message,
                    success=True,
                    extra={
                        "background": True,
                        "background_id": background_id,
                        "output_path": output_path,
                        "pid": int(background.pid),
                    },
                )
            output = (
                background.output_path.read_text(encoding="utf-8", errors="replace")
                if background.output_path.exists()
                else ""
            )
            if background.status == "succeeded":
                message = self._format_success_output(output)
                if include_cwd:
                    message = _apply_cwd_lines(
                        message,
                        start_cwd=working_directory,
                        end_cwd=working_directory,
                        cwd_persistence=False,
                    )
                return self._result(
                    max_output_chars=int(
                        state["config"].get("max_output_chars", 10000)
                    ),
                    tool_use_id=tool_use_id,
                    message=message,
                    success=True,
                )
            message = self._format_failure_output(
                exit_code=int(background.exit_code or 0),
                output=output,
            )
            if include_cwd:
                message = _apply_cwd_lines(
                    message,
                    start_cwd=working_directory,
                    end_cwd=working_directory,
                    cwd_persistence=False,
                )
            return self._result(
                max_output_chars=int(state["config"].get("max_output_chars", 10000)),
                tool_use_id=tool_use_id,
                message=message,
                success=False,
            )

        # Resolve the working directory from the most recent bash tool-result
        # ``end_cwd`` in the session, falling back to the configured working
        # directory. This makes ``cd`` persist between commands the way the
        # upstream Claude Code Bash tool description says it does. When cwd
        # persistence is disabled, every command starts in the configured
        # working directory and no ``end_cwd`` metadata is emitted.
        if cwd_persistence:
            stored_cwd = _last_bash_end_cwd_from_context(context)
            if stored_cwd is not None:
                resolved = _resolve_stored_cwd(stored_cwd, working_directory)
            else:
                resolved = str(Path(working_directory).resolve())
        else:
            resolved = str(Path(working_directory).resolve())

        foreground = self._execute_foreground(
            command.strip(),
            timeout_ms=timeout_ms,
            working_directory=resolved,
            cancellation=cancellation,
        )
        exit_code = int(foreground["exit_code"])
        output = str(foreground["output"] or "")
        end_cwd = str(foreground.get("cwd") or resolved)
        if foreground["success"]:
            message = self._format_success_output(output)
        else:
            message = self._format_failure_output(exit_code=exit_code, output=output)
        if include_cwd:
            message = _apply_cwd_lines(
                message,
                start_cwd=resolved,
                end_cwd=end_cwd,
                cwd_persistence=cwd_persistence,
            )
        extra: Dict[str, Any] = {}
        if cwd_persistence:
            stored = _cwd_for_storage(end_cwd, working_directory)
            extra["metadata"] = {"bash": {"end_cwd": stored}}
        if foreground.get("cancelled"):
            extra["cancelled"] = True
        return self._result(
            max_output_chars=int(state["config"].get("max_output_chars", 10000)),
            tool_use_id=tool_use_id,
            message=message,
            success=bool(foreground["success"]),
            extra=extra or None,
        )

    def format_tool_result(self, result: Dict[str, Any], state: Dict[str, Any]) -> Any:
        content = result.get("anthropic_content")
        if isinstance(content, list) and all(
            isinstance(item, dict) for item in content
        ):
            return make_provider_native_tool_result(
                format=FORMAT_ANTHROPIC_MESSAGES,
                content=content,
                text=str(result.get("text") or ""),
            )
        if result.get("success"):
            return str(result.get("text") or "")
        return f"Error: {result.get('text') or result.get('error') or ''}"

    def to_display_format(
        self,
        text: str,
        result: Dict[str, Any],
        state: Dict[str, Any],
    ) -> Dict[str, Any]:
        return {
            "type": "text",
            "content": text,
            "single_line": "Bash command",
        }


__all__ = ["ClaudeBashTool", "BASH_SCHEMA"]
