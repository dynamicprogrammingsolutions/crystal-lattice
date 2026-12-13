"""
Unit tests for ToolWrapper (adapters removed).
"""

import asyncio
from contextvars import ContextVar
from typing import Any

import pytest

from agent_app.tool_loop import RequestCancellation
from agent_core.plugin import ToolWrapper
from agent_core.types import ToolPlugin
from .dummy_tool import DummyCalculator


def test_tool_wrapper_execute_and_format():
    wrapper = ToolWrapper(DummyCalculator)
    state = wrapper.init({})

    schemas = wrapper.get_tool_schemas(state)
    assert schemas and schemas[0]["function"]["name"] == "add"

    result = wrapper.execute_tool("add", {"a": 2, "b": 3}, state)
    assert result["success"] and result["result"] == 5
    formatted = wrapper.format_tool_result(result, state)
    assert formatted == "Result: 5"


def test_tool_wrapper_prepare_and_async_execute_helpers() -> None:
    class PreparedAsyncTool:
        name = "prepared_async_tool"
        version = "1.0.0"

        def init(self, config):
            return {"config": config}

        def prepare(self, config, state, *, context=None):
            return {"suffix": "prepared"}

        def get_tool_schemas(self, state, *, prepared=None):
            return []

        async def execute_tool_async(
            self,
            tool_name,
            payload,
            state,
            *,
            prepared=None,
            **_kwargs,
        ):
            return {
                "success": True,
                "result": f"{tool_name}:{payload['value']}:{prepared['suffix']}",
            }

    class LegacyAwaitableTool:
        name = "legacy_awaitable_tool"
        version = "1.0.0"

        def init(self, config):
            return {"config": config}

        async def execute_tool(self, tool_name, payload, state, *, prepared=None, **_kwargs):
            return {
                "success": True,
                "result": f"{tool_name}:{payload['value']}:{prepared['suffix']}",
            }

    wrapper = ToolWrapper(PreparedAsyncTool)
    state = wrapper.init({})
    prepared = wrapper.prepare({}, state)
    result = asyncio.run(
        wrapper.execute_tool_async(
            "echo",
            {"value": "hello"},
            state,
            prepared=prepared,
        )
    )
    assert result == {"success": True, "result": "echo:hello:prepared"}

    legacy_wrapper = ToolWrapper(LegacyAwaitableTool)
    legacy_state = legacy_wrapper.init({})
    legacy_result = asyncio.run(
        legacy_wrapper.execute_tool_async(
            "echo",
            {"value": "hello"},
            legacy_state,
            prepared={"suffix": "legacy"},
        )
    )
    assert legacy_result == {"success": True, "result": "echo:hello:legacy"}


def test_tool_wrapper_async_execute_accepts_legacy_sync_tool_signature() -> None:
    class LegacySyncTool(ToolPlugin):
        name = "legacy_sync_tool"
        version = "1.0.0"

        def init(self, config):
            return {"config": config}

        def execute_tool(self, tool_name, payload, state):
            return {
                "success": True,
                "result": f"{tool_name}:{payload['value']}:{state['config']['suffix']}",
            }

    wrapper = ToolWrapper(LegacySyncTool)
    state = wrapper.init({"suffix": "ok"})

    result = asyncio.run(
        wrapper.execute_tool_async(
            "echo",
            {"value": "hello"},
            state,
            payload_kind="object",
            payload_format="json",
            payload_metadata={"source": "test"},
            tool_call={"id": "call_1"},
        )
    )

    assert result == {"success": True, "result": "echo:hello:ok"}


def test_tool_wrapper_sync_execute_falls_back_to_async_hook() -> None:
    class AsyncOnlyTool(ToolPlugin):
        name = "async_only_tool"
        version = "1.0.0"

        def init(self, config):
            return {"config": config}

        async def execute_tool_async(self, tool_name, payload, state, **_kwargs):
            return {
                "success": True,
                "result": f"{tool_name}:{payload['value']}:{state['config']['suffix']}",
            }

    wrapper = ToolWrapper(AsyncOnlyTool)
    state = wrapper.init({"suffix": "ok"})

    result = wrapper.execute_tool(
        "echo",
        {"value": "hello"},
        state,
    )

    assert result == {"success": True, "result": "echo:hello:ok"}


def test_tool_wrapper_async_stream_accepts_legacy_sync_tool_signature() -> None:
    class LegacySyncTool(ToolPlugin):
        name = "legacy_sync_tool"
        version = "1.0.0"

        def init(self, config):
            return {"config": config}

        def execute_tool(self, tool_name, payload, state):
            return {"success": True, "result": f"{tool_name}:{payload['value']}"}

    async def collect_chunks(wrapper, state):
        chunks = []
        async for chunk in wrapper.stream_tool_async(
            "echo",
            {"value": "hello"},
            state,
            payload_kind="object",
            payload_format="json",
            payload_metadata={"source": "test"},
            tool_call={"id": "call_1"},
        ):
            chunks.append(chunk)
        return chunks

    wrapper = ToolWrapper(LegacySyncTool)
    state = wrapper.init({})

    chunks = asyncio.run(collect_chunks(wrapper, state))

    assert chunks == [{"success": True, "result": "echo:hello"}]


@pytest.mark.parametrize("raise_error", [False, True])
def test_tool_wrapper_async_sync_fallback_preserves_context_and_errors(
    raise_error: bool,
) -> None:
    request_context: ContextVar[str] = ContextVar("request_context")
    cancellation = RequestCancellation()
    context = {"session_id": "session_1"}
    prepared = {"ready": True}
    error = RuntimeError("tool failed")

    class ContextAwareSyncTool(ToolPlugin):
        def execute_tool(
            self,
            tool_name: str | None,
            payload: Any,
            state: dict[str, Any],
            *,
            cancellation: Any | None = None,
            context: dict[str, Any] | None = None,
            prepared: dict[str, Any] | None = None,
        ) -> dict[str, Any]:
            assert request_context.get() == "request_1"
            assert cancellation is expected_cancellation
            assert context is expected_context
            assert prepared is expected_prepared
            cancellation.cancel()
            if raise_error:
                raise error
            return {"success": True, "result": payload}

    expected_cancellation = cancellation
    expected_context = context
    expected_prepared = prepared
    wrapper = ToolWrapper(ContextAwareSyncTool)
    state = wrapper.init({})

    async def execute() -> dict[str, Any]:
        token = request_context.set("request_1")
        try:
            return await wrapper.execute_tool_async(
                "echo",
                {"value": "hello"},
                state,
                cancellation=cancellation,
                context=context,
                prepared=prepared,
            )
        finally:
            request_context.reset(token)

    if raise_error:
        with pytest.raises(RuntimeError) as exc_info:
            asyncio.run(execute())
        assert exc_info.value is error
    else:
        assert asyncio.run(execute()) == {"success": True, "result": {"value": "hello"}}
    assert cancellation.is_cancelled()
