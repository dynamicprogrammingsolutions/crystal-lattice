# Core: request-only `prepare_request` hook for features and extensions

Add a core hook that lets feature plugins and provider extensions shape the
outgoing request after every feature has finished its `initialize_request`
work, without the result being persisted as session history. It removes the
need for provider-local "wire" workarounds (first consumer: OpenAI prompt-cache
breakpoints and the request debug log, see
`tasks/20261202-openai-prompt-cache/`).

## Requirements checklist

- [x] `FeaturePlugin` and `ProviderExtensionPlugin` gain a `prepare_request`
  hook (native messages + shared state, returns native messages + state,
  keyword `context`) that the core runs after the feature `initialize_request`
  chain and before the request is sent, on all send paths (non-stream, sync
  stream, async stream).
- [x] The hook's output is used for the send only when the provider declares
  the request-only channel `state["request"]["messages"]` (the result is
  written back there and the stored native history is untouched). Without
  that channel the hook shapes the native history and the result is persisted
  like any history change; request-only semantics therefore require provider
  support for `request.messages`. *(Refined 2026-12-02 with the user; see
  Post-completion follow-up.)*
- [x] Plugins that do not implement the hook behave exactly as today (default
  no-op); every existing core, application and plugin test passes unchanged.
- [x] Features run in feature-priority order, then extensions in
  extension-priority order; state returned by each hook is propagated to the
  next hook and to the send.
- [x] Core unit tests cover: ordering (feature `initialize_request` →
  feature `prepare_request` → extension `prepare_request`), request-only
  persistence (hook output on the wire, history unchanged, follow-up request
  starts from clean history), state propagation, default no-op identity.
- [x] The hook is documented in the plugin authoring docs for features and
  provider extensions, including the request-only guarantee and when to use
  it instead of `initialize_request`.

## Open requirement questions

None. Design decisions below were accepted by the user on 2026-12-02.

Status: complete (see Completion Notes).

## Execution plan

Status: Approved

### Design

**Why a new hook.** The core runs `provider.initialize_request` (extensions
inside), then the features' `initialize_request`, then sends. Features already
see each other's output by priority, and a late-priority feature *can* shape
the sent body and the payload state (verified with a probe: a feature with
priority 101 saw the rendered system prompt and its marker reached the wire).
But the core persists the post-feature list as native history, so such
changes leak into the session (the probe showed the marker in stored history).
The missing piece is a stage whose output is request-only.

**Protocol** (`core/python/agent_core/types.py`), added to `FeaturePlugin`
and `ProviderExtensionPlugin`:

```python
def prepare_request(
    self,
    native_messages: List[Dict[str, Any]],
    state: Dict[str, Any],
    *,
    context: Optional[Dict[str, Any]] = None,
) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """Shape the outgoing request after all initialize_request chains.

    Runs after every feature's initialize_request, immediately before the
    request is sent. The returned messages and state are used for this
    request only and are never persisted as session history; use it for
    wire-only adjustments such as prompt-cache breakpoints. Return the input
    objects unchanged when nothing needs to change.
    """
```

**Wrappers** (`plugin/feature.py`, `plugin/extension.py`): delegate when the
plugin defines the hook, otherwise return the inputs unchanged. A new
`ProviderWrapper.prepare_request(native_messages, state, *, request_id,
context)` runs the provider's own hook (if any) and then the active
extensions' hooks in priority order, updates `self.state`, and returns the
messages. It does not touch `_last_native_messages`.

**Core** (`core.py`, `_prepare_request_inputs` helper and the three send
paths): after the feature `initialize_request` chain, run the features' hooks
(priority order, `provider.set_state` after each), then
`provider.prepare_request(...)`. Keep two lists: `native_messages` (history)
and `wire_native_messages` (send). Pass the wire list to
`provider.stream_messages` / `call_api` together with the history list.

**Wrapper send/finalize** (`plugin/provider.py`): `stream_messages`,
`stream_messages_async`, `call_api` accept an optional
`history_native_messages` keyword. The wrapper keeps `wire_input` (the list it
received) for chunk merging exactly as today, and in `finalize` rebases the
merged full history onto the stored history list when the merged list still
starts with `wire_input` (`[*history, *merged[len(wire_input):]]`). If the
provider changed input items (prefix no longer equal) the merged list is used
as today, so existing behaviours such as item rewrites by provider finalize
are preserved. `get_last_native_messages()` returns the rebased view.

### Steps

- [x] Add the hook to both protocols with the docstring above.
- [x] Add wrapper delegation (feature, extension) and
  `ProviderWrapper.prepare_request`.
- [x] Core: run the hook chain in `_prepare_request_inputs`, thread
  `wire_native_messages` through the three send paths, pass history to the
  wrapper sends.
- [x] Wrapper: `history_native_messages` on the sends, rebase in `finalize`
  and in `get_last_native_messages`.
- [x] Core tests (`core/python/tests`): ordering, request-only persistence,
  state propagation, default no-op, follow-up turn from clean history.
- [x] Docs: `plugins/docs/feature-plugins.md`,
  `plugins/docs/provider-extensions.md`, core reference directives under
  `core/python/docs/reference/` where hooks are listed.
- [x] Verify: `pytest core/python/tests -q`, `pytest application/python/tests -q`,
  `pytest plugins/openai_responses/tests -q`, `ruff check`, `black`, `pyright`
  on changed files; then run the OpenAI consumers' tests from
  `tasks/20261202-openai-prompt-cache/020-...` once ported.

### Implementation decisions and open questions

- Decision: features run before extensions in the hook chain (extensions are
  the provider-specific, wire-facing layer). Accepted with the plan.
- Decision: the core, not the provider, owns the request-only guarantee, and
  keeps enforcing it through the wrapper rebase rather than by asking plugins
  to undo their changes in `finalize`.
- Decision: rejected alternatives — (a) implementing the consumers as a
  late-priority feature alone (needs mark-then-unmark and leaks on failure
  paths), (b) a unified priority across extensions and features (would move
  extension iteration out of the provider wrapper, changes every provider's
  ordering, and still leaves no request-only stage).
- Question for review: whether `history_native_messages` should become the
  only way to pass history to the wrapper sends (currently optional to keep
  direct wrapper callers source-compatible).

### Documentation

- Plugin authoring docs (feature and provider extension hook tables).
- Core API reference directives for the new hook.
- `AGENTS.md` plugin summary: one sentence under "Extensions & features".

### Task checklist

- [x] Protocol + wrappers
- [x] Core pipeline + wrapper rebase
- [x] Core tests
- [x] Docs
- [x] Verification commands green

### Requirement verification

- Hook exists on both protocols and runs on all send paths: core unit test
  driving `AgentCore.send_request`, `send_request_stream` and
  `send_request_stream_async` with a recording feature and extension.
- Request-only persistence: after a turn, the stored `native_messages`
  contain no hook markers; the next turn's request input is built from clean
  history and the hook runs again on it.
- Default no-op: existing core/application/plugin suites pass unchanged.
- Ordering/state: recording plugins assert call order and see the state
  returned by the previous hook.

### Additional implementation verification

- `pyright` on the changed core files introduces no new errors.

## Implementation Notes

- The hook input is `state["request"]["messages"]` when the provider declared
  request-only messages there, otherwise the native history. Reason: the
  OpenAI provider (and the system-message feature) use `request.messages` as
  the request-only channel and the provider prefers it over the
  `native_messages` argument in `call_api`/`stream_api`; a hook that only saw
  the native list would see the unrendered template and its result would
  never reach the wire. The hook result is written back to
  `state["request"]["messages"]` in that case. Found by the OpenAI
  application-level tests (markers missing from the wire).
- `_pre_request` keeps its 4-tuple contract (external callers in
  `core/python/tests`, `plugins/openrouter/tests` and maintainer tooling
  unpack it); the hook chain lives in `_apply_prepare_request_hooks`, called
  from the three send paths after their request context is built.
- Plugin instances are wrapped by the defaults adapters
  (`plugin/adapters.py`), so `prepare_request` delegation was added to
  `ProviderExtensionDefaultsAdapter` and `FeatureDefaultsAdapter`; the
  feature/extension wrappers delegate when the plugin defines the hook.
- Request-only persistence is enforced by the wrapper: sends accept
  `history_native_messages`, `_rebase_to_history` replaces the sent prefix
  with that history when the merged history still starts with the sent
  input; otherwise the merged history is kept (provider rewrites of input
  items keep working).

## Completion Notes

Outcome: hook delivered on both protocols, run on all three send paths, with
the request-only guarantee enforced by the core/wrapper; default no-op for
plugins without the hook; docs updated. Nothing committed.

Evidence (2026-12-02):
- `pytest core/python/tests/test_prepare_request_hook.py` → 10 passed
  (ordering on stream/async/non-stream paths, hook output sent but never
  persisted, follow-up turn from clean history, no-hook identity, wrapper
  rebase).
- `pytest core/python/tests -q` → 655 passed, 1 xfailed.
- `pytest application/python/tests -q` → 655 passed, 1 skipped (an earlier
  run before the `request.messages` fix showed 2 asset-expansion failures,
  both resolved by it).
- Consumers ported and green: `pytest plugins/openai_responses/tests -q` →
  595 passed; `-m "integration and not api and not saved_credentials and not
  manual"` → 22 passed (debug log, cache boundaries, benchmark harness).
- `ruff`/`black` clean; `pyright` on the changed files reports only
  pre-existing patterns (Optional loggers, protocol override signatures).

Files: `core/python/agent_core/types.py` (both protocols),
`core/python/agent_core/plugin/{feature,extension,provider,adapters}.py`,
`core/python/agent_core/core.py`
(`_apply_prepare_request_hooks`, three send paths),
`core/python/tests/test_prepare_request_hook.py`, `plugins/docs/feature-plugins.md`
(new section + protocol listing), `plugins/docs/provider-extensions.md`
(lifecycle list), root `AGENTS.md` (one sentence). The core reference pages
are autodoc directives and pick up the docstrings automatically.

Deviations from the plan: hook input is the provider-declared request
messages when present (see Implementation Notes); `_pre_request` signature
unchanged. Deferred: making `history_native_messages` the only way to pass
history to the wrapper sends (kept optional for source compatibility).

## Post-completion follow-up

2026-12-02, same day, requested by the user after reviewing the wrapper's
request-local state: the wire/history split was moved out of the wrapper.

- `_apply_prepare_request_hooks` now writes the hook result to the provider's
  request-only channel `state["request"]["messages"]` when the provider
  declared it and returns the history unchanged for the send; the provider
  (OpenAI Responses) already prefers that channel over its `native_messages`
  argument. Without the channel the hook output replaces the history for the
  request and is persisted — the pre-existing `initialize_request` semantics.
- Removed from `ProviderWrapper`: `_request_wire_input`,
  `_request_history_native`, `_remember_send_input`, `_rebase_to_history`, the
  `history_native_messages` keyword on the three sends, and the reset in
  `initialize_request`. The Design and Completion Notes sections above
  describe the superseded rebase mechanism.
- Protocol docstring, `plugins/docs/feature-plugins.md`,
  `plugins/docs/provider-extensions.md` and `AGENTS.md` state the
  channel-dependent semantics.
- Tests: `core/python/tests/test_prepare_request_hook.py` gained a provider
  fixture that declares `request.messages` (request-only path) and a test for
  the no-channel path (hook output becomes history); the rebase helper test
  was removed. Evidence: 11 passed; `pytest core/python/tests -q` → 657
  passed; openai_responses default suite 597 passed and non-API integration
  slice 19 passed (markers on the wire, none stored, debug log records).
- The remaining request-local wrapper state (`_last_native_messages`,
  `_request_context`, per-chunk `self.state`) is tracked in
  `tasks/20261202-provider-wrapper-request-channels.md` (Draft).
