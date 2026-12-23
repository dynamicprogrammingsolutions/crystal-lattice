from __future__ import annotations

import threading
from typing import Any, Callable, Dict, Iterator, List, Literal
import traceback  # Add this import at the beginning of your file


from agent_core import AgentCore, MessageRole, Session
from agent_core.tool_result_payloads import TOOL_RESULT_FIELD
from agent_core.types import ProviderRequestCancelled
from .app_context import ApplicationContext


CancellationMode = Literal["soft", "hard"]


class _CancellationSignal:
    """Thread-safe cancellable signal with live callbacks."""

    def __init__(self, *, cancelled: bool = False) -> None:
        self._event = threading.Event()
        self._lock = threading.Lock()
        self._callbacks: Dict[int, Any] = {}
        self._next_token = 0
        if cancelled:
            self._event.set()

    def is_cancelled(self) -> bool:
        return self._event.is_set()

    def cancel(self) -> None:
        self._event.set()
        with self._lock:
            callbacks = list(self._callbacks.values())
        for callback in callbacks:
            try:
                callback()
            except Exception:
                continue

    def add_callback(self, callback: Any) -> int:
        with self._lock:
            token = self._next_token
            self._next_token += 1
            self._callbacks[token] = callback
            already_cancelled = self._event.is_set()
        if already_cancelled:
            try:
                callback()
            except Exception:
                pass
        return token

    def remove_callback(self, token: int) -> None:
        with self._lock:
            self._callbacks.pop(token, None)


class RequestCancellation:
    """Request stop state with provider and hard-only tool interruption."""

    def __init__(self, *, cancelled: bool = False) -> None:
        self._stop_event = threading.Event()
        self._mode_lock = threading.Lock()
        self._mode: CancellationMode | None = None
        self._provider_signal = _CancellationSignal()
        self._tool_signal = _CancellationSignal()
        if cancelled:
            self.cancel()

    def is_cancelled(self) -> bool:
        return self._stop_event.is_set()

    def cancellation_mode(self) -> CancellationMode | None:
        with self._mode_lock:
            return self._mode

    @property
    def tool_cancellation(self) -> _CancellationSignal:
        return self._tool_signal

    def soft_cancel(self) -> None:
        self._stop_event.set()
        with self._mode_lock:
            if self._mode is None:
                self._mode = "soft"
        self._provider_signal.cancel()

    def cancel(self) -> None:
        self._stop_event.set()
        with self._mode_lock:
            self._mode = "hard"
        self._provider_signal.cancel()
        self._tool_signal.cancel()

    def add_callback(self, callback: Any) -> int:
        """Register provider interruption for either cancellation mode."""

        return self._provider_signal.add_callback(callback)

    def remove_callback(self, token: int) -> None:
        self._provider_signal.remove_callback(token)


class ToolLoopCheckpointError(RuntimeError):
    """Raised when a checkpoint cannot be safely persisted."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


class ToolLoopRunner:
    """Run the application-layer tool loop for a single request.

    A new instance is created for each request/loop and discarded once the
    loop finishes, either successfully or with an error. The implementation
    is extracted from :meth:`AgentApplication.send_request` so that the
    application class can delegate tool-handling concerns to this helper.
    """

    def __init__(
        self,
        *,
        core: AgentCore,
        config: Dict[str, Any],
        request_id: str,
        tool_loop_cfg: Any,
        app_context: ApplicationContext,
        base_config: Dict[str, Any],
        overrides: Dict[str, Any] | None = None,
        cancel_callback: Any | None = None,
        cancellation: RequestCancellation | None = None,
        on_session_checkpoint: Callable[[Session], Session | None] | None = None,
        session_for_phase: Callable[[Session], Session | None] | None = None,
        config_for_session: Callable[[Session], Dict[str, Any] | None] | None = None,
    ) -> None:
        self._core = core
        self._config = config
        self._request_id = request_id
        self._tool_loop_cfg = tool_loop_cfg
        self._app_context = app_context
        self._base_config = dict(base_config)
        self._overrides = dict(overrides or {})
        self._cancel_callback = cancel_callback
        self._cancellation = cancellation
        self._on_session_checkpoint = on_session_checkpoint
        self._session_for_phase = session_for_phase
        self._config_for_session = config_for_session

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _extract_tool_calls(self, messages: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        return self._core.extract_tool_calls_from_messages(messages)

    def _extract_pending_tool_calls_from_session(self, session: Session) -> List[Dict[str, Any]]:
        """Return tool_calls from the last assistant message, if not yet answered.

        We only auto-resume the tool loop when the assistant-with-tool_calls is
        still the unresolved tail of the conversation. Any later tool, user, or
        assistant message means the conversation already moved on.
        """

        last_tc_index: int | None = None
        last_tc_calls: List[Dict[str, Any]] = []

        for idx, message in enumerate(session.messages):
            if message.role != "assistant":
                continue
            metadata = message.metadata or {}
            calls = metadata.get("tool_calls") or []
            if isinstance(calls, list) and calls:
                last_tc_index = idx
                last_tc_calls = [c for c in calls if isinstance(c, dict)]

        if last_tc_index is None or not last_tc_calls:
            return []

        for msg in session.messages[last_tc_index + 1 :]:
            if msg.role in {"tool", "user", "assistant"}:
                return []

        return last_tc_calls

    def _is_cancelled(self) -> bool:
        cancellation = getattr(self, "_cancellation", None)
        if cancellation is not None:
            try:
                return bool(cancellation.is_cancelled())
            except Exception:
                return False
        cb = getattr(self, "_cancel_callback", None)
        if cb is None:
            return False
        try:
            return bool(cb())
        except Exception:
            return False

    def _request_cancelled_event(self, session: Session) -> Dict[str, Any]:
        cancellation = getattr(self, "_cancellation", None)
        mode = (
            cancellation.cancellation_mode()
            if cancellation is not None
            else "hard"
        )
        return {
            "type": "request_cancelled",
            "session_id": session.session_id,
            "request_id": self._request_id,
            "cancellation_mode": mode or "hard",
        }

    def _refresh_runtime(self, session: Session) -> Session:
        session_for_phase = getattr(self, "_session_for_phase", None)
        if session_for_phase is not None:
            updated_session = session_for_phase(session)
            if isinstance(updated_session, Session):
                session = updated_session

        config_for_session = getattr(self, "_config_for_session", None)
        if config_for_session is not None:
            updated = config_for_session(session)
            if isinstance(updated, dict):
                self._config = updated

        return session

    def _checkpoint_session(self, session: Session) -> Session:
        handler = getattr(self, "_on_session_checkpoint", None)
        if handler is None:
            return session
        checkpointed = handler(session)
        return checkpointed if isinstance(checkpointed, Session) else session

    def _run_llm_phase(
        self,
        session: Session,
        *,
        stream: bool,
    ) -> Iterator[Dict[str, Any]]:
        """Run a single LLM phase, yielding events as they occur.

        For non-streaming requests a single ``final`` event is yielded.
        For streaming requests, ``partial`` events are yielded as chunks
        arrive from :meth:`AgentCore.send_request_stream`, along with
        a per-phase assistant message lifecycle signal:

        - ``{"type": "assistant_message", "phase": "start", ...}``
        - ``{"type": "assistant_message", "phase": "end", ...}``

        The updated session and final assistant messages for the phase
        are returned via ``StopIteration.value`` as
        ``(final_session, final_messages)``.
        """

        core = self._core
        session = self._refresh_runtime(session)
        config = self._config
        rid = self._request_id
        start_index = len(session.messages)

        if not stream:
            if self._is_cancelled():
                yield self._request_cancelled_event(session)
                return session, []

            try:
                next_session, final_messages = core.send_request(
                    session,
                    config,
                    request_id=rid,
                    cancellation=self._cancellation,
                    context=self._app_context.build_core_handoff_context(
                        base_config=self._base_config,
                        config=self._config,
                        extra={
                            "overrides": dict(self._overrides),
                            **(
                                {"cancellation": self._cancellation}
                                if self._cancellation is not None
                                else {}
                            ),
                        },
                    ),
                )
            except ProviderRequestCancelled:
                yield self._request_cancelled_event(session)
                return session, []

            # Emit the public final event first so that external
            # consumers see the completed assistant reply before any
            # internal checkpoint markers.
            yield {
                "type": "final",
                "session_id": next_session.session_id,
                "request_id": rid,
                "start_index": start_index,
                "messages": final_messages,
            }

            # Internal checkpoint is emitted *after* the final event so
            # that session persistence and checkpoint cursors align with
            # the visible assistant messages.
            checkpoint_session = self._checkpoint_session(next_session)
            yield {
                "type": "session_checkpoint",
                "session_id": checkpoint_session.session_id,
                "request_id": rid,
                "session": checkpoint_session,
            }
            return checkpoint_session, final_messages

        # Streaming: yield partial and final events directly from
        # send_request_stream so that callers see true streaming
        # behaviour without per-phase buffering.
        current_session = session
        final_session = session
        checkpoint_session = final_session
        final_messages: List[Dict[str, Any]] = []
        started = False

        try:
            for chunk in core.send_request_stream(
                session,
                config,
                request_id=rid,
                cancellation=self._cancellation,
                context=self._app_context.build_core_handoff_context(
                    base_config=self._base_config,
                    config=self._config,
                    extra={
                        "overrides": dict(self._overrides),
                        **(
                            {"cancellation": self._cancellation}
                            if self._cancellation is not None
                            else {}
                        ),
                    },
                ),
            ):
                if self._is_cancelled():
                    yield self._request_cancelled_event(current_session)
                    return current_session, []

                ctype = chunk.get("type")

                if ctype == "partial":
                    if not started:
                        started = True
                        # Signal the beginning of a streamed assistant message
                        # so renderers can emit headers before reasoning/content.
                        yield {
                            "type": "assistant_message",
                            "session_id": current_session.session_id,
                            "request_id": rid,
                            "phase": "start",
                            "message_index": start_index,
                        }
                    yield {
                        "type": "partial",
                        "session_id": current_session.session_id,
                        "request_id": rid,
                        "message": chunk["message"],
                    }
                elif ctype == "final":
                    final_session = chunk["session"]
                    final_messages = chunk.get("messages") or []

                    # If no partials were seen, still emit a synthetic
                    # assistant_message start so UIs can treat this as a
                    # regular assistant reply.
                    if final_messages and not started:
                        started = True
                        yield {
                            "type": "assistant_message",
                            "session_id": current_session.session_id,
                            "request_id": rid,
                            "phase": "start",
                            "message_index": start_index,
                        }

                    # Emit the public final event describing the completed
                    # assistant reply.
                    yield {
                        "type": "final",
                        "session_id": final_session.session_id,
                        "request_id": rid,
                        "start_index": start_index,
                        "messages": final_messages,
                    }

                    if started:
                        # Signal end-of-message so renderers can close any
                        # open streaming state before footers are printed.
                        yield {
                            "type": "assistant_message",
                            "session_id": final_session.session_id,
                            "request_id": rid,
                            "phase": "end",
                            "message_index": start_index,
                        }

                    # Internal checkpoint is emitted *after* the final
                    # event so that persistence and checkpoint cursors align
                    # with the visible assistant messages.
                    checkpoint_session = self._checkpoint_session(final_session)
                    yield {
                        "type": "session_checkpoint",
                        "session_id": checkpoint_session.session_id,
                        "request_id": rid,
                        "session": checkpoint_session,
                    }
        except ProviderRequestCancelled:
            yield self._request_cancelled_event(current_session)
            return current_session, []

        return checkpoint_session, final_messages

    def _apply_tool_calls(
        self,
        session: Session,
        tool_calls: List[Dict[str, Any]],
        *,
        stream_tools: bool,
    ) -> Iterator[Dict[str, Any]]:
        """Execute tool calls and yield events.

        Uses :meth:`AgentCore.iter_tool_messages` as the underlying API.
        When ``stream_tools`` is True, partial payloads are emitted as
        ``tool_partial`` events before the final ``tool_results`` summary.
        The updated session is returned via ``StopIteration.value``.
        """

        core = self._core
        session = self._refresh_runtime(session)
        config = self._config
        rid = self._request_id
        start_index = len(session.messages)

        registry = core._get_tool_interop_registry_for_config(config)

        current_session = session

        # Record the tool_calls event first
        yield {
            "type": "tool_calls",
            "session_id": current_session.session_id,
            "request_id": rid,
            "message_index": (
                len(current_session.messages) - 1
                if current_session.messages
                else None
            ),
            "tool_calls": tool_calls,
        }

        tool_messages: List[Dict[str, Any]] = []
        tool_cancellation = (
            self._cancellation.tool_cancellation
            if self._cancellation is not None
            else None
        )

        for call in tool_calls:
            try:
                inspected_call = registry.inspect_call(call)
                call_id = inspected_call.call_id
            except Exception:
                inspected_call = None
                call_id = None
            last_final: Dict[str, Any] | None = None

            saw_partial = False
            # One tool context per call, shared by execution and the append:
            # the core records the call's framework facts (tool_call_id,
            # started/finished timestamps) into this context, and reusing it
            # for add_message lets the append hook see those facts.
            tool_context = self._app_context.build_tool_context(
                session=current_session,
                request_id=self._request_id,
                base_config=self._base_config,
                config=config,
                extra=(
                    {"cancellation": tool_cancellation}
                    if tool_cancellation is not None
                    else None
                ),
            )
            for item in core.iter_tool_messages(
                [call],
                config,
                cancellation=tool_cancellation,
                context=tool_context,
            ):
                if not isinstance(item, dict):
                    continue
                if "part" in item:
                    if stream_tools:
                        phase = "start" if not saw_partial else "stream"
                        saw_partial = True
                        yield {
                            "type": "tool_partial",
                            "session_id": current_session.session_id,
                            "request_id": rid,
                            "tool_call_id": call_id,
                            "phase": phase,
                            "payload": item,
                        }
                    continue
                last_final = item

            if last_final is None and self._is_cancelled():
                break

            if last_final is None:
                # iter_tool_messages already synthesizes errors for missing tools,
                # but guard defensively in case it yields nothing.
                name = inspected_call.tool_name if inspected_call is not None else None
                metadata: Dict[str, Any] = {
                    "tool_call_id": call_id,
                    "tool_name": name,
                }
                last_final = {
                    "role": "tool",
                    "content": f"Error: no tool handled '{name}'",
                    "metadata": metadata,
                }

            if stream_tools and last_final is not None:
                # Emit an explicit end event so UIs can render headers/footers
                # around streamed tool output without re-parsing tool_results.
                # ``message_index`` is the session index this tool message
                # will occupy once appended below (add_message appends
                # exactly one message per call), so compact renderers can
                # label the call for later expansion by index.
                # The event mirrors the tool message the session will hold.
                # ``toolResult`` repeats the output that ``content`` (and
                # ``metadata.display``) already carry; it stays with the
                # message and is not published a third time.
                event_result = {
                    key: value
                    for key, value in last_final.items()
                    if key != TOOL_RESULT_FIELD
                }
                yield {
                    "type": "tool_partial",
                    "session_id": current_session.session_id,
                    "request_id": rid,
                    "tool_call_id": call_id,
                    "phase": "end",
                    "message_index": len(current_session.messages),
                    "payload": {"result": event_result},
                }

            tool_messages.append(last_final)

            raw_role = last_final.get("role", "tool")
            role: MessageRole
            if raw_role in ("system", "user", "assistant", "tool"):
                role = raw_role  # type: ignore[assignment]
            else:
                role = "tool"  # type: ignore[assignment]
            content = last_final.get("content", "")
            metadata = last_final.get("metadata") or {}
            tool_result = last_final.get(TOOL_RESULT_FIELD)
            current_session = core.add_message(
                current_session,
                role,
                content,
                metadata,
                config=config,
                # Reuse the per-call tool context so the append hook sees
                # the framework facts recorded during execution.
                context=tool_context,
                tool_result=tool_result if isinstance(tool_result, dict) else None,
            )

            if self._is_cancelled():
                break

        # Summarise final tool messages appended to the session.
        if not tool_messages and self._is_cancelled():
            return current_session

        yield {
            "type": "tool_results",
            "session_id": current_session.session_id,
            "request_id": rid,
            "start_index": start_index,
            "messages": tool_messages,
        }

        # Emit a single checkpoint *after* tool_results so that
        # external consumers can align snapshots with the final tool
        # messages for this phase.
        checkpoint_session = self._checkpoint_session(current_session)
        yield {
            "type": "session_checkpoint",
            "session_id": checkpoint_session.session_id,
            "request_id": rid,
            "session": checkpoint_session,
        }

        return checkpoint_session

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run(self, session: Session, *, stream: bool) -> Iterator[Dict[str, Any]]:
        """Execute the full tool loop, yielding application-layer events.

        Streaming and non-streaming follow the same outer control flow; the
        per-phase differences are handled by :meth:`_run_llm_phase`.
        """

        current_session = session
        loops = 0
        max_loops = int(getattr(self._tool_loop_cfg, "max_loops", 8))

        try:
            if self._is_cancelled():
                yield self._request_cancelled_event(current_session)
                return

            # Handle any pending tool_calls already present in the session history
            # before issuing the first LLM call.
            pending = self._extract_pending_tool_calls_from_session(current_session)
            if pending:
                loops += 1
                if loops > max_loops:
                    yield {
                        "type": "error",
                        "session_id": current_session.session_id,
                        "request_id": self._request_id,
                        "detail": "Max tool loop depth exceeded",
                    }
                    return

                gen = self._apply_tool_calls(current_session, pending, stream_tools=stream)
                while True:
                    try:
                        ev = next(gen)
                    except StopIteration as stop:
                        current_session = stop.value
                        break
                    yield ev

            # Main LLM + tool loop
            while True:
                if self._is_cancelled():
                    yield self._request_cancelled_event(current_session)
                    break

                # Run a single LLM phase, yielding events as they arrive
                # and capturing the resulting session and messages via
                # StopIteration.value from the generator.
                gen_phase = self._run_llm_phase(current_session, stream=stream)
                final_session = current_session
                final_messages: List[Dict[str, Any]] = []

                while True:
                    try:
                        ev = next(gen_phase)
                    except StopIteration as stop:
                        try:
                            final_session, final_messages = stop.value  # type: ignore[misc]
                        except Exception:
                            final_session, final_messages = current_session, []
                        break
                    yield ev

                current_session = final_session

                tool_calls = self._extract_tool_calls(final_messages)
                if not tool_calls:
                    break

                loops += 1
                if loops > max_loops:
                    yield {
                        "type": "error",
                        "session_id": current_session.session_id,
                        "request_id": self._request_id,
                        "detail": "Max tool loop depth exceeded",
                    }
                    break

                gen = self._apply_tool_calls(current_session, tool_calls, stream_tools=stream)
                while True:
                    try:
                        ev = next(gen)
                    except StopIteration as stop:
                        current_session = stop.value
                        break
                    yield ev
        except ToolLoopCheckpointError as exc:
            yield {
                "type": "error",
                "session_id": current_session.session_id,
                "request_id": self._request_id,
                "detail": exc.detail,
            }
        except NotImplementedError:
            raise
        except Exception as exc:
            print(f"Error in ToolLoopRunner: {exc}")
            traceback.print_exc()  # Print the stack trace
            yield {
                "type": "error",
                "session_id": current_session.session_id,
                "request_id": self._request_id,
                "detail": str(exc),
            }

        yield {
            "type": "request_completed",
            "session_id": current_session.session_id,
            "request_id": self._request_id,
        }
