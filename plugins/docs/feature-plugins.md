# Feature plugins

Feature plugins (`FeaturePlugin`) operate at the core layer and can participate in message transformation, lifecycle hooks, and session-scoped actions. They receive layered context that provides core capabilities at baseline, with optional application-level enhancements when called from `AgentApplication`.

This page documents FeaturePlugin capabilities, context structure, and when to use them versus other plugin types.

Runtime references (source of truth):

- Protocol: `core/python/agent_core/types.py` (`FeaturePlugin` class)
- Core context enrichment: `core/python/agent_core/core.py` (`execute_session_action`, `execute_lifecycle_actions`)
- Application context enrichment: `core/python/agent_app/application_future.py` (`_build_lifecycle_context`)

Reference implementations:

- `plugins/gemini-compaction-feature/src/gemini_compaction_feature/__init__.py`

---

## What feature plugins are for

Feature plugins are ideal for features that need:

- **Message transformation**: Modify `native_messages` during request processing
- **Session-scoped actions**: Execute actions on a single session's native history
- **Lifecycle participation**: React to session creation, save, request events
- **Provider-agnostic behavior**: Work with any provider's native message format
- **Core-level operation**: Access to `AgentCore` for session/message operations

Feature plugins **cannot** directly:

- Persist sessions (return values only)
- Create or delete sessions
- Publish events
- Switch agents
- Coordinate multiple sessions

For these capabilities, use [Application plugins](application-plugins.md) instead.

---

## Capabilities

### Core capabilities (Layer 1 - always available)

| Capability | Method/Access | Description |
|------------|---------------|-------------|
| Session operations | `core.slice_session()` | Create temporary sessions |
| Message operations | `core.add_message()` | Add messages to sessions |
| LLM requests | `core.send_request()` / `core.stream_request()` | Send LLM requests (same agent) |
| Native messages | `native_messages` parameter | Access provider-native history |
| Session info | `session` parameter | Access current session object |
| Config access | `context["config"]` | Current resolved config |

### Application capabilities (Layer 2 - when called from AgentApplication)

| Capability | Method/Access | Description |
|------------|---------------|-------------|
| Agent switching | `app.update_agent(agent_id, session)` | Switch to a different agent |
| Full LLM requests | `app.send_request(...)` | Full request with tool loop |
| Base config | `context["base_config"]` | Full application config (all agents) |
| Session assets | `context.get("session_asset_store")` | Access file attachments |

---

## Protocol

```python
class FeaturePlugin(BasePlugin, Protocol):
    # Identity (required)
    name: str
    version: str
    priority: int = 100  # Execution order (lower runs first)

    # Configuration
    def get_config_schema(self) -> Dict[str, Any]:
        """Return JSON schema for plugin configuration."""

    def get_ui_elements(
        self,
        config: Dict[str, Any],
        tags: List[str],
        models: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """Return UI element definitions."""

    # Lifecycle
    def init(self, config: Dict[str, Any], state: Dict[str, Any]) -> Dict[str, Any]:
        """Initialize with config and shared provider state."""

    def initialize_request(
        self, native_messages: List[Dict[str, Any]], state: Dict[str, Any]
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """Prepare for a new request (optional)."""

    def prepare_request(
        self,
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
        *,
        context: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """Shape the outgoing request after all initialize_request hooks (optional).

        With a provider request-only channel (``state["request"]["messages"]``)
        the result is sent and never persisted; otherwise it becomes history.
        """

    # Message transformation (stateless)
    def to_native_messages(
        self, messages: List[Dict[str, Any]], native_messages: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Transform core messages to native (optional)."""

    def from_native_messages(
        self, native_messages: List[Dict[str, Any]], messages: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Transform native messages to core (optional)."""

    # Finalization
    def finalize(
        self,
        final_messages: List[Dict[str, Any]],
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
        """Final processing after streaming (optional)."""

    # Tool-call lifecycle (optional)
    def prepare_tool_call(
        self, tool_call: Dict[str, Any], state: Dict[str, Any], *, context: Optional[Dict[str, Any]] = None
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Observe or transform a tool call before execution (optional)."""

    def finalize_tool_call(
        self, tool_message: Dict[str, Any], state: Dict[str, Any], *, context: Optional[Dict[str, Any]] = None
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Act on the final tool message after a tool call (optional)."""

    def prepare_appended_message(
        self, message: Dict[str, Any], state: Optional[Dict[str, Any]] = None, *, context: Optional[Dict[str, Any]] = None
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Transform a message before it is appended to a session (optional)."""

    # Actions
    def get_actions(self, state: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Return session-scoped action definitions."""

    def execute_action(
        self,
        action_id: str,
        session: Session,
        native_messages: List[Dict[str, Any]],
        params: Dict[str, Any],
        context: Optional[Dict[str, Any]],
        state: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Execute a session-scoped action."""

    # Capabilities
    def get_tags(self, config: Dict[str, Any], models: List[Dict[str, Any]]) -> List[str]:
        """Return capability tags contributed by this feature."""

    def required_tags(self) -> List[str]:
        """Tags required for this feature to be enabled."""

    def forbidden_tags(self) -> List[str]:
        """Tags that disable this feature."""

    def is_enabled(
        self, config: Dict[str, Any], tags: List[str], models: List[Dict[str, Any]], context: Dict[str, Any]
    ) -> Optional[bool]:
        """Complex enablement logic (optional)."""

    # Templates and completions (optional)
    def get_template(self, config: Dict[str, Any]) -> str:
        """Return a template string for applications."""

    def get_completions(self, config: Dict[str, Any], text: str) -> List[Dict[str, Any]]:
        """Return completion suggestions."""

    def apply_completion(self, config: Dict[str, Any], text: str, completion: Dict[str, Any]) -> str:
        """Transform an accepted completion."""
```

---

## Request-only shaping with `prepare_request`

`initialize_request` output becomes part of the native history the core
persists, and features only see each other's `initialize_request` output by
priority. When a feature must change what is *sent* without changing what is
*stored* (for example prompt-cache breakpoints on the rendered system prompt,
or a provider-specific rewrite of the outgoing copy), implement
`prepare_request` instead:

- The core runs it after every feature's `initialize_request`, immediately
  before the request is sent: feature hooks in priority order, then the
  provider's extensions.
- The hooks shape `state["request"]["messages"]` when the provider declared
  request-only messages there (features such as the system message feature
  render into it); the result is written back to that channel and sent, and
  the stored native history is untouched, so markers or rewrites never leak
  into the session.
- Without such a channel the hooks shape the native history instead and their
  result is persisted for this request like any history change. Request-only
  semantics therefore require provider support for `request.messages`.
- Return the input objects unchanged when nothing needs to change.

Use `initialize_request` for changes that belong to the history (inserting a
persistent system message, rebuilding items); use `prepare_request` for
wire-only adjustments.

## Tool-call and message-append hooks

Features can participate in tool-call execution and session appends through
three optional hooks. They share one contract with provider extensions:

- **Ordering**: extensions run before features; within each kind, plugins run
  in `priority` order (lower first). Shared provider state is threaded through
  the chain, so later participants see earlier participants' state updates.
- **Facts only from the framework**: contexts carry raw facts — the call
  descriptor (`tool_call_id`, `tool_name`, `tool_plugin`), raw timestamps
  (`started_at`/`started_at_mono` around execution, `finished_at`/
  `finished_at_mono` after it), `session_id`/`request_id`, and `tool_error`
  for synthesized results. The framework never computes durations or stamps
  messages; plugins own any measurement they derive from these facts.
- **Dispatch scope**: the hooks fire only when the full plugin context
  resolves (a provider is registered and selected). Bare-core tool
  execution without a provider does not dispatch them.

`prepare_tool_call(tool_call, state, *, context)` runs once per inspectable
tool call, immediately before the owning tool plugin executes it. It may
transform the call — sanitizing arguments or redirecting to another tool —
and the framework re-inspects the returned call before resolving the handler.
A transformed call that no longer inspects follows the existing
synthesized-error path. Transformers own correlation: the tool-result
message's `tool_call_id` reflects the transformed call.

`finalize_tool_call(tool_message, state, *, context)` runs exactly once per
tool call, after execution, before the final core `tool` message is yielded
to the caller — so stamps flow to application events and the session. It also
runs for synthesized results (failed inspection, no handler, stream error),
with a `tool_error` context fact. This is the natural place for per-call
measurements such as tool-call duration.

`prepare_appended_message(message, state, *, context)` runs inside
`AgentCore.add_message` for end-of-session appends, before the message is
converted to provider-native form — metadata stamped here persists into
native `_metadata` through the provider conversion and survives
native-history rebuilds. Assistant finals do not pass through this hook
(they enter via the request pipeline, where `finalize` runs); `after_index`
inserts do not trigger it. For appended tool results, the context carries the
tool-call execution facts in addition to the append facts.

See the [timestamp extension](../timestamp-extension/README.md) for a worked
example: `finalize_tool_call` stamps per-call and per-turn tool duration, and
`prepare_appended_message` allocates message timestamps at append time.

---

## Layered context in `execute_action`

Feature plugins receive layered context that provides different capabilities depending on where the action is triggered.

Caller-supplied context is additive only. Reserved keys owned by the
context builders are not overridden; if a caller reuses one of those keys,
the builder keeps the owned value and emits a warning.

### Layer 1: Core-level context (always present)

When called from `AgentCore.execute_session_action()` or `AgentCore.execute_lifecycle_actions()`:

```python
context = {
    "core": self,              # AgentCore instance
    "config": config,          # Current resolved config
    "trigger_source": "core",  # Where action was triggered
    "session": session.to_dict(),  # Serialized session
    "lifecycle": trigger,      # Lifecycle trigger name (if applicable)
}
```

| Key | Type | Description |
|-----|------|-------------|
| `core` | `AgentCore` | Core instance for session/message operations |
| `config` | `dict` | Current resolved request configuration |
| `trigger_source` | `str` | Where action was triggered (`"core"`, `"application"`) |
| `session` | `dict` | Serialized session (`session.to_dict()`) |
| `lifecycle` | `str` | Lifecycle trigger name (for lifecycle-triggered actions) |
| `request_context` | `dict` | Request-initialized plugin context for action-style flows |
| `request_runtime` | `dict` | Request runtime helpers (`provider`, `features`) for action-style flows |

### Layer 2: Application-level context (when called from AgentApplication)

When called from `AgentApplication.execute_session_action()` or `AgentApplication.run_session_lifecycle()`:

```python
context = {
    # Layer 1 (from core)
    "core": core,
    "config": effective_config,
    "trigger_source": "application",
    "session": session.to_dict(),
    "lifecycle": lifecycle,  # if applicable

    # Layer 2 (from application)
    "app": self,             # AgentApplication instance
    "application": self,     # Alias for "app"
    "base_config": self._config,  # Full base config (all agents)
    "session_asset_store": self._session_asset_store,  # File attachment store
}
```

| Key | Type | Description |
|-----|------|-------------|
| `app` / `application` | `AgentApplication` | Application instance for enhanced capabilities |
| `base_config` | `dict` | Full application configuration (all agents) |
| `session_asset_store` | `SessionAssetStore` | File attachment store (optional) |

### Layer 3: Terminal/Server-level context (implementation-specific)

Terminal or HTTP server implementations may add additional context keys:

```python
# TerminalApplication may add:
context["terminal"] = self

# HTTP server may add:
context["server"] = self
context["request_id"] = request_id
```

These keys are implementation-specific and should be documented by the respective applications.

---

## Checking for capabilities

Feature plugins should gracefully handle missing capabilities by checking context:

```python
def execute_action(
    self,
    action_id: str,
    session: Session,
    native_messages: List[Dict[str, Any]],
    params: Dict[str, Any],
    context: Optional[Dict[str, Any]],
    state: Dict[str, Any],
) -> Dict[str, Any]:
    # Core is always available
    core = context["core"]
    config = context["config"]
    
    # Application is optional (check before using)
    app = context.get("app")
    base_config = context.get("base_config", config)
    
    if app is not None:
        # Application-level capabilities available
        # Can switch agents, use full request flow
        pass
    else:
        # Core-only mode
        # Use core.send_request() for same-agent requests
        pass
```

### Note on config resolution

The `config` key in context is the **resolved request configuration** for the current agent, passed to `execute_session_action()`. When called from `AgentApplication`, this is the result of `resolve_request_config(base_config, session_overrides)`.

The `base_config` key (when present) is the **full flattened agent configuration** from `build_agent_config()`. This includes all agent-level settings like `compaction`, `reasoning`, etc.

When implementing feature plugins that access agent-level configuration:

```python
# Correct: Use base_config for agent-level settings
compaction_cfg = base_config.get("compaction") or {}

# Fallback to config when base_config is not available (core-only calls)
if not compaction_cfg and "compaction" in config:
    compaction_cfg = config.get("compaction") or {}
```

### Error handling pattern

Feature plugins should return error dictionaries rather than raising exceptions, allowing the caller to decide how to handle errors:

```python
def execute_action(
    self,
    action_id: str,
    session: Session,
    native_messages: List[Dict[str, Any]],
    params: Dict[str, Any],
    context: Optional[Dict[str, Any]],
    state: Dict[str, Any],
) -> Dict[str, Any]:
    # Validate context
    if not isinstance(context, dict):
        return {
            "native_messages": native_messages,
            "error": {"type": "invalid_context", "message": "Context is required"},
        }
    
    core = context.get("core")
    if core is None:
        return {
            "native_messages": native_messages,
            "error": {"type": "missing_core", "message": "Context must include 'core'"},
        }
    
    # Check enablement
    base_config = context.get("base_config", context.get("config", {}))
    if not self._is_enabled(base_config):
        return {
            "native_messages": native_messages,
            "error": {"type": "disabled", "message": "Feature is not enabled."},
        }
    
    # ... rest of implementation
```

This pattern differs from Application plugins, which typically raise exceptions for validation errors. The difference exists because feature plugins operate at the core layer where errors should be returned as part of the result dictionary, allowing the core to properly handle native_messages updates even in error cases.

---

## Return value contract

Feature plugin `execute_action()` returns a dictionary with:

```python
{
    # Required: replacement native messages
    "native_messages": [...],  # Full provider-native history
    
    # Optional: session metadata patch
    "session_metadata": {
        "last_compaction": "2025-01-15T10:30:00",
        "compaction_count": 5,
    },
    
    # Optional: error information
    "error": {
        "type": "disabled",
        "message": "Feature is not enabled for this agent.",
    },
    
    # Optional: status
    "status": "ok",  # or "error", "noop"
    "message": "Operation completed successfully.",
    
    # Optional: debug information
    "debug_info": {...},
}
```

The `native_messages` field is required and should contain the full provider-native message history after the action is applied. The `session_metadata` field is merged into `session.metadata`.

For the core-owned `response_finalize` lifecycle, actions may also return:

```python
{
    "final_messages": [...],  # replacement core final messages for the current turn
}
```

This lifecycle runs after provider/features finish native finalization and after native-to-core conversion, but before the final payload is emitted.

---

## Action definitions

Feature plugins define session-scoped actions via `get_actions()`:

```python
def get_actions(self, state: Dict[str, Any]) -> List[Dict[str, Any]]:
    return [
        {
            "id": "compact_range",
            "label": "Compact range",
            "description": "Compact messages into a state snapshot.",
            "inputs": {
                "start": {"type": "integer", "required": False},
                "end": {"type": "integer", "required": False},
                "instructions": {"type": "string", "required": False},
            },
            # Optional: lifecycle triggers
            "trigger": ["session_save_prepare"],
        }
    ]
```

Unlike application plugins, feature plugin actions:
- Operate on a single session's native history
- Return replacement `native_messages` instead of mutations
- Cannot create/delete sessions or publish events

---

## Example implementation

```python
from datetime import datetime
from typing import Any, Dict, List, Optional

from agent_core import Message


class MyFeaturePlugin:
    """Example feature plugin demonstrating key capabilities."""
    
    name = "my_feature"
    version = "1.0.0"
    priority = 100
    
    def __init__(self) -> None:
        self._state: Dict[str, Any] = {}
    
    def get_config_schema(self) -> Dict[str, Any]:
        return {
            "enabled": {"type": "boolean", "default": True},
            "max_items": {"type": "integer", "default": 100},
        }
    
    def init(self, config: Dict[str, Any], state: Dict[str, Any]) -> Dict[str, Any]:
        # Store config in state
        return {**state, "config": config}
    
    def get_tags(self, config: Dict[str, Any], models: List[Dict[str, Any]]) -> List[str]:
        # Contribute capability tags
        return ["my_feature_capable"]
    
    def required_tags(self) -> List[str]:
        # No required tags
        return []
    
    def finalize(
        self,
        final_messages: List[Dict[str, Any]],
        native_messages: List[Dict[str, Any]],
        state: Dict[str, Any],
    ) -> tuple[list[Dict[str, Any]], list[Dict[str, Any]], Dict[str, Any]]:
        # Optional: modify final messages
        return final_messages, native_messages, state
    
    def get_actions(self, state: Dict[str, Any]) -> List[Dict[str, Any]]:
        return [
            {
                "id": "summarize_range",
                "label": "Summarize range",
                "description": "Summarize a range of messages.",
                "inputs": {
                    "start": {"type": "integer", "required": False},
                    "end": {"type": "integer", "required": False},
                },
            }
        ]
    
    def execute_action(
        self,
        action_id: str,
        session: Any,
        native_messages: List[Dict[str, Any]],
        params: Dict[str, Any],
        context: Optional[Dict[str, Any]],
        state: Dict[str, Any],
    ) -> Dict[str, Any]:
        if action_id != "summarize_range":
            return {
                "native_messages": native_messages,
                "error": {"type": "unknown_action", "message": f"Unknown action: {action_id}"},
            }
        
        # Validate context
        if not isinstance(context, dict):
            return {
                "native_messages": native_messages,
                "error": {"type": "invalid_context", "message": "Context is required"},
            }
        
        core = context.get("core")
        config = context.get("config", {})
        base_config = context.get("base_config", config)
        
        if core is None:
            return {
                "native_messages": native_messages,
                "error": {"type": "missing_core", "message": "Context must include 'core'"},
            }
        
        # Check enablement
        if not self._is_enabled(base_config):
            return {
                "native_messages": native_messages,
                "error": {"type": "disabled", "message": "Feature is not enabled."},
            }
        
        # Get parameters
        start = params.get("start")
        end = params.get("end")
        
        # Perform action using core capabilities
        # ...
        
        # Return modified native_messages
        new_native_messages = self._apply_summarization(native_messages, start, end)
        
        return {
            "native_messages": new_native_messages,
            "session_metadata": {
                "last_summarization": datetime.now().isoformat(),
            },
        }
    
    def _is_enabled(self, config: Dict[str, Any]) -> bool:
        feature_cfg = config.get("my_feature") or {}
        return feature_cfg.get("enabled", True)
    
    def _apply_summarization(
        self,
        native_messages: List[Dict[str, Any]],
        start: Optional[int],
        end: Optional[int],
    ) -> List[Dict[str, Any]]:
        # Implementation details...
        return native_messages
```

---

## Using application capabilities

When operating at Layer 2 (called from `AgentApplication`), feature plugins can access enhanced capabilities:

```python
def execute_action(
    self,
    action_id: str,
    session: Session,
    native_messages: List[Dict[str, Any]],
    params: Dict[str, Any],
    context: Optional[Dict[str, Any]],
    state: Dict[str, Any],
) -> Dict[str, Any]:
    core = context["core"]
    config = context["config"]
    app = context.get("app")
    base_config = context.get("base_config", config)
    
    # Check if we should use a different agent for summarization
    agent_id = base_config.get("summarization", {}).get("agent_id")
    
    if app is not None and agent_id:
        # Switch to dedicated summarization agent
        core_compact, base_config_compact, session_for_compact = app.update_agent(
            agent_id, session
        )
        # Use app.send_request for full tool loop support
        events = app.send_request(
            core_compact,
            session_for_compact,
            base_config_compact,
            {},
            stream=False,
        )
    else:
        # Core-only: use same agent
        new_session, final_messages = core.send_request(
            session,
            config,
        )
    
    # Process results...
    return {"native_messages": new_native_messages}
```

---

## UI elements

Feature plugins can also contribute UI elements. The shape is similar to application plugins:

```python
def get_ui_elements(
    self,
    config: Dict[str, Any],
    tags: List[str],
    models: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    # Filter based on enablement
    if not self._is_enabled(config):
        return []
    
    return [
        {
            "ui_type": "session_action",
            "id": "summarize_range",
            "label": "Summarize range",
            "icon": "compress",
            "order": 45,
            "action_id": "summarize_range",
            "dialog": {
                "kind": "form",
                "title": "Summarize range",
                "inputs": [
                    {"name": "start", "type": "integer", "label": "Start"},
                    {"name": "end", "type": "integer", "label": "End"},
                ],
            },
        }
    ]
```

---

## When to use FeaturePlugin vs ApplicationPlugin

| Use FeaturePlugin when | Use ApplicationPlugin when |
|-----------------------|---------------------------|
| You operate on native messages | You need to persist sessions |
| You want provider-agnostic behavior | You need multi-session coordination |
| You want lightweight, stateless operation | You need to switch agents |
| You participate in lifecycle hooks | You need to publish events |
| You return modified messages only | You need UI effects/navigation |
| You work at the core level | You need session locking |

---

## See also

- [Application plugins](application-plugins.md) for application-level capabilities
- [Provider extensions](provider-extensions.md) for hot-path streaming plugins
- [Plugin actions](actions.md) for action and lifecycle documentation
- [Provider plugins](provider-plugins.md) for provider implementation