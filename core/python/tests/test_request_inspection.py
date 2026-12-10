from agent_core import AgentCore, Session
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
