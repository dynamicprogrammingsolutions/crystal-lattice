"""Request-only ``prepare_request`` hooks for features and provider extensions.

The hook runs after the feature ``initialize_request`` chain and shapes only
the body that is sent; the session's native history keeps the pre-hook items.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any, Dict, List

import pytest

from agent_core import AgentCore

from .dummy_provider import DummyProvider


_MARKER = {"wire_only": True}


class _RecordingProvider(DummyProvider):
    """Dummy provider that records the native messages it is asked to send."""

    name = "dummy_provider_recording"
    sent: List[Dict[str, Any]] = []

    def stream_api(self, native_messages, state):  # type: ignore[no-untyped-def]
        type(self).sent.append({"path": "stream", "items": list(native_messages)})
        yield from super().stream_api(native_messages, state)

    def call_api(self, native_messages, state):  # type: ignore[no-untyped-def]
        type(self).sent.append({"path": "call", "items": list(native_messages)})
        return super().call_api(native_messages, state)

    async def stream_api_async(self, native_messages, state):  # type: ignore[no-untyped-def]
        type(self).sent.append({"path": "async", "items": list(native_messages)})
        for chunk in super().stream_api(native_messages, state):
            yield chunk


class _ChannelRecordingProvider(DummyProvider):
    """Recording provider that declares the request-only ``request.messages`` channel.

    Mirrors the OpenAI Responses provider: ``initialize_request`` publishes the
    request-only messages in ``state["request"]["messages"]`` and the send
    prefers them over the ``native_messages`` argument.
    """

    name = "dummy_provider_recording_channel"

    def initialize_request(self, native_messages, state, **_: Any):  # type: ignore[no-untyped-def]
        request = dict(state.get("request") or {})
        request["messages"] = list(native_messages)
        return list(native_messages), {**state, "request": request}

    def _request_messages(self, native_messages, state):  # type: ignore[no-untyped-def]
        override = (state.get("request") or {}).get("messages")
        return override if isinstance(override, list) else native_messages

    def stream_api(self, native_messages, state):  # type: ignore[no-untyped-def]
        sent = self._request_messages(native_messages, state)
        _RecordingProvider.sent.append({"path": "stream", "items": list(sent)})
        yield from DummyProvider.stream_api(self, sent, state)

    def call_api(self, native_messages, state):  # type: ignore[no-untyped-def]
        # Sends the request-only messages but, like the real providers, returns
        # the history it was given plus the response.
        sent = self._request_messages(native_messages, state)
        _RecordingProvider.sent.append({"path": "call", "items": list(sent)})
        return DummyProvider.call_api(self, native_messages, state)

    async def stream_api_async(self, native_messages, state):  # type: ignore[no-untyped-def]
        sent = self._request_messages(native_messages, state)
        _RecordingProvider.sent.append({"path": "async", "items": list(sent)})
        for chunk in DummyProvider.stream_api(self, sent, state):
            yield chunk


class _Calls:
    def __init__(self) -> None:
        self.log: List[str] = []


def _tag(items: List[Dict[str, Any]], tag: str) -> List[Dict[str, Any]]:
    return [{**item, "prepared": tag} if item.get("role") == "user" else item for item in items]


class _TaggingFeature:
    name = "tagging_feature"
    version = "1.0.0"
    priority = 10
    calls: _Calls = _Calls()

    def get_config_schema(self) -> Dict[str, Any]:
        return {}

    def init(self, config: Dict[str, Any], state: Dict[str, Any]) -> Dict[str, Any]:
        return state

    def to_native_messages(self, messages, native_messages, state, **_: Any):  # type: ignore[no-untyped-def]
        return native_messages

    def from_native_messages(self, native_messages, messages, state, **_: Any):  # type: ignore[no-untyped-def]
        return messages

    def initialize_request(self, native_messages, state, **_: Any):  # type: ignore[no-untyped-def]
        type(self).calls.log.append("feature.initialize_request")
        return [
            {**item, "initialized": True} if item.get("role") == "user" else item
            for item in native_messages
        ], state

    def prepare_request(self, native_messages, state, **_: Any):  # type: ignore[no-untyped-def]
        type(self).calls.log.append("feature.prepare_request")
        return _tag(native_messages, "feature"), {**state, "feature_prepared": True}


class _LateFeature(_TaggingFeature):
    name = "late_feature"
    priority = 20

    def prepare_request(self, native_messages, state, **_: Any):  # type: ignore[no-untyped-def]
        type(self).calls.log.append("late_feature.prepare_request")
        assert state.get("feature_prepared") is True
        return _tag(native_messages, "late"), {**state, "late_prepared": True}


class _TaggingExtension:
    name = "tagging_extension"
    version = "1.0.0"
    priority = 50

    def get_config_schema(self) -> Dict[str, Any]:
        return {}

    def get_tags(self, config, models):  # type: ignore[no-untyped-def]
        return ["ext:tagging"]

    def required_tags(self) -> List[str]:
        return []

    def init(self, config: Dict[str, Any], state: Dict[str, Any]) -> Dict[str, Any]:
        return state

    def initialize_request(self, native_messages, state, **_: Any):  # type: ignore[no-untyped-def]
        _TaggingFeature.calls.log.append("extension.initialize_request")
        return native_messages, state

    def prepare_request(self, native_messages, state, **_: Any):  # type: ignore[no-untyped-def]
        _TaggingFeature.calls.log.append("extension.prepare_request")
        assert state.get("late_prepared") is True
        request = dict(state.get("request") or {})
        payload = {**(request.get("payload") or {}), "prompt_cache_options": {"ttl": "12h"}}
        return _tag(native_messages, "extension"), {
            **state,
            "request": {**request, "payload": payload},
        }


def _run(stream: str, provider: type = _RecordingProvider) -> Dict[str, Any]:
    _RecordingProvider.sent = []
    _TaggingFeature.calls = _Calls()
    core = AgentCore()
    core.register_provider(provider, extensions=[_TaggingExtension])
    core.register_feature(_TaggingFeature)
    core.register_feature(_LateFeature)
    config = {"model": "test"}
    session = core.create_session()
    session = core.add_message(session, "user", "Hello")
    result: Dict[str, Any] = {}
    if stream == "stream":
        for chunk in core.send_request_stream(session, config):
            if chunk["type"] == "final":
                result["session"] = chunk["session"]
    elif stream == "async":

        async def _collect() -> None:
            async for chunk in core.send_request_stream_async(session, config):
                if chunk["type"] == "final":
                    result["session"] = chunk["session"]

        asyncio.run(_collect())
    else:
        result["session"] = core.send_request(session, config)[0]
    return result


@pytest.mark.parametrize("stream", ["stream", "async", "call"])
def test_hooks_run_in_order_after_initialize_request(stream: str) -> None:
    _run(stream)

    log = _TaggingFeature.calls.log
    # The rebuild chain runs initialize_request first (without request_id),
    # then the request chain: provider/extensions, features, prepare hooks.
    assert log.index("extension.initialize_request") < log.index("feature.initialize_request")
    assert log.index("feature.initialize_request") < log.index("feature.prepare_request")
    assert log.index("feature.prepare_request") < log.index("late_feature.prepare_request")
    assert log.index("late_feature.prepare_request") < log.index("extension.prepare_request")
    assert log.count("extension.prepare_request") == 1
    assert log.count("feature.prepare_request") == 1


@pytest.mark.parametrize("stream", ["stream", "async", "call"])
def test_hook_output_is_sent_but_never_persisted(stream: str) -> None:
    result = _run(stream, _ChannelRecordingProvider)
    session = result["session"]

    assert len(_RecordingProvider.sent) == 1
    sent = _RecordingProvider.sent[0]
    assert sent["path"] == {"stream": "stream", "async": "async", "call": "call"}[stream]
    user_items = [item for item in sent["items"] if item.get("role") == "user"]
    assert user_items and all(item["prepared"] == "extension" for item in user_items)
    native_history = (session.metadata or {}).get("native_messages")
    assert isinstance(native_history, list) and native_history
    # initialize_request output is history (existing behaviour); only the
    # prepare_request output is request-only.
    assert "prepared" not in json.dumps(native_history)
    assert native_history[0].get("initialized") is True
    # History keeps the request input and gained exactly the response.
    assert [item.get("role") for item in native_history] == ["user", "assistant"]
    assert len(native_history) == len(sent["items"]) + 1


def test_follow_up_turn_starts_from_clean_history_and_runs_hooks_again() -> None:
    result = _run("stream", _ChannelRecordingProvider)
    session = result["session"]
    core = AgentCore()
    core.register_provider(_ChannelRecordingProvider, extensions=[_TaggingExtension])
    core.register_feature(_TaggingFeature)
    core.register_feature(_LateFeature)
    _RecordingProvider.sent = []
    _TaggingFeature.calls = _Calls()
    session = core.add_message(session, "user", "Second", config={"model": "test"})

    for chunk in core.send_request_stream(session, {"model": "test"}):
        if chunk["type"] == "final":
            session = chunk["session"]

    sent = _RecordingProvider.sent[0]["items"]
    assert [item.get("role") for item in sent] == ["user", "assistant", "user"]
    assert all(item["prepared"] == "extension" for item in sent if item.get("role") == "user")
    assert _TaggingFeature.calls.log.count("extension.prepare_request") == 1
    native_history = (session.metadata or {}).get("native_messages") or []
    assert "prepared" not in json.dumps(native_history)
    assert [item.get("role") for item in native_history] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]


def test_plugins_without_the_hook_keep_identity() -> None:
    class _PlainFeature:
        name = "plain_feature"
        version = "1.0.0"

        def get_config_schema(self) -> Dict[str, Any]:
            return {}

        def init(self, config: Dict[str, Any], state: Dict[str, Any]) -> Dict[str, Any]:
            return state

    core = AgentCore()
    core.register_provider(DummyProvider)
    core.register_feature(_PlainFeature)
    config = {"model": "test"}
    session = core.create_session()
    session = core.add_message(session, "user", "Hello")

    for chunk in core.send_request_stream(session, config):
        if chunk["type"] == "final":
            session = chunk["session"]

    native_history = (session.metadata or {}).get("native_messages") or []
    assert [item.get("role") for item in native_history] == ["user", "assistant"]


def test_wrappers_without_the_hook_return_inputs_unchanged() -> None:
    from agent_core.plugin.extension import ExtensionWrapper
    from agent_core.plugin.feature import FeatureWrapper

    class _Plain:
        name = "plain"
        version = "1.0.0"

        def get_config_schema(self) -> Dict[str, Any]:
            return {}

        def init(self, config: Dict[str, Any], state: Dict[str, Any]) -> Dict[str, Any]:
            return state

    items: List[Dict[str, Any]] = [{"role": "user", "content": "x"}]
    state: Dict[str, Any] = {"config": {}}

    assert FeatureWrapper(_Plain).prepare_request(items, state) == (items, state)
    assert ExtensionWrapper(_Plain).prepare_request(items, state) == (items, state)


@pytest.mark.parametrize("stream", ["stream", "call"])
def test_without_a_request_channel_hook_output_becomes_history(stream: str) -> None:
    result = _run(stream)
    session = result["session"]

    sent = _RecordingProvider.sent[0]["items"]
    assert all(item["prepared"] == "extension" for item in sent if item.get("role") == "user")
    native_history = (session.metadata or {}).get("native_messages") or []
    # No request-only channel: the hook shaped the history itself, so its
    # output is persisted exactly like initialize_request output.
    assert native_history[0].get("prepared") == "extension"
    assert [item.get("role") for item in native_history] == ["user", "assistant"]
