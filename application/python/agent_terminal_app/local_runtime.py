from __future__ import annotations

from dataclasses import dataclass, replace
import hashlib
import json
import math
from pathlib import Path
import threading
from typing import Any, Callable, Collection, Dict, Literal, Mapping, Sequence

from agent_app import (
    AgentApplication,
    CompactHistory,
    InMemoryApplicationNotificationStore,
    SessionReadSource,
    SessionRequestError,
)
from agent_app.sessions import FilesystemSnapshotSelectionStore

from .runtime_environment import collect_additional_dotenv_values
from .runtime_layout import RuntimeLayout, load_runtime_layout


RunStatus = Literal["succeeded", "failed", "cancelled", "interrupted"]
RunPersistence = Literal["persisted", "ephemeral"]
RunProgressKind = Literal[
    "request_started",
    "assistant_started",
    "assistant_message",
    "assistant_progress",
    "tool_started",
    "tool_progress",
    "tool_completed",
    "request_failed",
    "request_cancelled",
    "request_completed",
]
ProgressCallback = Callable[["RunProgress"], None]
_PROGRESS_MESSAGE_LIMIT = 240
_PROGRESS_ID_LIMIT = 160
_CLI_RESULT_OUTPUT_JSON_LIMIT = 6_000


@dataclass(frozen=True)
class RunError:
    category: str
    message: str

    def to_dict(self) -> Dict[str, str]:
        return {
            "category": self.category,
            "message": self.message,
        }


@dataclass(frozen=True)
class RunProgress:
    kind: RunProgressKind
    session_id: str
    request_id: str
    message: str
    tool_name: str | None = None
    tool_call_id: str | None = None
    sequence: int | None = None
    message_index: int | None = None
    content_length: int | None = None
    content_truncated: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "kind": self.kind,
            "session_id": self.session_id,
            "request_id": self.request_id,
            "message": self.message,
            "tool_name": self.tool_name,
            "tool_call_id": self.tool_call_id,
            "sequence": self.sequence,
            "message_index": self.message_index,
            "content_length": self.content_length,
            "content_truncated": self.content_truncated,
        }


@dataclass(frozen=True)
class AgentRunResult:
    status: RunStatus
    session_id: str
    request_id: str
    agent_id: str
    persistence: RunPersistence
    output_text: str
    final_messages: tuple[Mapping[str, Any], ...]
    final_message_indices: tuple[int, ...] = ()
    error: RunError | None = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "session_id": self.session_id,
            "request_id": self.request_id,
            "agent_id": self.agent_id,
            "persistence": self.persistence,
            "output_text": self.output_text,
            "final_messages": list(self.final_messages),
            "final_message_indices": list(self.final_message_indices),
            "error": self.error.to_dict() if self.error is not None else None,
        }

    def to_compact_dict(self) -> Dict[str, Any]:
        """Return the bounded representation used by ordinary CLI JSON."""

        output_text = _bounded_json_string(
            self.output_text,
            max_encoded_chars=_CLI_RESULT_OUTPUT_JSON_LIMIT,
        )
        return {
            "status": self.status,
            "session_id": self.session_id,
            "request_id": self.request_id,
            "agent_id": self.agent_id,
            "persistence": self.persistence,
            "output_text": output_text,
            "output_text_length": len(self.output_text),
            "output_text_truncated": len(output_text) < len(self.output_text),
            "final_message_indices": list(self.final_message_indices),
            "error": self.error.to_dict() if self.error is not None else None,
        }


@dataclass(frozen=True)
class AgentRunInspection:
    agent_id: str
    model: str | None
    reasoning_settings: Mapping[str, Any]
    instructions: str

    def to_dict(self, *, include_instructions: bool = False) -> Dict[str, Any]:
        result = {
            "agent_id": self.agent_id,
            "model": self.model,
            "reasoning_settings": self.reasoning_settings,
            "instructions_length": len(self.instructions),
            "instructions_sha256": hashlib.sha256(
                self.instructions.encode("utf-8")
            ).hexdigest(),
        }
        if include_instructions:
            result["instructions"] = self.instructions
        return result


@dataclass(frozen=True)
class SessionSnapshotSummary:
    snapshot_id: str
    session_id: str
    created_at: str
    reason: str
    metadata: Mapping[str, Any]
    message_count: int
    selected: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "snapshot_id": self.snapshot_id,
            "session_id": self.session_id,
            "created_at": self.created_at,
            "reason": self.reason,
            "metadata": self.metadata,
            "message_count": self.message_count,
            "selected": self.selected,
        }


@dataclass(frozen=True)
class SessionSnapshotInventory:
    session_id: str
    selected_snapshot_id: str | None
    snapshots: tuple[SessionSnapshotSummary, ...]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "selected_snapshot_id": self.selected_snapshot_id,
            "snapshots": [snapshot.to_dict() for snapshot in self.snapshots],
        }


def _bounded_text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    normalized = " ".join(value.split())
    if len(normalized) <= _PROGRESS_MESSAGE_LIMIT:
        return normalized
    return normalized[: _PROGRESS_MESSAGE_LIMIT - 3] + "..."


def _bounded_json_string(value: str, *, max_encoded_chars: int) -> str:
    """Bound a string by its JSON-encoded physical-line contribution."""

    if len(json.dumps(value, ensure_ascii=False)) <= max_encoded_chars:
        return value
    low = 0
    high = len(value)
    while low < high:
        midpoint = (low + high + 1) // 2
        encoded_length = len(json.dumps(value[:midpoint], ensure_ascii=False))
        if encoded_length <= max_encoded_chars:
            low = midpoint
        else:
            high = midpoint - 1
    return value[:low]


def _bounded_identifier(value: Any) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    if len(value) <= _PROGRESS_ID_LIMIT:
        return value
    return value[: _PROGRESS_ID_LIMIT - 3] + "..."


def _event_identity(event: Mapping[str, Any]) -> tuple[str, str]:
    session_id = event.get("session_id")
    request_id = event.get("request_id")
    return (
        session_id if isinstance(session_id, str) else "",
        request_id if isinstance(request_id, str) else "",
    )


def _tool_call_identity(call: Any) -> tuple[str | None, str | None]:
    if not isinstance(call, dict):
        return None, None
    call_id = call.get("id") or call.get("tool_call_id")
    function = call.get("function")
    name = function.get("name") if isinstance(function, dict) else call.get("name")
    return (
        _bounded_identifier(name),
        _bounded_identifier(call_id),
    )


def _tool_result_identity(message: Any) -> tuple[str | None, str | None, str]:
    if not isinstance(message, dict):
        return None, None, ""
    metadata = message.get("metadata")
    metadata = metadata if isinstance(metadata, dict) else {}
    tool_name = metadata.get("tool_name")
    call_id = metadata.get("tool_call_id")
    display = metadata.get("display")
    preview = ""
    if isinstance(display, dict):
        preview = _bounded_text(
            display.get("single_line")
            or display.get("content_text")
            or display.get("text_fallback")
        )
    if not preview:
        preview = _bounded_text(message.get("content"))
    return (
        _bounded_identifier(tool_name),
        _bounded_identifier(call_id),
        preview,
    )


def _message_index(event: Mapping[str, Any], offset: int) -> int | None:
    start_index = event.get("start_index")
    if isinstance(start_index, int) and not isinstance(start_index, bool):
        return start_index + offset
    return None


def normalize_run_progress(event: Mapping[str, Any]) -> tuple[RunProgress, ...]:
    """Convert one public request event into bounded convenience progress."""

    event_type = event.get("type")
    session_id, request_id = _event_identity(event)

    if event_type == "request_started":
        return (
            RunProgress(
                kind="request_started",
                session_id=session_id,
                request_id=request_id,
                message="Request started",
            ),
        )
    if event_type == "assistant_message" and event.get("phase") == "start":
        return (
            RunProgress(
                kind="assistant_started",
                session_id=session_id,
                request_id=request_id,
                message="Assistant response started",
            ),
        )
    if event_type == "final":
        progress = []
        for offset, message in enumerate(event.get("messages") or []):
            if not isinstance(message, dict) or message.get("role") != "assistant":
                continue
            content = message.get("content")
            content = content if isinstance(content, str) else ""
            preview = _bounded_text(content)
            progress.append(
                RunProgress(
                    kind="assistant_message",
                    session_id=session_id,
                    request_id=request_id,
                    message=preview or "Assistant message completed",
                    message_index=_message_index(event, offset),
                    content_length=len(content),
                    content_truncated=len(preview) < len(content),
                )
            )
        return tuple(progress)
    if event_type == "tool_calls":
        progress: list[RunProgress] = []
        message_index = event.get("message_index")
        message_index = (
            message_index
            if isinstance(message_index, int) and not isinstance(message_index, bool)
            else None
        )
        for call in event.get("tool_calls") or []:
            tool_name, call_id = _tool_call_identity(call)
            progress.append(
                RunProgress(
                    kind="tool_started",
                    session_id=session_id,
                    request_id=request_id,
                    message=(
                        f"Tool call: {tool_name}"
                        if tool_name is not None
                        else "Tool call"
                    ),
                    tool_name=tool_name,
                    tool_call_id=call_id,
                    message_index=message_index,
                )
            )
        return tuple(progress)
    if event_type == "tool_results":
        progress = []
        for offset, message in enumerate(event.get("messages") or []):
            tool_name, call_id, preview = _tool_result_identity(message)
            canonical_content = ""
            if isinstance(message, dict):
                raw_content = message.get("content")
                if isinstance(raw_content, str):
                    canonical_content = raw_content
            normalized_content = " ".join(canonical_content.split())
            label = (
                f"Tool completed: {tool_name}"
                if tool_name is not None
                else "Tool completed"
            )
            if preview:
                label = f"{label} — {preview}"
            progress.append(
                RunProgress(
                    kind="tool_completed",
                    session_id=session_id,
                    request_id=request_id,
                    message=_bounded_text(label),
                    tool_name=tool_name,
                    tool_call_id=call_id,
                    message_index=_message_index(event, offset),
                    content_length=len(canonical_content),
                    content_truncated=preview != normalized_content,
                )
            )
        return tuple(progress)
    if event_type == "error":
        return (
            RunProgress(
                kind="request_failed",
                session_id=session_id,
                request_id=request_id,
                message="Request failed",
            ),
        )
    if event_type == "request_cancelled":
        return (
            RunProgress(
                kind="request_cancelled",
                session_id=session_id,
                request_id=request_id,
                message="Request cancelled",
            ),
        )
    if event_type == "request_completed":
        return (
            RunProgress(
                kind="request_completed",
                session_id=session_id,
                request_id=request_id,
                message="Request completed",
            ),
        )
    return ()


def _resolve_config_path(
    config_path: str | Path | None,
    layout: RuntimeLayout,
) -> Path:
    if config_path is not None:
        resolved = Path(config_path).expanduser().resolve()
        if not resolved.is_file():
            raise FileNotFoundError(f"Crystal Lattice config not found: {resolved}")
        return resolved

    for candidate in (
        layout.user_path("local_config"),
        layout.user_path("home_config"),
    ):
        if candidate.is_file():
            return candidate.resolve()
    raise FileNotFoundError(
        "Crystal Lattice config not found; create ./.crystal/config.json, "
        "~/.crystal/config.json, or pass config_path"
    )


class LocalAgentRuntime:
    """Context-managed local runtime for configured agent tasks."""

    def __init__(
        self,
        *,
        application: AgentApplication,
        notification_store: InMemoryApplicationNotificationStore,
        config_path: Path,
        session_root: Path,
    ) -> None:
        self._application = application
        self._notification_store = notification_store
        self.config_path = config_path
        self.session_root = session_root
        self._close_lock = threading.Lock()
        self._closed = False

    @property
    def application(self) -> AgentApplication:
        self._require_open()
        return self._application

    def _require_open(self) -> None:
        if self._closed:
            raise RuntimeError("LocalAgentRuntime is closed")

    def __enter__(self) -> "LocalAgentRuntime":
        self._require_open()
        return self

    def __exit__(self, _exc_type: Any, _exc: Any, _traceback: Any) -> None:
        self.close()

    def close(self) -> None:
        with self._close_lock:
            if self._closed:
                return
            self._closed = True
        try:
            self._application.close()
        finally:
            self._notification_store.close()

    def list_agents(self) -> tuple[str, ...]:
        self._require_open()
        return tuple(self._application.list_agents())

    def list_agent_descriptors(self) -> tuple[Mapping[str, Any], ...]:
        """Return ordered configured-agent display and effective run metadata."""

        self._require_open()
        return tuple(self._application.list_agent_run_descriptors())

    def describe_agent(self, agent_id: str) -> Mapping[str, Any]:
        """Return safe effective run metadata for one configured agent."""

        self._require_open()
        return self._application.describe_agent_run(agent_id)

    def list_models(self, agent_id: str) -> tuple[Mapping[str, Any], ...]:
        """Discover model descriptors for a configured agent.

        Reuses generic plugin discovery and caching. Model IDs, order, and
        additional plugin metadata are preserved; discovery may fetch a
        catalog but does not create a session or send an inference request.
        """
        self._require_open()
        return tuple(self._application.list_agent_models(agent_id))

    def run(
        self,
        prompt: str,
        *,
        agent_id: str | None = None,
        session_id: str | None = None,
        metadata: Mapping[str, Any] | None = None,
        multipart_content: Sequence[Mapping[str, Any]] | None = None,
        overrides: Mapping[str, Any] | None = None,
        stream: bool = True,
        timeout: float | None = None,
        on_progress: ProgressCallback | None = None,
        persistence: RunPersistence = "persisted",
        instructions_append: str | None = None,
    ) -> AgentRunResult:
        self._require_open()
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("prompt must be a non-empty string")
        if bool(agent_id) == bool(session_id):
            raise ValueError("exactly one of agent_id or session_id is required")
        if persistence not in {"persisted", "ephemeral"}:
            raise ValueError("persistence must be 'persisted' or 'ephemeral'")
        if session_id is not None and persistence == "ephemeral":
            raise ValueError(
                "ephemeral runs cannot continue a persisted session; "
                "use persistence='persisted'"
            )
        overrides = self._instruction_overrides(overrides, instructions_append)
        if timeout is not None and (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(float(timeout))
            or float(timeout) <= 0
        ):
            raise ValueError("timeout must be a finite positive number")

        core: Any | None = None
        base_config: Dict[str, Any] | None = None
        # The run's settings also configure the core built for the session this
        # run creates, so a setting only the request supplies (``model``) is
        # available to the plugins from the start; they stay request-scoped.
        run_overrides = dict(overrides) if overrides is not None else None
        if agent_id is not None:
            if persistence == "ephemeral":
                core, base_config, session = self._application.create_session_ephemeral(
                    agent_id, overrides=run_overrides
                )
            else:
                core, base_config, session = self._application.create_session(
                    agent_id, overrides=run_overrides
                )
            selected_agent_id = agent_id
        else:
            assert session_id is not None
            session = self._application.load_session_record(session_id)
            if session is None:
                raise KeyError(f"Session {session_id!r} not found")
            raw_agent_id = (
                session.metadata.get("agent_id")
                if isinstance(session.metadata, dict)
                else None
            )
            if not isinstance(raw_agent_id, str) or not raw_agent_id:
                raise ValueError(
                    f"Session {session_id!r} has no configured agent identity"
                )
            selected_agent_id = raw_agent_id

        active_request_id: str | None = None
        progress_sequence = 0
        final_message_indices: tuple[int, ...] = ()

        def observe(event: Dict[str, Any]) -> None:
            nonlocal active_request_id, final_message_indices, progress_sequence
            request_id = event.get("request_id")
            if isinstance(request_id, str) and request_id:
                active_request_id = request_id
            if event.get("type") == "final":
                messages = [
                    item
                    for item in event.get("messages") or []
                    if isinstance(item, dict)
                ]
                start_index = event.get("start_index")
                if isinstance(start_index, int) and not isinstance(start_index, bool):
                    final_message_indices = tuple(
                        start_index + offset for offset in range(len(messages))
                    )
            if on_progress is None:
                return
            for progress in normalize_run_progress(event):
                progress_sequence += 1
                on_progress(replace(progress, sequence=progress_sequence))

        try:
            normalized_metadata = dict(metadata) if metadata is not None else None
            normalized_multipart = (
                [dict(part) for part in multipart_content]
                if multipart_content is not None
                else None
            )
            normalized_overrides = run_overrides
            if persistence == "ephemeral":
                assert core is not None
                assert base_config is not None
                result = self._application.run_ephemeral_request_with_message(
                    core,
                    base_config,
                    session,
                    role="user",
                    content=prompt,
                    metadata=normalized_metadata,
                    multipart_content=normalized_multipart,
                    overrides=normalized_overrides,
                    stream=stream,
                    on_event=observe,
                    timeout=timeout,
                )
            else:
                result = self._application.run_session_request_with_message(
                    session.session_id,
                    role="user",
                    content=prompt,
                    metadata=normalized_metadata,
                    multipart_content=normalized_multipart,
                    overrides=normalized_overrides,
                    stream=stream,
                    on_event=observe,
                    timeout=timeout,
                )
        except KeyboardInterrupt:
            if active_request_id is not None:
                self._application.cancel_request(active_request_id)
            raise

        output_text = "\n".join(
            message.get("content", "")
            for message in result.final_messages
            if message.get("role") == "assistant"
            and isinstance(message.get("content"), str)
            and message.get("content")
        )
        error = self._convert_error(result.error)
        return AgentRunResult(
            status=result.status,
            session_id=result.session_id,
            request_id=result.request_id,
            agent_id=selected_agent_id,
            persistence=persistence,
            output_text=output_text,
            final_messages=tuple(result.final_messages),
            final_message_indices=final_message_indices,
            error=error,
        )

    def resend(
        self,
        session_id: str,
        *,
        overrides: Mapping[str, Any] | None = None,
        stream: bool = True,
        timeout: float | None = None,
        on_progress: ProgressCallback | None = None,
        instructions_append: str | None = None,
    ) -> AgentRunResult:
        """Retry a persisted session request without appending a user message."""

        self._require_open()
        if not isinstance(session_id, str) or not session_id:
            raise ValueError("session_id must be a non-empty string")
        if timeout is not None and (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not math.isfinite(float(timeout))
            or float(timeout) <= 0
        ):
            raise ValueError("timeout must be a finite positive number")

        overrides = self._instruction_overrides(overrides, instructions_append)
        session = self._application.load_session_record(session_id)
        if session is None:
            raise KeyError(f"Session {session_id!r} not found")
        raw_agent_id = (
            session.metadata.get("agent_id")
            if isinstance(session.metadata, dict)
            else None
        )
        if not isinstance(raw_agent_id, str) or not raw_agent_id:
            raise ValueError(f"Session {session_id!r} has no configured agent identity")

        active_request_id: str | None = None
        progress_sequence = 0
        final_message_indices: tuple[int, ...] = ()

        def observe(event: Dict[str, Any]) -> None:
            nonlocal active_request_id, final_message_indices, progress_sequence
            request_id = event.get("request_id")
            if isinstance(request_id, str) and request_id:
                active_request_id = request_id
            if event.get("type") == "final":
                messages = [
                    item
                    for item in event.get("messages") or []
                    if isinstance(item, dict)
                ]
                start_index = event.get("start_index")
                if isinstance(start_index, int) and not isinstance(start_index, bool):
                    final_message_indices = tuple(
                        start_index + offset for offset in range(len(messages))
                    )
            if on_progress is None:
                return
            for progress in normalize_run_progress(event):
                progress_sequence += 1
                on_progress(replace(progress, sequence=progress_sequence))

        try:
            result = self._application.run_session_request(
                session_id,
                dict(overrides) if overrides is not None else None,
                stream=stream,
                on_event=observe,
                timeout=timeout,
            )
        except KeyboardInterrupt:
            if active_request_id is not None:
                self._application.cancel_request(active_request_id)
            raise

        output_text = "\n".join(
            message.get("content", "")
            for message in result.final_messages
            if message.get("role") == "assistant"
            and isinstance(message.get("content"), str)
            and message.get("content")
        )
        return AgentRunResult(
            status=result.status,
            session_id=result.session_id,
            request_id=result.request_id,
            agent_id=raw_agent_id,
            persistence="persisted",
            output_text=output_text,
            final_messages=tuple(result.final_messages),
            final_message_indices=final_message_indices,
            error=self._convert_error(result.error),
        )

    @staticmethod
    def _instruction_overrides(
        overrides: Mapping[str, Any] | None,
        instructions_append: str | None,
    ) -> Mapping[str, Any] | None:
        if instructions_append is None:
            return overrides
        if not isinstance(instructions_append, str) or not instructions_append.strip():
            raise ValueError("instructions_append must be a non-empty string")
        return {**(overrides or {}), "system_message_append": instructions_append}

    def inspect_run(
        self,
        *,
        agent_id: str | None = None,
        session_id: str | None = None,
        overrides: Mapping[str, Any] | None = None,
        instructions_append: str | None = None,
    ) -> AgentRunInspection:
        """Inspect effective settings and full instructions without inference.

        Existing-session inspection reads live state without changing the
        selected snapshot. New-agent inspection does not create a session.
        """
        self._require_open()
        resolved = self._instruction_overrides(overrides, instructions_append)
        result = self._application.inspect_agent_run(
            agent_id=agent_id,
            session_id=session_id,
            overrides=dict(resolved) if resolved is not None else None,
        )
        return AgentRunInspection(**result)

    @staticmethod
    def _convert_error(error: SessionRequestError | None) -> RunError | None:
        if error is None:
            return None
        return RunError(category=error.category, message=error.message)

    def cancel_request(self, request_id: str) -> None:
        self._require_open()
        self._application.cancel_request(request_id)

    def list_sessions(
        self,
        *,
        filter_values: Dict[str, object] | None = None,
        apply_filter_defaults: bool = True,
        limit: int | None = None,
        include: Sequence[str] | None = None,
        exclude: Sequence[str] | None = None,
    ) -> Any:
        """Return shared session summaries with optional filtering and projection."""

        self._require_open()
        return self._application.list_session_summaries_document(
            filter_values=filter_values,
            apply_filter_defaults=apply_filter_defaults,
            limit=limit,
            include=include,
            exclude=exclude,
        )

    def get_session_summary(self, session_id: str) -> Mapping[str, Any]:
        """Return one exact shared session summary without collection filters."""

        self._require_open()
        return self._application.get_session_summary(session_id)

    def list_snapshots(self, session_id: str) -> SessionSnapshotInventory:
        """Return path-free read-only snapshot inventory for one session."""

        self._require_open()
        if self._application.load_live_session_record(session_id) is None:
            raise KeyError(f"Session {session_id!r} not found")
        selected_snapshot_id = self._application.inspect_selected_session_snapshot(
            session_id
        )
        snapshots = tuple(
            SessionSnapshotSummary(
                snapshot_id=record.snapshot_id,
                session_id=record.session_id,
                created_at=record.created_at,
                reason=record.reason,
                metadata=record.metadata,
                message_count=record.message_count,
                selected=record.snapshot_id == selected_snapshot_id,
            )
            for record in self._application.list_session_snapshots(session_id)
        )
        return SessionSnapshotInventory(
            session_id=session_id,
            selected_snapshot_id=selected_snapshot_id,
            snapshots=snapshots,
        )

    def list_messages(
        self,
        session_id: str,
        *,
        start: int | None = None,
        end: int | None = None,
        include: Sequence[str] | None = None,
        exclude: Sequence[str] | None = None,
        source: SessionReadSource = "selected",
        snapshot_id: str | None = None,
    ) -> Any:
        """Return one canonical message range with optional JSONPath projection."""

        self._require_open()
        return self._application.list_session_messages_document(
            session_id,
            start=start,
            end=end,
            include=include,
            exclude=exclude,
            source=source,
            snapshot_id=snapshot_id,
        )

    def history(
        self,
        session_id: str,
        *,
        start: int | None = None,
        end: int | None = None,
        roles: Collection[str] | None = None,
        max_messages: int = 100,
        max_content_chars: int = 500,
        max_total_content_chars: int = 20_000,
        source: SessionReadSource = "selected",
        snapshot_id: str | None = None,
    ) -> CompactHistory:
        self._require_open()
        return self._application.get_compact_session_history(
            session_id,
            start=start,
            end=end,
            roles=roles,
            max_messages=max_messages,
            max_content_chars=max_content_chars,
            max_total_content_chars=max_total_content_chars,
            source=source,
            snapshot_id=snapshot_id,
        )

    def get_message(
        self,
        session_id: str,
        index: int,
        *,
        source: SessionReadSource = "selected",
        snapshot_id: str | None = None,
    ) -> Dict[str, Any]:
        self._require_open()
        return self._application.get_session_message(
            session_id,
            index,
            source=source,
            snapshot_id=snapshot_id,
        )


def open_runtime(
    *,
    config_path: str | Path | None = None,
    session_root: str | Path | None = None,
    runtime_layout: RuntimeLayout | None = None,
    env_overrides: Mapping[str, str] | None = None,
) -> LocalAgentRuntime:
    """Open a supported local Crystal Lattice runtime."""

    layout = runtime_layout or load_runtime_layout()
    resolved_config = _resolve_config_path(config_path, layout)
    resolved_sessions = (
        Path(session_root).expanduser().resolve()
        if session_root is not None
        else layout.user_path("default_sessions_dir").resolve()
    )
    resolved_sessions.mkdir(parents=True, exist_ok=True)

    notification_store = InMemoryApplicationNotificationStore()
    resolved_env_overrides = layout.application_env_overrides(
        config_path=resolved_config,
        session_root=resolved_sessions,
        env_overrides=env_overrides,
    )
    try:
        application = AgentApplication(
            resolved_config,
            resolved_sessions,
            application_notification_store=notification_store,
            snapshot_selection_store=FilesystemSnapshotSelectionStore(
                resolved_sessions / ".snapshots"
            ),
            config_env=collect_additional_dotenv_values(resolved_config),
            env_overrides=resolved_env_overrides,
        )
    except Exception:
        notification_store.close()
        raise
    return LocalAgentRuntime(
        application=application,
        notification_store=notification_store,
        config_path=resolved_config,
        session_root=resolved_sessions,
    )


__all__ = [
    "AgentRunResult",
    "AgentRunInspection",
    "LocalAgentRuntime",
    "RunError",
    "RunPersistence",
    "RunProgress",
    "RunProgressKind",
    "RunStatus",
    "SessionSnapshotInventory",
    "SessionSnapshotSummary",
    "normalize_run_progress",
    "open_runtime",
]
