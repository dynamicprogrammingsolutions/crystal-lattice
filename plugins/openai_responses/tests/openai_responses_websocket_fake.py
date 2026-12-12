"""In-process stand-in for the ChatGPT Codex Responses WebSocket (unit tests).

Accepts ``response.create`` frames on ``ws://127.0.0.1:<port>/.../responses``
and answers scripted replies, recording every handshake and frame so tests can
assert on the exact wire content. Replies are plain ``response.*`` events in
the shape the backend streams over the socket.
"""

from __future__ import annotations

import json
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Union

from websockets.sync.server import Server, serve

Reply = Union[None, str, List[Dict[str, Any]], Dict[str, Any]]
CLOSE = "close"


def completed_events(
    text: str,
    *,
    response_id: str,
    input_tokens: int = 100,
    cached_tokens: int = 0,
    output_tokens: int = 5,
    output_items: Optional[List[Dict[str, Any]]] = None,
) -> List[Dict[str, Any]]:
    """A minimal successful stream ending in ``response.completed``."""
    items = output_items or [
        {
            "type": "message",
            "id": "msg_" + response_id[-6:],
            "role": "assistant",
            "status": "completed",
            "content": [{"type": "output_text", "text": text, "annotations": []}],
        }
    ]
    return [
        {
            "type": "response.created",
            "response": {"id": response_id, "status": "in_progress"},
        },
        {"type": "response.output_text.delta", "output_index": 0, "delta": text},
        {
            "type": "codex.response.metadata",
            "headers": {"x-codex-turn-state": f"state-{response_id[-6:]}"},
        },
        {"type": "response.output_item.done", "output_index": 0, "item": items[0]},
        {
            "type": "response.completed",
            "response": {
                "id": response_id,
                "status": "completed",
                "output": items,
                "usage": {
                    "input_tokens": input_tokens,
                    "input_tokens_details": {"cached_tokens": cached_tokens},
                    "output_tokens": output_tokens,
                    "total_tokens": input_tokens + output_tokens,
                },
            },
        },
    ]


def invalid_previous_response_events() -> List[Dict[str, Any]]:
    """The backend's answer to a continuation it cannot resolve."""
    return [
        {
            "type": "error",
            "status": 400,
            "error": {
                "type": "invalid_request_error",
                "message": "Invalid `previous_response_id`.",
            },
        }
    ]


def function_call_item(call_id: str, name: str, arguments: str) -> Dict[str, Any]:
    return {
        "type": "function_call",
        "id": "fc_" + call_id,
        "call_id": call_id,
        "name": name,
        "arguments": arguments,
        "status": "completed",
    }


def _user_text(frame: Dict[str, Any]) -> str:
    for item in reversed(frame.get("input") or []):
        if isinstance(item, dict) and item.get("role") == "user":
            for part in item.get("content") or []:
                if isinstance(part, dict) and isinstance(part.get("text"), str):
                    return part["text"]
    return "OK"


class FakeCodexWebSocketServer:
    def __init__(
        self,
        *,
        replies: Optional[List[Reply]] = None,
        default_reply: Optional[
            Callable[[Dict[str, Any]], List[Dict[str, Any]]]
        ] = None,
        path: str = "/codex/responses",
    ) -> None:
        self.replies: List[Reply] = list(replies or [])
        self.default_reply = default_reply
        self.path = path
        self.frames: List[Dict[str, Any]] = []
        self.handshake_headers: List[Dict[str, str]] = []
        self.request_paths: List[str] = []
        self.connections = 0
        self.port = 0
        self._counter = 0
        self._server: Optional[Server] = None
        self._thread: Optional[threading.Thread] = None

    @property
    def base_url(self) -> str:
        """Provider-style base URL (the provider appends ``/responses``)."""
        return f"http://127.0.0.1:{self.port}{self.path[: -len('/responses')]}"

    def start(self) -> "FakeCodexWebSocketServer":
        self._server = serve(self._handler, "127.0.0.1", 0)
        self.port = int(self._server.socket.getsockname()[1])
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server = None
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    def next_response_id(self) -> str:
        self._counter += 1
        return f"resp_{self._counter:04d}"

    def _handler(self, connection: Any) -> None:
        self.connections += 1
        request = getattr(connection, "request", None)
        headers = getattr(request, "headers", None)
        if headers is not None:
            self.handshake_headers.append(
                {str(key).lower(): str(value) for key, value in headers.items()}
            )
        request_path = getattr(request, "path", None)
        if isinstance(request_path, str):
            self.request_paths.append(request_path)
        try:
            for raw in connection:
                frame = json.loads(raw)
                self.frames.append(frame)
                reply = self.replies.pop(0) if self.replies else None
                if reply == CLOSE:
                    return
                if reply is None:
                    reply = (
                        self.default_reply(frame)
                        if self.default_reply is not None
                        else completed_events(
                            _user_text(frame), response_id=self.next_response_id()
                        )
                    )
                close_after = False
                event_limit: Optional[int] = None
                raw_prefix: List[str] = []
                pacing: Dict[str, Any] = {}
                if isinstance(reply, dict):
                    close_after = bool(reply.get("close_after"))
                    event_limit = (
                        reply.get("limit")
                        if isinstance(reply.get("limit"), int)
                        else None
                    )
                    raw_prefix = list(reply.get("raw_prefix") or [])
                    pacing = reply
                    reply = reply.get("events")
                    if reply is None:
                        reply = completed_events(
                            _user_text(frame), response_id=self.next_response_id()
                        )
                for raw_message in raw_prefix:
                    connection.send(raw_message)
                # ``delay_after_first`` paces a reply so a test can cancel or
                # abandon a request while the response is still streaming.
                delay_after_first = float(pacing.get("delay_after_first") or 0)
                sent_events = reply[:event_limit] if event_limit is not None else reply
                for position, event in enumerate(sent_events):
                    if position and delay_after_first:
                        time.sleep(delay_after_first)
                    connection.send(json.dumps(event))
                if close_after:
                    # What the backend does to an idle connection after a while.
                    connection.close(code=1000)
                    return
        except Exception:  # noqa: BLE001 - the client may drop the socket
            pass
        finally:
            try:
                connection.close()
            except Exception:  # noqa: BLE001
                pass
