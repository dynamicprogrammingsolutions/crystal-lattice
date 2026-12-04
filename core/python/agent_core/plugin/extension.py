"""
Provider extension plugin wrapper.

Stateless wrapper around provider extension plugins operating on shared provider state.
Extensions must be the same language as the provider and are invoked directly
by the provider wrapper.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple, Optional

from ..tool_interop import ToolInteropContribution
from ..types import ProviderExtensionPlugin, Session
from .adapters import ProviderExtensionDefaultsAdapter


class ExtensionWrapper(ProviderExtensionPlugin):
    """Wrapper for provider extension plugin (no internal state).

    Coordinates calls with shared provider state managed by the provider wrapper.
    """

    def __init__(self, plugin_class: type) -> None:
        self.plugin_class = plugin_class
        self.plugin = ProviderExtensionDefaultsAdapter(plugin_class())
        self.name = getattr(plugin_class, "name", plugin_class.__name__)
        self.version = getattr(plugin_class, "version", "unknown")
        self.priority = getattr(plugin_class, "priority", 100)

    def init(self, config: Dict[str, Any], state: Dict[str, Any]) -> Dict[str, Any]:
        """Initialize with config and shared state; return updated shared state."""
        return self.plugin.init(config, state)

    def get_config_schema(self) -> Dict[str, Any]:
        return self.plugin.get_config_schema()

    def get_ui_elements(
        self,
        config: Dict[str, Any],
        context: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        return self.plugin.get_ui_elements(config, context)

    def get_models(
        self,
        config: Dict[str, Any],
        models: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Statelessly transform or forward model descriptors."""
        return self.plugin.get_models(config, models)

    def get_tags(
        self,
        config: Dict[str, Any],
        models: List[Dict[str, Any]],
    ) -> List[str]:
        """Return capability/environment tags from the underlying extension if any."""
        return self.plugin.get_tags(config, models)

    def required_tags(self) -> List[str]:
        """Tags required for this extension to be enabled."""
        return self.plugin.required_tags()

    def forbidden_tags(self) -> List[str]:
        """Tags that must NOT be present for this extension to be enabled."""
        return self.plugin.forbidden_tags()

    def is_enabled(
        self,
        config: Dict[str, Any],
        tags: List[str],
        models: List[Dict[str, Any]],
        context: Dict[str, Any],
    ) -> Optional[bool]:
        """Return whether this extension should be enabled given the context."""
        return self.plugin.is_enabled(config, tags, models, context)

    def get_tool_interop_contribution(
        self,
        config: Dict[str, Any],
        state: Dict[str, Any] | None = None,
    ) -> ToolInteropContribution:
        """Return extension-contributed tool interop accessors/adapters."""
        return self.plugin.get_tool_interop_contribution(config, state)

    def accepted_tool_schema_formats(
        self,
        config: Dict[str, Any],
        state: Dict[str, Any] | None = None,
    ) -> List[str]:
        """Return tool schema formats this extension can inject directly."""
        return self.plugin.accepted_tool_schema_formats(config, state)

    def emitted_tool_call_formats(
        self,
        config: Dict[str, Any],
        state: Dict[str, Any] | None = None,
    ) -> List[str]:
        """Return tool-call formats this extension may surface."""
        return self.plugin.emitted_tool_call_formats(config, state)

    # Stateless transforms
    def to_native_messages(
        self,
        messages: List[Dict[str, Any]],
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any] | None = None,
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        return self.plugin.to_native_messages(
            messages,
            native_messages,
            state,
            context=context,
        )

    def from_native_messages(
        self,
        native_messages: List[Dict[str, Any]],
        messages: List[Dict[str, Any]],
        state: Dict[str, Any] | None = None,
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        return self.plugin.from_native_messages(
            native_messages,
            messages,
            state,
            context=context,
        )

    def initialize_request(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """Prepare for a new turn; MUST return (native_messages, shared state)."""
        return self.plugin.initialize_request(
            native_messages,
            state,
            context=context,
        )

    def prepare_request(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """Delegate the request-only ``prepare_request`` hook when implemented."""
        hook = getattr(self.plugin, "prepare_request", None)
        if not callable(hook):
            return native_messages, state
        out = hook(native_messages, state, context=context)
        if (
            isinstance(out, tuple)
            and len(out) == 2
            and isinstance(out[0], list)
            and isinstance(out[1], dict)
        ):
            return out
        return native_messages, state

    def process_chunk(
        self,
        native_chunk: Optional[Dict[str, Any]],
        partial_messages: List[Dict[str, Any]],
        final_messages: List[Dict[str, Any]],
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
    ) -> Tuple[
        List[Dict[str, Any]],
        List[Dict[str, Any]],
        List[Dict[str, Any]],
        Dict[str, Any],
    ]:
        """Process provider outputs during streaming or after finalization (hot path).

        Returns updated (partial_messages, final_messages, native_messages, new_shared_state).
        """
        return self.plugin.process_chunk(
            native_chunk,
            partial_messages,
            final_messages,
            native_messages,
            state,
        )

    def finalize(
        self,
        final_messages: List[Dict[str, Any]],
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
        """Finalize after provider; return (final_messages, native_messages, new_state)."""
        return self.plugin.finalize(
            final_messages,
            native_messages,
            state,
            context=context,
        )

    def prepare_tool_call(
        self,
        tool_call: Dict[str, Any],
        state: Dict[str, Any],
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Run extension prepare_tool_call; return (tool_call, new_state)."""
        return self.plugin.prepare_tool_call(
            tool_call,
            state,
            context=context,
        )

    def finalize_tool_call(
        self,
        tool_message: Dict[str, Any],
        state: Dict[str, Any],
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Run extension finalize_tool_call; return (tool_message, new_state)."""
        return self.plugin.finalize_tool_call(
            tool_message,
            state,
            context=context,
        )

    def prepare_appended_message(
        self,
        message: Dict[str, Any],
        state: Optional[Dict[str, Any]] = None,
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Run extension prepare_appended_message; return (message, new_state)."""
        return self.plugin.prepare_appended_message(
            message,
            state,
            context=context,
        )

    def get_actions(self, state: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Return session-scoped action definitions from the extension."""
        return self.plugin.get_actions(state)

    def execute_action(
        self,
        action_id: str,
        session: Session,
        native_messages: List[Dict[str, Any]],
        params: Dict[str, Any],
        context: Optional[Dict[str, Any]],
        state: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Execute a session-scoped action from the extension."""
        return self.plugin.execute_action(
            action_id, session, native_messages, params, context, state
        )
