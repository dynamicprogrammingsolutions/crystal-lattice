# Provider wrapper: explicit request channels instead of instance state

Remove the request-local values the `ProviderWrapper` stores on itself so its
methods behave like pure functions of their parameters, without changing the
existing positional/keyword parameters or tuple outputs beyond additive
keyword-only `context` parameters. Two channels are affected; the third
(request-only hook output) was already moved to the provider's
`state["request"]["messages"]` channel in
`tasks/20261202-core-prepare-request-hook.md`.

## Requirements checklist

- [ ] `stream_messages` and `stream_messages_async` end every stream with one
  terminal `request_result` event carrying the accumulated native history and
  the final shared state; the core takes both from that event and passes them
  to `finalize` through its existing parameters.
- [ ] `finalize` uses its `native_messages` argument as the merge baseline
  (no fallback to instance memory); `call_api` keeps returning the merged
  history in its existing tuple.
- [ ] `_last_native_messages`, `get_last_native_messages()` and the per-chunk
  `self.state = ext_state` write are removed from the wrapper; the wrapper no
  longer holds request-local accumulators.
- [ ] The wrapper's `stream_messages`, `stream_messages_async`, `call_api` and
  `process_chunk` accept a keyword-only `context: Optional[Dict[str, Any]] =
  None`; the core passes `context=request_context` at its three send sites;
  the wrapper forwards it to extension `process_chunk`/`finalize` calls.
- [ ] `_request_context` and its reset are removed; `finalize` no longer falls
  back to instance context. Writing `context` into `state["_request_context"]`
  stays, because provider plugins read it (plugin protocol unchanged).
- [ ] Existing direct callers of the wrapper keep working (all additions are
  keyword-only with defaults); every core, application and plugin suite
  passes unchanged apart from the test adjustments below.
- [ ] A regression test runs two interleaved requests on one wrapper and
  asserts no cross-talk between their histories and state.

## Open requirement questions

None. Decisions below were agreed with the user on 2026-12-02.

## Execution plan

Status: Draft

### Design

Why the values were stored, traced through the call sequence:

- `_last_native_messages`: `stream_messages` is a generator whose events
  (`partial`, `final_messages`) cannot return the accumulated history, so the
  wrapper parked it on the instance and the core read it back with
  `get_last_native_messages()` only to pass it into `finalize`, which then
  ignored the argument. `self.state`'s per-chunk write and the core's
  `provider.get_state()` read-back are the same pattern for the final state.
  Both are solved by one additive terminal event; the generator's event dict is
  already its output type.
- `_request_context`: the wrapper's `process_chunk` and `call_api` had no
  `context` parameter, so the context was smuggled through the instance. The
  user's rule: a function that needs a value gets a parameter. `request_id`
  already travels explicitly through `initialize_request`, `stream_messages`,
  `call_api` and `stream_api`; `context` follows the same path.

Not in scope: `state["_request_context"]` (provider plugins' channel; the
plugin protocol's `call_api`/`stream_api` have no `context` parameter — a
separate protocol decision), `_extensions`/`_active_extensions` (long-lived),
and `set_state`/`get_state` as the shared-state convenience for the stateless
rebuild paths.

### Steps

- [ ] Wrapper: emit the terminal `request_result` event from both streaming
  generators (`{"type": "request_result", "native_messages": [...], "state":
  {...}}`); stop writing `self.state` per chunk and `_last_native_messages`;
  delete the attribute and `get_last_native_messages()`.
- [ ] Wrapper: `finalize` baseline = `list(native_messages)` when non-empty.
- [ ] Core: keep `native_messages`/`state` locals from the terminal event in
  the two streaming paths; pass them to `finalize`; drop the two
  `get_last_native_messages()`/`get_state()` reads.
- [ ] Wrapper: add keyword-only `context` to `stream_messages`,
  `stream_messages_async`, `call_api`, `process_chunk`; forward to extension
  calls; delete `_request_context` and the `finalize` fallback.
- [ ] Core: pass `context=request_context` at the three send sites.
- [ ] Tests: core unit test for the terminal event and the explicit context;
  interleaved-requests regression test (fails before the change); adjust the
  wrapper tests that used `get_last_native_messages()`.
- [ ] Docs: `core/python/docs` reference picks up docstrings; add a short note
  to `plugins/docs/provider-extensions.md` lifecycle list that the streaming
  terminal event carries history and state.

### Implementation decisions and open questions

- Decision: the terminal event is additive to the existing event stream rather
  than a new return value, so `for event in provider.stream_messages(...)`
  consumers keep their shape.
- Decision: `context` parameters are keyword-only with `None` defaults so
  direct callers (tests, tools) stay source-compatible.
- Open: whether `reset_state()` is still needed once the request-local
  attributes are gone (it would then only clear extensions selection).

### Documentation

- `plugins/docs/provider-extensions.md`: streaming terminal event and the
  explicit `context` parameters.
- This task's completion notes list the removed attributes.

### Task checklist

- [ ] Terminal event + finalize baseline
- [ ] Remove `_last_native_messages` / per-chunk state write
- [ ] Explicit `context` parameters, remove `_request_context`
- [ ] Tests
- [ ] Docs

### Requirement verification

- Terminal event: core unit test asserts the last event of
  `stream_messages`/`stream_messages_async` is `request_result` with the
  accumulated history (input + finals with provider metadata) and the final
  state; `finalize` receives them through its existing parameters.
- Context: a recording extension asserts it received the request context in
  `process_chunk` and in the `call_api` finalize path; the attribute no longer
  exists on the wrapper.
- No cross-talk: two interleaved `stream_messages` generators on one wrapper
  instance produce disjoint histories/state.
- Compatibility: `pytest core/python/tests -q`, `pytest application/python/tests -q`,
  `pytest plugins/openai_responses/tests -q` unchanged apart from the adjusted
  tests.

### Additional implementation verification

- `pyright` on the wrapper shows no new errors.
