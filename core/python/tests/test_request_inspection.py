from agent_core import AgentCore, FeaturePlugin, Session
from plugins.echo_openai_like_provider import EchoOpenAILikeProvider


class InspectOnlyProvider(EchoOpenAILikeProvider):
    def initialize_request(self, native_messages, state):
        native, initialized = super().initialize_request(native_messages, state)
        initialized["request"]["payload"]["model"] = "canonical-model"
        return native, initialized

    def call_api(self, *args, **kwargs):
        raise AssertionError("Inspection called inference")

    def stream_api(self, *args, **kwargs):
        raise AssertionError("Inspection called inference")


def test_inspection_uses_initialized_request_without_changing_session():
    core = AgentCore()
    core.register_provider(InspectOnlyProvider)
    session = Session(
        session_id="inspection-test",
        metadata={"agent_id": "configured-agent"},
        messages=[],
    )
    session = core.add_message(session, "system", "First instruction")
    session = core.add_message(session, "developer", "Second instruction")
    before = session.to_dict()
    result = core.inspect_request(
        session,
        {
            "provider": "echo_openai_like",
            "model": "alias",
            "reasoning_effort": "high",
            "reasoning_secret": "must-not-appear",
            "api_key": "must-not-appear",
        },
    )
    assert result == {
        "agent_id": "configured-agent",
        "model": "canonical-model",
        "reasoning_settings": {"reasoning_effort": "high"},
        "instructions": "First instruction\n\nSecond instruction",
    }
    assert session.to_dict() == before


class PrepareInstructionsFeature(FeaturePlugin):
    def prepare_request(self, native_messages, state, *, context=None):
        return [
            (
                {**message, "content": message["content"] + "\nPrepared"}
                if message.get("role") == "system"
                else message
            )
            for message in native_messages
        ], state


class RequestChannelEchoProvider(EchoOpenAILikeProvider):
    def initialize_request(self, native_messages, state):
        native, initialized = super().initialize_request(native_messages, state)
        if state["config"].get("declare_request_messages"):
            initialized["request"]["messages"] = list(native_messages)
        return native, initialized


def test_inspection_matches_sent_instructions_after_prepare_hooks():
    for request_channel in [False, True]:
        core = AgentCore()
        core.register_provider(RequestChannelEchoProvider, [PrepareInstructionsFeature])
        session = core.create_session()
        session = core.add_message(session, "system", "Base")
        session = core.add_message(session, "user", "Assignment")
        before = session.to_dict()
        config = {
            "provider": "echo_openai_like",
            "model": "echo-test",
            "declare_request_messages": request_channel,
        }
        preview = core.inspect_request(session, config)
        assert preview["instructions"] == "Base\nPrepared"
        assert session.to_dict() == before
        _updated, replies = core.send_request(session, config)
        assert (
            replies[-1]["content"] == f"SYS={preview['instructions']} | USER=Assignment"
        )
