# Add Bounded Headless Activity and Explicit Session Read Views

Make ordinary headless runs observable without unrestricted event payloads or
oversized command lines, and let local Python/CLI callers inspect live,
selected-snapshot, and explicit-snapshot history without mutating frontend
selection state.

## Requirements checklist

- [x] Python run progress reports ordered completed intermediary assistant
      messages, tool calls, tool results, and terminal request state through
      bounded structured records without hidden reasoning, unrestricted tool
      arguments, complete tool results, provider-native data, or binary data.
- [x] Observable assistant and tool-result records carry canonical message
      indices when available so a persisted full message can be retrieved
      separately.
- [x] The one-shot run command supports bounded human progress and bounded
      machine-readable JSONL progress whose individual records cannot exceed
      the documented product-owned line bound.
- [x] `run --format json` returns a naturally compact result by default,
      reports original output length and truncation, avoids duplicating
      unrestricted final messages, and retains an explicit full-result mode.
- [x] Existing Python `AgentRunResult.to_dict()` and low-level
      session/message projection contracts remain exact; compact CLI rendering
      does not silently rewrite canonical persisted data.
- [x] Local Python and CLI callers can enumerate snapshots with identity,
      creation time, reason, structured metadata, message count, and selected
      state without exposing filesystem paths.
- [x] Projected messages, compact history, and single-message retrieval accept
      explicit selected, live, or snapshot sources and report the resolved
      source, snapshot identity, and readonly state.
- [x] Explicit live and snapshot reads never select, restore, clear, delete,
      or otherwise mutate snapshot selection or session write eligibility.
- [x] Local Python and CLI callers can retrieve one exact session summary
      without enumerating or filtering the complete session collection.
- [x] Compact message rows expose an optional canonical metadata timestamp
      without claiming that every message or plugin supplies one.
- [x] Current specifications, package-user guidance, external-project access
      guidance, and focused distribution smoke expectations describe only the
      verified compact-output, activity, and read-view behavior.

Parent Task:
`tasks/20260825-crystal-lattice-product-positioning-and-website/000-main.md`

Related completed task:
`tasks/20260825-crystal-lattice-product-positioning-and-website/021-headless-agent-runs-and-optimized-history-api.md`

## Approved scope and decisions

- The user approved implementation of both immediate follow-ups on
  2026-10-20.
- This task changes ordinary local Python and one-shot CLI behavior only. It
  does not add or constrain Codex-compatible or other vendor-compatible
  persistent-subagent tools.
- Exact low-level `sessions` and `messages` queries remain exact. The normal
  `run --format json` representation becomes compact by default; callers
  explicitly request the prior complete result representation.
- Python `AgentRunResult` retains complete in-process fields and exact
  `to_dict()` serialization. A separate compact serialization owns CLI JSON.
- Selected snapshot remains the compatibility default for reads. Explicit
  `live` and `snapshot` selectors bypass selection without changing it.
- Source provenance is control metadata and remains present even when
  message-field JSONPath projection is requested.
- HTTP and frontend adapters are not required. Existing HTTP snapshot and
  selected-view behavior remains compatible.

## Supporting details

- The current progress normalizer reports assistant start but omits completed
  intermediary assistant messages. It reports tool names and bounded
  display-aware tool-result previews.
- Public `final` and `tool_results` events already contain start indices and
  canonical message payloads from which safe bounded activity can be derived.
- The current CLI serializes complete `output_text` and `final_messages` into
  one JSON line. A large assistant message or metadata object can exceed the
  host tool's physical-line limit.
- `AgentApplication` already supports selected and live loads, explicit
  snapshot storage loads, snapshot enumeration, exact session summaries, and
  canonical message/history projections. The missing work is one explicit
  read-view resolver plus local SDK/CLI adapters and provenance.
- Snapshot records already read their persisted payloads during enumeration,
  so deriving canonical message count requires no additional snapshot file
  read.
- Timestamp-extension messages store their canonical timestamp under
  `message.metadata.timestamp`; historical and plugin-independent messages may
  omit it.

## Execution plan

Status: Approved

Define one application-owned resolved read-view type with a source kind,
optional snapshot ID, and readonly state. Add one resolver to
`AgentApplication` and route message documents, compact history, and canonical
single-message lookup through it. Keep selected-source behavior as the
default, while explicit live and snapshot modes bypass the selection store.
Attach provenance after message JSONPath projection so safety metadata cannot
be accidentally projected away.

Extend snapshot records with canonical message count and expose a path-free,
immutable local snapshot descriptor. Add local runtime methods for exact
session summary and snapshot inventory. Add a read-only `snapshots` command,
an exact `sessions --session` form, and mutually exclusive `--live` /
`--snapshot` selectors to `messages` and `history`.

Extend compact messages with an optional metadata timestamp. Existing compact
projection remains deterministic and budgeted; timestamp does not consume the
content budget and is absent from serialized rows when unavailable.

Extend `RunProgress` with sequence, canonical message index, content length,
and truncation information. Normalize completed `final` events into bounded
assistant activity, retain safe tool-call identity without raw arguments, and
normalize tool results with display metadata and canonical indices. Assign
monotonic sequence numbers at the runtime observer boundary.

Add compact CLI result serialization with a fixed output preview bound,
original length, truncation state, and final canonical indices. Preserve exact
Python result serialization and add `--full-result` as the explicit complete
CLI JSON form. Add `--progress-format text|jsonl`; JSONL uses compact
serialization and bounded fields on stderr.

Update the headless-run and session-query specifications before claiming the
behavior in package-user docs. Keep the external-project guidance concise but
advertise machine-observable progress, explicit read views, exact session
lookup, and snapshot inventory after subprocess verification.

### Implementation decisions and open questions

- Decision: completed assistant messages are observable activity; token-level
  partials and hidden reasoning are not.
- Decision: tool-call activity uses tool name/call ID and only explicitly
  safe display metadata. Raw arguments are never a fallback.
- Decision: compact CLI output uses an implementation-owned preview limit;
  callers do not supply line or character budgets for normal operation.
- Decision: `--full-result` is valid only with JSON output and intentionally
  restores the complete `AgentRunResult.to_dict()` representation.
- Decision: explicit snapshot reads require a matching snapshot payload but
  do not require or change current selection.
- No unresolved requirement question blocks execution.

### Documentation

- Extend the package-owned headless-run specification and `HLR-###`
  requirements with bounded activity/result and explicit read-view contracts.
- Update the session-query specification where provenance is retained outside
  projected message data.
- Update `application/python/docs/headless-agent-runs.md` with progress JSONL,
  compact/full results, snapshot inventory, explicit source reads, exact
  summary, and focused full-message retrieval.
- Update `application/python/docs/session-data-query.md` for exact session
  lookup and source-aware message queries.
- Update the config-owned access guidance only after the commands pass focused
  tests.

### Task checklist

- [x] Add specification requirements and technical contracts.
- [x] Implement and test resolved session read views in `agent_app`.
- [x] Implement and test timestamp-aware compact history.
- [x] Implement and test local snapshot descriptors, inventory, exact summary,
      and source-aware read methods.
- [x] Implement and test bounded assistant/tool activity and progress sequence.
- [x] Implement and test compact/full CLI run results and JSONL progress.
- [x] Implement and test `snapshots`, `sessions --session`, and source-aware
      `messages`/`history` commands.
- [x] Update access guidance, package-user docs, and distribution smoke
      expectations.
- [x] Run focused Core/application tests, complete default suites as
      proportionate, static checks, JSON validation, documentation build, and
      whitespace checks.
- [x] Add completion evidence and update parent/subtask status.

### Requirement verification

- **Bounded activity:** A deterministic multi-turn tool provider emits an
  intermediary assistant message with a tool call, a long tool result, and a
  final assistant answer. Public Python progress contains ordered bounded
  assistant/tool records with canonical indices and no raw arguments, long
  result, reasoning, or native payload. Each referenced persisted message is
  retrievable in full.
- **CLI progress/result:** A real subprocess uses JSONL progress and compact
  JSON output. Every progress line remains under the fixed bound and parses;
  the compact result reports truncation and contains no complete final-message
  metadata. `--full-result` returns the complete legacy structure only when
  explicitly requested.
- **Read views:** One session has a selected snapshot and a newer live tail.
  Python and real CLI calls read default-selected, explicit-snapshot, and
  explicit-live messages/history/full messages with correct provenance while
  the selected snapshot ID and live file remain unchanged.
- **Snapshot inventory and summary:** Python and CLI inventory report path-free
  metadata, count, and selection; exact summary returns the established shared
  summary shape without collection filters.
- **Timestamp:** Compact projection includes a canonical timestamp when
  present and omits it when absent without changing content budgets.
- **Compatibility:** Existing exact session/message projections, Python full
  result serialization, HTTP behavior, terminal behavior, and default
  request/session tests continue to pass.

### Additional implementation verification

- Run focused tests in `core/python/tests/test_history_projection.py`,
  `core/python/tests/test_application_session_snapshots.py`,
  `application/python/tests/test_local_agent_runtime.py`, and
  `application/python/tests/test_headless_cli.py`.
- Run the application default suite and affected Core application/history
  suites.
- Run Ruff and targeted Pyright over changed public types and adapters.
- Run JSON validation for the default config, documentation preparation, and a
  normal MkDocs build.
- Run `git diff --check` and inspect that no HTTP/frontend, provider,
  persistent-subagent, generated-doc, credential, or personal-config changes
  entered the implementation.

## Implementation Notes

- 2026-10-20: Added the application-owned read-view resolver and retained the
  selected view as the compatibility default. Local message projection adds
  provenance after JSONPath projection; explicit live/snapshot reads do not
  access the selection mutators.
- 2026-10-20: Added path-free snapshot inventory, exact session summary,
  compact timestamps, `snapshots`, `sessions --session`, and source selectors
  for `messages` and both compact/full `history`.
- 2026-10-20: Added completed assistant activity, tool-call assistant indices,
  display-aware indexed tool-result activity, and per-run monotonic progress
  sequence. JSONL progress contains bounded normalized fields and no raw tool
  arguments.
- 2026-10-20: Selected a 6,000-character serialized JSON budget for default
  CLI `output_text`, leaving exact Python serialization unchanged and adding
  explicit `--full-result` CLI JSON. This bounds escape-heavy/control-heavy
  strings as serialized rather than assuming source character count equals
  physical output size.
- 2026-10-20: The first complete application run exposed one missing `json`
  import in the compact serializer after 584 tests passed. The import was
  added; focused regression coverage then passed. The complete application
  rerun passed 585 tests with one intentional skip and 122 deselections.

## Completion Notes

- **Outcome:** Delivered bounded observable assistant/tool activity, JSONL
  progress, compact default CLI run JSON with explicit full-result mode,
  snapshot inventory, exact session lookup, selected/live/explicit-snapshot
  reads with provenance, and optional compact timestamps.
- **Safety and compatibility:** Progress excludes hidden reasoning, raw tool
  arguments, complete tool results, provider-native payloads, and binary data.
  Explicit reads preserve selected-snapshot state. Exact Python result
  serialization and exact low-level session/message data remain available;
  HTTP/frontend behavior and persistent-subagent contracts were not changed.
- **Focused verification:** The final combined Core/application/runtime/CLI/
  guidance/distribution slice passed 107 tests. Long assistant output,
  control-heavy JSON escaping, long tool output, canonical indices, JSONL
  line bounds, full-result escape, snapshot selection preservation, and full
  message retrieval all have focused assertions.
- **Default suites:** The final application suite passed 585 tests with one
  intentional skip and 122 deselections. The final Core default suite passed
  642 tests with 27 deselections and one expected failure.
- **Static and documentation verification:** Changed-file Ruff and Black,
  targeted Pyright, default-config JSON validation, `git diff --check`,
  documentation preparation, and a normal MkDocs build passed. The build
  retained repository-existing navigation and unrelated plugin-link warnings.
- **Plan deviations and findings:** A serialized JSON budget was used instead
  of a source-character-only limit so escaping cannot violate the physical
  line target. The first application-suite run found one missing import; it
  was fixed and the complete suite rerun passed. No hosted provider, remote
  service, frontend, HTTP, or persistent-subagent change was needed.
- **Deferred scope:** Storage-level lazy projection, automatic pagination for
  exact low-level queries, HTTP/frontend explicit snapshot selectors, and
  model-facing persistent-subagent observation remain separate work.