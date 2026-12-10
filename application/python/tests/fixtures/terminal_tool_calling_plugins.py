"""No-network provider/tool pair for terminal session-freshness tests.

``ToolCallingTerminalProvider`` answers the first turn of a request with a
tool call and the turn after the tool result with plain text. One request
therefore stores a real multi-message turn: assistant tool call, tool result,
assistant answer. ``TerminalEchoTool`` is the no-op tool being called.

Either turn can be put on hold through the provider configuration
(``block_first_turn`` / ``block_second_turn``). The module-level gate helpers
below tell a test when the background request has reached a turn and let it
continue, so a test can act at a known point of a running request instead of
depending on timing.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import threading
from typing import Any, Dict, Iterator, List, Optional, Tuple

from agent_core.types import ProviderPlugin, ToolPlugin

PROVIDER_NAME = "terminal_fixture_tool_calling"
TOOL_NAME = "terminal_fixture_echo"
FINAL_ANSWER = "Answer after the tool call."

TOOL_CALL = {
    "id": "call_terminal_fixture_echo",
    "type": "function",
    "function": {"name": TOOL_NAME, "arguments": "{}"},
}


@dataclass(frozen=True)
class _TurnGate:
    started: threading.Event = field(default_factory=threading.Event)
    release: threading.Event = field(default_factory=threading.Event)


_turn_gates = {"first": _TurnGate(), "second": _TurnGate()}


def reset_terminal_fixture_provider() -> None:
    """Clear the turn gates left behind by a previous test."""

    for gate in _turn_gates.values():
        gate.started.clear()
        gate.release.clear()


def wait_for_turn(turn: str, timeout: float = 10.0) -> bool:
    """Wait until a request reaches ``turn`` (``"first"`` or ``"second"``)."""

    return _turn_gates[turn].started.wait(timeout)


def release_turn(turn: str) -> None:
    """Let a provider call held at ``turn`` continue."""

    _turn_gates[turn].release.set()


@dataclass
class ToolCallingTerminalProvider(ProviderPlugin):
    """Tool-calling provider whose turns can be put on hold."""

    name: str = PROVIDER_NAME
    version: str = "0.1.0"

    def get_config_schema(self) -> Dict[str, Any]:
        return {
            "model": {"type": "string", "required": True},
            "block_first_turn": {"type": "boolean", "default": False},
            "block_second_turn": {"type": "boolean", "default": False},
            "turn_timeout": {"type": "number", "default": 30.0},
        }

    def init(self, config: Dict[str, Any]) -> Dict[str, Any]:
        return {"config": dict(config), "runtime_state": {}}

    def to_native_messages(
        self,
        messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        return list(messages)

    def from_native_messages(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        return list(native_messages)

    def initialize_request(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        request_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        return list(native_messages), {**state, "runtime_state": {}}

    @staticmethod
    def _is_second_turn(native_messages: List[Dict[str, Any]]) -> bool:
        return any(message.get("role") == "tool" for message in native_messages)

    def _reply(
        self, native_messages: List[Dict[str, Any]], state: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Announce the current turn, hold there if configured, then answer."""

        second_turn = self._is_second_turn(native_messages)
        turn = "second" if second_turn else "first"
        gate = _turn_gates[turn]
        gate.started.set()
        if (state.get("config") or {}).get(f"block_{turn}_turn"):
            timeout = float((state.get("config") or {}).get("turn_timeout") or 30.0)
            gate.release.wait(timeout)
        if second_turn:
            return {"role": "assistant", "content": FINAL_ANSWER}
        return {
            "role": "assistant",
            "content": "",
            "metadata": {"tool_calls": [dict(TOOL_CALL)]},
        }

    def call_api(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        request_id: Optional[str] = None,
    ) -> Tuple[
        List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]
    ]:
        final = self._reply(native_messages, state)
        return [], [final], [*native_messages, final], state

    def stream_api(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        request_id: Optional[str] = None,
    ) -> Iterator[Dict[str, Any]]:
        final = self._reply(native_messages, state)
        tool_calls = (final.get("metadata") or {}).get("tool_calls")
        if tool_calls:
            yield {"tool_calls": tool_calls}
            return
        for character in final["content"]:
            yield {"content": character}

    def process_chunk(
        self,
        native_chunk: Dict[str, Any],
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
    ) -> Tuple[
        List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]
    ]:
        runtime_state = dict(state.get("runtime_state") or {})
        if native_chunk.get("tool_calls"):
            runtime_state["tool_calls"] = list(native_chunk["tool_calls"])
        content = str(native_chunk.get("content") or "")
        runtime_state["content"] = str(runtime_state.get("content") or "") + content
        new_state = {**state, "runtime_state": runtime_state}
        partial = (
            [{"role": "assistant", "content": content, "metadata": {}}]
            if content
            else []
        )
        return partial, [], list(native_messages), new_state

    def finalize(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
        runtime_state = state.get("runtime_state") or {}
        tool_calls = runtime_state.get("tool_calls") or []
        if tool_calls:
            final: Dict[str, Any] = {
                "role": "assistant",
                "content": "",
                "metadata": {"tool_calls": list(tool_calls)},
            }
        else:
            content = str(runtime_state.get("content") or "")
            if not content:
                return [], list(native_messages), state
            final = {"role": "assistant", "content": content}
        return [final], [*native_messages, final], state


class TerminalEchoTool(ToolPlugin):
    """No-op tool that ``ToolCallingTerminalProvider`` calls."""

    name: str = TOOL_NAME
    version: str = "0.1.0"

    def get_config_schema(self) -> Dict[str, Any]:
        return {}

    def init(self, config: Dict[str, Any]) -> Dict[str, Any]:
        return {"config": dict(config)}

    def get_tool_schemas(
        self, state: Dict[str, Any], *, prepared: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        return [
            {
                "type": "function",
                "function": {
                    "name": TOOL_NAME,
                    "description": "Return a fixed string. Test fixture tool.",
                    "parameters": {"type": "object", "properties": {}},
                },
            }
        ]

    def execute_tool(
        self,
        tool_name: Optional[str],
        payload: Any,
        state: Dict[str, Any],
        **kwargs: Any,
    ) -> Dict[str, Any]:
        if tool_name != TOOL_NAME:
            return {"success": False, "error": f"Unknown tool: {tool_name}"}
        return {"success": True, "result": "fixture tool ran"}

    def format_tool_result(self, result: Dict[str, Any], state: Dict[str, Any]) -> str:
        return str(result.get("result") or result.get("error") or "")


__all__ = [
    "FINAL_ANSWER",
    "PROVIDER_NAME",
    "TOOL_NAME",
    "TerminalEchoTool",
    "ToolCallingTerminalProvider",
    "release_turn",
    "reset_terminal_fixture_provider",
    "wait_for_turn",
]
