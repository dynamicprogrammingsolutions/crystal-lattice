# Cache boundaries on the `prepare_request` hook, request debug log, cache benchmark

Parent Task: tasks/20261202-openai-prompt-cache/000-main.md
Depends On: tasks/20261202-core-prepare-request-hook.md

Port the request debug log and the explicit prompt-cache boundary policy to
the core `prepare_request` hook, add a cache benchmark that measures the
variants on the three current model lines, and record the decision.

## Requirements checklist

- [x] Request debug log (`enable_request_debug_log`): one `request` record per
  sent attempt built from the post-hook native messages (rendered prompt
  included), `transport` records for retries/failures, exactly one `response`
  record per request joined by debug id with backend `cached_tokens`,
  `cache_write_tokens` (+ `ttl_30m_tokens`/`ttl_12h_tokens`), and the real
  session id. `summarize_request_debug_log` buckets `first_*` separately.
- [x] The interim provider-local observer/transformer registry
  (`openai_responses_runtime.py`, provider send sites) and its tests are
  removed; no provider-local hook remains.
- [x] Prompt-cache boundary policy, opt-in on `OpenAIResponsesPromptCachingExtension`
  (or a sibling feature if the hook order needs it): `prompt_cache_ttl`
  (`30m`|`12h`), `prompt_cache_mode` (`implicit` default | `explicit`),
  `prompt_cache_breakpoints` (`none` default | `auto`),
  `prompt_cache_tool_output_breakpoint` (default off); GPT-5.6+ only;
  `auto` marks the end of the initial developer block and the last user
  message (copy-on-write), within the 4-write budget (3 in implicit mode).
- [x] Markers never reach stored native history or core messages, on any
  send path or after a failed request.
- [x] Benchmark script `plugins/openai_responses/scripts/benchmark_prompt_cache.py`
  (+ a `saved_credentials` test that only asserts the variants are accepted):
  capability probe first (does the ChatGPT backend accept
  `prompt_cache_options`, `prompt_cache_breakpoint` on `input_text`, on
  `function_call_output`), then interleaved variants A implicit, B implicit +
  `ttl: 12h`, C implicit + `auto` breakpoints, D explicit-only + `auto`;
  realistic shape (tools ≈3.7k tokens, developer prompt ≈12k, growing tool
  rounds), 12 sequential requests per variant with 10–30 s gaps plus one
  after a 35-minute idle; models `gpt-5.6-luna`, `gpt-6.1-terra`,
  `gpt-6.2-sol` and one run on `gpt-6.2-sol`/`gpt-5.6-sol`; reports hit
  rate, mean cached ratio, first-after-idle cached tokens, backend cache
  writes; writes NDJSON + a markdown summary.
- [x] Decision recorded in `plugins/openai_responses/docs/development/cost-estimation.md`
  (default variant, or keep implicit) with the benchmark numbers.

## Open requirement questions

- Resolved by the probe (see Completion Notes): the ChatGPT endpoint rejects every
  explicit cache field on all three lines, so no default change.

## Execution plan

Status: Approved

### Design

- **Debug log** = `OpenAIResponsesRequestDebugExtension` using `prepare_request`:
  `initialize_request` only allocates the debug id (session id from the
  hook `context`); `prepare_request` fingerprints the final native messages
  and the payload in `state["request"]["payload"]` (params include
  `reasoning`, `include`, `prompt_cache_options`), compares with the previous
  wire request of the session (module memory), writes the `request` record.
  Retry/failure records: the provider exposes per-request attempt and
  transport events in `state["request"]["transport_events"]` (replacing the
  interim `notify_wire_event` calls); the extension writes `transport`
  records in `finalize` (deduplicated by the pending entry) together with the
  `response` record (usage from the raw key with fallback to the public
  `usage`).
- **Boundaries** = policy in `prepare_request` of the prompt-caching
  extension (extension hooks run after feature hooks), copy-on-write marking
  of the outgoing items only; stored history untouched by construction (core
  guarantee). The `place_prompt_cache_breakpoints` /
  `model_supports_explicit_cache` helpers already written and unit-tested are
  kept.
- **Benchmark** drives `AgentApplication` (real path, temp sessions dir,
  `chatgpt_usage_journal_path` in a temp file for per-request usage),
  constructs tool-loop history as provider-native items (`function_call` +
  `function_call_output` pairs, ≈1.5k tokens each) appended between requests,
  one session + `prompt_cache_key` per variant, variants interleaved
  round-robin, marker in the script's own `pytest.mark.benchmark`-style
  opt-in (`--run` flag; the test is `saved_credentials` + `api` + `slow_integration`).

### Steps

- [x] After the core hook lands: remove the runtime registries and provider
  send-site changes; keep `apply`/`notify` only if the core hook cannot cover
  a case (it should not).
- [x] Port the debug extension to `prepare_request`; provider transport
  events into state; update unit tests and the application-level test
  (rendered prompt on the wire, one record per request, retries recorded).
- [x] Port the boundary policy to `prepare_request`; keep the boundary unit
  tests and the application-level wire-vs-history test; add the failure-path
  (no leak after an errored request) case.
- [x] Write the benchmark script and its saved-credentials acceptance test;
  run the capability probe live, then the matrix (budget: subscription rate
  limits, ≈4–5M input tokens for the full matrix; run per model line).
- [x] Record the decision and update docs: `README.md` (debug log section,
  prompt-caching options), `docs/development/cost-estimation.md`,
  `docs/development/usage-journal.md`.
- [x] Update the parent checklist and this file with completion notes.

### Implementation decisions and open questions

- Decision: `auto` spends the write budget on the latest boundaries first.
- Decision: a single TTL knob applies to the request and to every breakpoint;
  per-breakpoint TTLs are deferred until the benchmark shows a benefit.
- Open: if the ChatGPT backend rejects `prompt_cache_breakpoint` on
  `function_call_output`, the tool-output option stays documented as
  API-mode-only or is dropped.
- Open: whether to keep the `transport` records real-time (write on event)
  or at finalize; finalize-only is the default unless the debug log is needed
  to watch a hanging request live.

### Documentation

- `plugins/openai_responses/README.md`: prompt-caching options (mode, TTL,
  breakpoints), request debug log records.
- `plugins/openai_responses/docs/development/cost-estimation.md`: benchmark
  results and the default decision.
- `plugins/openai_responses/docs/development/usage-journal.md`: pointer to
  the debug log and benchmark.
- Script `--help` text documents flags, cost and the state-dir env.

### Task checklist

- [x] Remove interim registry/provider changes
- [x] Debug extension on the hook + tests
- [x] Boundary policy on the hook + tests
- [x] Benchmark script + acceptance test
- [x] Live probe (all three lines); matrix runs skipped — void on the ChatGPT endpoint
- [x] Decision + docs

### Requirement verification

- Debug log: application-level test through `AgentApplication.send_request`
  with the system-message feature: `request.items` digests equal the sent
  body, `{{…}}` absent, exactly `["request","response"]` per request, retry
  scenario → `request, transport, request, response`, session id present.
- Boundaries: application-level test asserts markers on the sent body and
  none in stored `native_messages`/core messages, including after a request
  that ends in a provider error.
- Benchmark: the acceptance test passes on all three lines (variants
  accepted or rejected with a recorded 400); the summary file contains hit
  rates per variant/model.

### Additional implementation verification

- `pytest core/python/tests -q`, `pytest application/python/tests -q`,
  `pytest plugins/openai_responses/tests -q`, `ruff`, `black`, `pyright` on
  changed files.

## Implementation Notes

- Built first as a provider-local observer/transformer registry; the user
  rejected that workaround (2026-12-02) in favour of the core hook, so the
  registry and the provider send-site changes were removed and both plugins
  were ported to `prepare_request` (see the core task).
- Transport events (terminal-error retries, stream recovery, ChatGPT auth
  recovery, attachment re-uploads, failures) are recorded in place on
  `state["request"]["transport_events"]` by the provider's worker thread and
  written by the debug extension in `finalize`. An earlier attempt yielded
  them as internal stream chunks, which leaked into direct `stream_api`
  callers and into `call_api`'s error path; dropped.
- Debug-log records are now `request` (one per request, from the hook, with
  the rendered prompt and the payload parameters known at hook time — `stream`
  is added later by the provider), `transport` (retries/failures) and one
  `response` (deduplicated across the core's repeated finalize calls).
- Boundary policy sends `prompt_cache_options` only when non-empty (an empty
  object was rejected by the backend) and never in ChatGPT mode.
- Benchmark harness: tools must use the core tool schema format and the
  OpenAI tools extension must be registered; one `AgentApplication` per
  process may own a config dir, so all instances share `config_dir`; rounds
  end with a tool output like a real tool-loop step; the ChatGPT auth feature
  is required to load the saved token.
- The saved test login (`plugins/chatgpt-auth-app/tests/.manual-state`) has a
  stale refresh token (rotated by the running app); the live probe used
  `CHATGPT_TEST_STATE_DIR=~/.crystal` whose access token is valid to
  2026-12-05, so no refresh/write happened.
- Side finding: the user's `terminal event error: unknown error` traceback was
  a gpt-6.1-sol request of ≈304k input tokens (session `4ba86594…`) that the
  backend rejected three times with a message-less `error` event; gpt-5.6-sol
  accepted 287k the same hour. The provider now keeps the event fields in the
  error message (`test_terminal_error_event_without_message_keeps_event_fields`).

## Completion Notes

Outcome: debug log and boundary policy run on the core hook without any
provider-local registry; the capability probe answered the open question —
the ChatGPT endpoint rejects `prompt_cache_options`, `prompt_cache_breakpoint`
on text blocks and on tool outputs on gpt-5.6-luna, gpt-6.1-terra and
gpt-6.2-sol — so ChatGPT mode stays implicit-only (enforced in the policy) and
the explicit controls are API-key-mode opt-ins. The variant matrix was not run
(it is void on the ChatGPT endpoint); the implicit baseline is documented from
the usage journal. Nothing committed.

Evidence (2026-12-02):
- `pytest plugins/openai_responses/tests -q` → 595 passed;
  `-m "integration and not api and not saved_credentials and not manual"` →
  22 passed, including `test_agent_application_openai_responses_request_debug_log.py`
  (rendered prompt on the wire, one record per request, retry recorded),
  `test_agent_application_openai_responses_prompt_cache_boundaries.py`
  (markers on the wire, none stored, tool-loop history) and
  `test_openai_responses_prompt_cache_benchmark.py::test_benchmark_harness_builds_a_production_shaped_request`.
- Unit: debug extension 13 passed; boundaries 18 passed (incl. ChatGPT-mode
  skip); provider terminal-error event test passed.
- Live: `benchmark_prompt_cache.py probe` on all three lines → every explicit
  field rejected with the recorded 400 messages (`tmp/prompt_cache_benchmark/*/probe/results.json`).
- `ruff`/`black` clean; `pyright` shows only pre-existing patterns.

Files: `plugins/openai_responses/src/openai_responses_plugins/`:
`openai_responses_request_debug_extension.py`, `openai_responses_prompt_caching_extension.py`,
`openai_responses_provider.py` (transport events, bare-error diagnostics),
`openai_responses_runtime.py` (registry removed). Tests:
`test_openai_responses_request_debug_extension_unit.py`,
`test_openai_responses_prompt_caching_boundaries_unit.py`,
`test_agent_application_openai_responses_request_debug_log.py`,
`test_agent_application_openai_responses_prompt_cache_boundaries.py`,
`test_openai_responses_prompt_cache_benchmark.py`,
`test_agent_application_openai_responses_prompt_caching.py` (UI keys),
`test_openai_responses_provider_unit.py` (bare error event). Script:
`scripts/benchmark_prompt_cache.py`. Docs: `README.md` (cache controls, debug
log), `docs/development/cost-estimation.md` (decision).

Deferred / follow-up: measure the explicit variants on the API endpoint with
an API key (costs real money); re-run `probe` when the ChatGPT backend may
have changed; consider native compaction defaults for agents that reach
≈300k input tokens.

## Post-completion follow-up

2026-12-02, hosted verification requested by the user after the commits:

- Saved ChatGPT login (`-m saved_credentials`, `CHATGPT_TEST_STATE_DIR=~/.crystal`
  because the test-state login's refresh token is stale): 16 passed after
  aligning two tests with the backend-counter contract of Change B
  (`usage_cached_tokens_formatted` when the backend reported `cached_tokens`,
  `usage_estimated_cached_tokens` only for the fallback; cache hits are printed,
  not asserted). Pre-existing failure left alone:
  `test_openai_responses_chatgpt_reasoning_effort_ultra_gpt_5_6_sol` expects
  `effort: ultra` on gpt-5.6-sol, but the model-controls catalog does not list
  `ultra` for that model, so the extension drops it — a catalog/test mismatch to
  decide on separately.
- Hosted API (`-m "integration and api and not slow_integration"`): full run
  29 passed / 38 failed; rerunning the failing files gave 45 passed / 6 failed,
  so most failures were load-dependent (rate limits/timeouts). Reproducible
  ones: the same `ultra` effort mismatch (API variant); the apply-patch
  real-API tests never saved the session before `send_request`, which the
  request preflight (commits `5a2e95b7`, `4c5ff639`) rejects — fixed by saving
  the session (2 passed live); the websearch non-streaming test and the seeded
  reasoning scenario (`'Fox' != 'Clock'`) failed in the full run but passed
  alone, i.e. flaky/model-behaviour drift, not request-path defects.
