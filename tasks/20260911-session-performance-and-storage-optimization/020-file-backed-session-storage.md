# Optimized file-backed session storage

Establish a reusable realistic session-performance benchmark first, then use
its evidence to plan and verify optimized file-backed session storage in a
later approved phase.

## Requirements checklist

- [ ] **FSS-001** The canonical file-backed session representation separates
  lightweight session metadata from append-oriented message data.
- [ ] **FSS-002** The canonical representation uses compact serialization and
  does not retain formatting whitespace that nearly doubles sampled session
  sizes.
- [ ] **FSS-003** Normal message appends do not require parsing and rewriting
  all earlier core messages.
- [ ] **FSS-004** Last-N and indexed message-range reads perform work
  proportional to the requested range plus bounded index/tail work rather than
  the complete session history.
- [ ] **FSS-005** Retained provider-native history has a defined efficient
  representation that does not force the lightweight session record to
  contain the complete native history.
- [ ] **FSS-006** Readers never observe a mixed session assembled from
  metadata and message/native files belonging to different published states.
- [ ] **FSS-007** Delete, modify, slice, restore, and other structural history
  operations produce a coherent canonical state and reclaim or compact
  obsolete records according to documented behavior.
- [ ] **FSS-008** A crash or interrupted append cannot make all previously
  published session data unreadable; incomplete trailing data has defined
  detection and recovery behavior.
- [ ] **FSS-009** Existing monolithic JSON sessions remain importable through
  a defined migration or lazy-conversion path.
- [ ] **FSS-010** Sessions remain exportable as portable single-file JSON with
  equivalent supported session content.
- [ ] **FSS-011** Session-list fields and message counts are available from
  lightweight metadata without importing message or native-history payloads.
- [ ] **FSS-012** Inactive request status can inspect a bounded tail of message
  records rather than importing complete history.
- [ ] **FSS-013** Storage format/version compatibility, migration failure,
  rollback, and backup behavior are covered by automated tests.
- [ ] **FSS-014** The shared benchmark demonstrates improved large-session
  range-read and append behavior without unacceptable regression for small
  sessions.
- [ ] **FSS-015** The benchmark fixture pool contains one unchanged complete
  turn from each of three to five randomly selected recent sessions under the
  repository-local `.crystal/sessions` root.
- [ ] **FSS-016** One seeded random master turn sequence produces natural
  fixtures of at least 50, 100, 200, 400, and 800 core messages, stopping only
  at complete-turn boundaries.
- [ ] **FSS-017** Controlled-tail fixtures for primary last-50 comparisons end
  with the same fixed real-message suffix, while natural-tail fixtures retain
  realistic seeded turn-boundary variation.
- [ ] **FSS-018** Stable extraction verifies source state before and after
  reading, self-contained native references, native integrity, and
  export/import/export semantic equivalence.
- [ ] **FSS-019** The reusable baseline separately measures raw JSON work,
  session/store operations, application operations, local HTTP, and an
  SDK-initiated load/reload through `ChatController`, `RestAgentBackend`, and
  `FetchTransport`.
- [ ] **FSS-020** Write benchmarks append exactly one message and distinguish
  raw serialization, store save, application save with post-save reload, and
  HTTP append with its full-session response.
- [ ] **FSS-021** Same-session concurrency uses independent controllers,
  backends, and transports; different-session controls use equivalently warmed
  payload-identical clones with different session IDs.
- [ ] **FSS-022** Write/read overlap is proven by lock/save timestamps, and the
  controlled-delay case releases readers only after the writer enters delayed
  save while holding the session lock.
- [ ] **FSS-023** Steady-state, concurrent-batch, and fresh-process sample
  counts, warmups, reported percentiles, scenario order, and outlier policy are
  fixed and recorded.
- [ ] **FSS-024** Reports use precise process/cache-state labels and never
  claim cold filesystem access unless page-cache state is explicitly
  controlled.
- [ ] **FSS-025** Representative 50-, 200-, and 800-message runs record Python
  and Node CPU/memory/GC data plus storage read/write/import/export/reload
  counters.
- [ ] **FSS-026** Actual HTTP response bytes are counted at the ASGI response
  boundary without cloning, reserializing, or buffering a second copy of the
  response.
- [ ] **FSS-027** Fixture reports include actual canonical, compact, core,
  native, metadata, last-50, role/type, tool, per-message, largest-result, and
  complete-turn size/composition measures.
- [ ] **FSS-028** Session-list and request-status baselines use separate
  session-count and active/inactive matrices rather than one large session
  standing in for hundreds of records.

## Scope

### Current planning scope

This Draft covers only the shared fixture generator and reusable performance
baseline required by FSS-015 through FSS-028. It does not authorize a storage
format, migration, locking, API, frontend, or bridge optimization.

In scope:

- Three to five unchanged complete turns selected randomly from recent real
  sessions.
- Seeded natural and controlled-tail fixture generation at approximately 50,
  100, 200, 400, and 800 core messages.
- Stable extraction and semantic fixture validation.
- Raw JSON, core session, store, application, HTTP, and frontend SDK benchmark
  layers.
- One-message write decomposition.
- Same-session and different-session concurrent reads.
- Ordinary and controlled write/read overlap.
- Precise steady-state and fresh-process measurement policy.
- Scoped CPU, memory, GC, storage-operation, and wire-byte instrumentation.
- Separate session-list and request-status workload dimensions.
- A compact committed baseline report and reusable generated workspace.

Out of the current planning scope:

- Selecting or implementing optimized session storage.
- Creating a persisted-storage specification.
- Migration, compaction, recovery, or rollback implementation.
- Changing the locking mechanism.
- React, React Native, or native rendering timing.
- Bridge timing or compression.
- Settings or UI-schema reload timing.
- Provider API calls or deterministic provider-plugin generation.
- Operating-system page-cache eviction.
- A full Cartesian product of every size, operation, process state, and
  concurrency level.
- Latency pass/fail thresholds for the initial baseline.

Parent Task:
`tasks/20260911-session-performance-and-storage-optimization/000-main.md`

Depends On:
`tasks/20260911-session-performance-and-storage-optimization/010-openai-usage-projection-and-response-mutation-probe.md`

## Requirement questions and decisions

- **Decision:** Keep selected session content unchanged; do not introduce
  placeholders or a redaction framework.
- **Decision:** Randomly select three to five recent sessions and one complete
  turn from each using a reported fixed seed.
- **Decision:** Generate by minimum core-message count, not byte target.
- **Decision:** Standard targets are 50, 100, 200, 400, and 800 core messages.
- **Decision:** Stop only at complete-turn boundaries, so actual counts may
  exceed their targets.
- **Decision:** Generate one seeded natural master sequence through at least
  800 messages and derive increasing natural fixtures from its prefixes.
- **Decision:** Use a fixed real suffix only for primary last-50 scaling,
  concurrent-read, and reload comparisons. Other operations use natural
  fixtures.
- **Decision:** Writes append exactly one message.
- **Decision:** HTTP append is named and reported as an append with a
  full-session response, not as persistence time.
- **Decision:** The SDK reload is a first-class production-path measurement.
- **Decision:** Same-session and different-session concurrency have explicit
  independent-client topology.
- **Decision:** No measured sample is discarded as an outlier.
- **Decision:** Do not claim cold disk behavior. Report fresh-process first
  access and warm-process measurements while marking filesystem-cache state as
  unspecified.
- **Decision:** Detailed resource profiling is limited to representative 50-,
  200-, and 800-message workloads.
- **Decision:** Current execution planning ends after baseline creation.
  Storage implementation receives a later Draft informed by the results.
- **Recommendation:** Select five source sessions when five stable complete
  turns are available; accept no fewer than three.
- **Recommendation:** Use read concurrency levels 1, 2, 4, and 8, with four as
  the focused write/read overlap level.
- **Recommendation:** Use a separately labeled 250-millisecond controlled save
  delay.
- **Open:** Choose and record the exact fixture-selection, turn-mixing, and
  scenario-order seeds during implementation.

## Research details

### Why controlled last-50 fixtures are necessary

Natural real-message tails vary substantially. Previous measurements found
last-50 responses from approximately 1.2 MB through 4.8 MB. If each generated
size ends at a different random turn, a slower 800-message last-50 reload may
be caused by full-session parsing, a larger returned tail, JSON serialization,
JavaScript parsing, or several of these together.

Use two fixture families without replacing the approved real content:

1. **Natural:** Increasing complete-turn prefixes of one seeded master
   sequence. These preserve realistic variation and are used for raw,
   full-history, write, and general diagnostic scenarios.
2. **Controlled tail:** The corresponding master prefix followed by the same
   fixed sequence of complete real turns containing at least 50 messages.
   Their final 50 messages are byte-equivalent apart from unavoidable
   session-level identity. These are used only where total-session scaling
   must be isolated from returned-tail composition.

Every result still records actual last-50 response bytes.

### Existing operation boundaries

The current `FilesystemSessionStore` reads one complete pretty-printed JSON
file and imports the full `Session`. Saving exports and rewrites the complete
file. `AgentApplication.save_session` then reloads the stored session.

The message route:

```text
GET /sessions/{session_id}/messages
```

acquires the same-session process lock, imports the complete session, and only
then applies the requested range. Same-session reads therefore serialize even
though they do not mutate state.

The append route:

```text
POST /sessions/{session_id}/messages
```

imports the session, appends one message, saves and rereads it, then returns
the complete session in the HTTP response. It is an important product-boundary
measurement but is not an isolated save benchmark.

### SDK reload boundary

The production reload path is:

```text
ChatController.loadMessagesFromRangeText()
    -> ChatController.reloadMessages()
    -> RestAgentBackend.listMessages()
    -> FetchTransport.request()
    -> GET /sessions/{session_id}/messages
    -> response JSON decoding
    -> controller-state replacement
```

It includes server locking, file read/import, message projection, response
serialization, loopback HTTP transfer, JavaScript parsing, SDK normalization,
and controller update. Initial load and repeated reload remain separate
scenarios.

### Process and cache-state terminology

The reusable report uses:

- `fresh_process_first_access`: a new application/server process with empty
  in-process caches, measuring its first operation on the prepared session;
- `warm_process`: repeated operations in the same process after warmups;
- `filesystem_cache_unspecified`: the normal label because the benchmark does
  not evict or otherwise control the operating-system page cache.

For HTTP and SDK fresh-process trials, session preparation happens before
timing. Server startup is excluded unless a future benchmark explicitly
measures startup.

### Fixture stability and limitations

Extraction records file identity, size, modification time, and content hash
before and after reading. A changed source is skipped. Prefer inactive source
sessions when available.

The extracted native records must form a self-contained slice for the chosen
core turn. Validation includes native integrity and an
export/import/export semantic hash.

Generated fixtures shift native indices and recompute session-level counts and
integrity. They otherwise retain response IDs, call IDs, usage values,
timestamps, prose, tool results, and opaque provider values. The benchmark
must verify that repeated IDs do not make SDK normalization drop or merge
messages. These generated histories are approved for persistence and read
testing, not for a subsequent provider request.

### Measurement decomposition

| Layer | Primary operations |
| --- | --- |
| Raw JSON | file read, `json.loads`, `json.dumps` |
| Core session | `Session.from_dict`, `Session.to_dict`, portable import/export |
| Store | `FilesystemSessionStore.load`, `FilesystemSessionStore.save` |
| Application | `load_session_record`, runtime-resolving `load_session`, `save_session` including reload |
| HTTP | full/last-50 reads and append with full-session response |
| Frontend SDK | initial load and repeated reload through the production SDK path |
| Concurrency | same-session serialization, different-session control, write/read overlap |

The benchmark preserves these measurements rather than exposing only one
end-to-end number.

### Proposed benchmark file structure

```text
test/
├── fixture/
│   └── session-performance/
│       ├── manifest.json
│       └── turns/
│           ├── turn-001.json
│           ├── turn-002.json
│           ├── turn-003.json
│           ├── turn-004.json
│           └── turn-005.json
└── session_performance/
    ├── README.md
    ├── __init__.py
    ├── cli.py
    ├── fixture_extractor.py
    ├── fixture_generator.py
    ├── instrumentation.py
    ├── metrics.py
    ├── python_runner.py
    ├── report.py
    ├── server_instrumentation.py
    ├── baselines/
    │   └── monolithic-json-v1.json
    └── tests/
        ├── test_fixture_generator.py
        ├── test_python_runner.py
        └── test_concurrency_instrumentation.py

packages/frontend-sdk/src/integration/sessionPerformance/
├── benchmark.ts
├── instrumentedFetch.ts
├── resultTypes.ts
└── sessionPerformance.integration.test.ts

artifacts/session-performance/             # ignored generated output
├── generated/
│   └── <fixture-hash>/<mix-seed>/
│       ├── natural/
│       │   ├── session-0050.json
│       │   ├── session-0100.json
│       │   ├── session-0200.json
│       │   ├── session-0400.json
│       │   └── session-0800.json
│       ├── controlled-tail/
│       │   ├── session-0050.json
│       │   ├── session-0100.json
│       │   ├── session-0200.json
│       │   ├── session-0400.json
│       │   └── session-0800.json
│       └── manifest.json
└── runs/
    └── <run-id>/
        ├── raw/
        │   ├── python.jsonl
        │   ├── http.jsonl
        │   ├── sdk.jsonl
        │   └── resources.jsonl
        └── report.json
```

The five turn files and fixture manifest are committed. Generated sessions and
raw run data remain ignored. The committed baseline contains only metrics,
hashes, environment data, and scenario identities, not copied message content.

## Execution plan

Status: Draft

This plan covers the benchmark foundation only.

### 1. Extract a stable real-turn fixture pool

Add a read-only extraction command that:

1. Enumerates recent canonical live sessions from a supplied root.
2. Excludes snapshots, conflict backups, malformed records, currently changing
   files, and sessions without a complete user turn.
3. Records source stat/hash state, reads the candidate, then rechecks the
   source and discards it if anything changed.
4. Uses a reported seed to select five different sessions, accepting no fewer
   than three stable candidates.
5. Uses the seeded generator to select one complete turn from each session.
6. Extracts the corresponding self-contained native-history slices.
7. Performs a simple obvious-credential inspection without changing content.
8. Writes the compact turn fixtures and content-free fixture manifest.

Keep payloads unchanged. Record source hashes, selected boundaries, retained
session metadata keys, core/native counts, and fixture-pool hash.

### 2. Generate natural and controlled-tail sessions

Use one reported mixing seed to create a random master sequence of complete
turns through at least 800 core messages.

Natural fixtures are the first complete-turn prefixes that meet or exceed:

```text
50, 100, 200, 400, 800
```

Choose one fixed sequence of complete real turns containing at least 50 core
messages as the controlled suffix. For each target, take the required master
prefix and append that suffix so the target is met and the final 50 messages
are identical across controlled-tail fixtures.

Apply only the minimum structural changes:

- include the system message once;
- shift core native indices by each generated native-history offset;
- recompute session-level counts and native integrity;
- assign the generated top-level session ID.

Validate `Session.from_dict`, core import/export, semantic export hash,
native-history integrity, turn boundaries, and SDK-visible message count/order.
If repeated opaque IDs cause normalization loss, record the finding and add
only the smallest proven ID adjustment.

Write generated sessions and their composition manifest under ignored
`artifacts/session-performance/generated/`.

### 3. Add non-duplicating instrumentation

Add benchmark-owned instrumentation around production behavior:

- store/application counters for bytes read/written, temporary/final bytes,
  imports, exports, saves, and post-save reloads;
- Python CPU, RSS, allocation, and GC sampling;
- Node RSS, V8 `heapUsed`, `external`, and optional post-GC sampling;
- ASGI middleware that counts actual emitted response-body bytes and records
  request timing by benchmark request ID;
- a fetch wrapper that adds the request ID without cloning or reserializing
  responses;
- lock/save timestamp events and an explicit delayed-save latch.

Instrumentation observes the production route, store, SDK, and lock paths. It
does not replace parsing, normalization, serialization, or locking.

### 4. Fix the measurement policy

Steady-state isolated operations:

- 2 untimed warmups;
- 10 measured samples;
- raw samples retained;
- report minimum, median, p90, and maximum;
- no discarded outliers.

Concurrent operations:

- 1 warmup batch;
- 5 measured batches at each concurrency level;
- retain every request latency and batch makespan.

Fresh-process diagnostics:

- 3 process restarts;
- only for 50-, 200-, and 800-message fixtures;
- prepare/reset files before timing;
- exclude process/server startup;
- report separately from steady state.

Randomize measured scenario-group order with a reported seed. Keep each
group's warmups and measurements together. Label filesystem cache state
`filesystem_cache_unspecified`.

### 5. Run the bounded executable matrix

For all five natural fixture sizes, run:

1. raw file read;
2. `json.loads`;
3. `Session.from_dict`;
4. combined `FilesystemSessionStore.load`;
5. `AgentApplication.load_session_record`;
6. runtime-resolving `AgentApplication.load_session`;
7. `Session.to_dict`;
8. `json.dumps`/portable export;
9. `FilesystemSessionStore.save` after one message;
10. `AgentApplication.save_session` after one message, including its current
    post-save reload.

Each write sample starts from a fresh copy of the same fixture. Run separate
single-message cases for a small user message and one real large tool-result
message.

For all five controlled-tail fixtures, run:

1. HTTP last-50;
2. SDK initial last-50;
3. SDK repeated last-50 reload.

For representative 50-, 200-, and 800-message fixtures, additionally run:

1. full-history HTTP;
2. full-history SDK initial load and reload;
3. fresh-process first access;
4. detailed Python and Node resource diagnostics;
5. same-session reads at concurrency 1, 2, 4, and 8;
6. different-session reads at concurrency 1, 2, 4, and 8;
7. ordinary write/read overlap;
8. controlled 250-millisecond write/read overlap.

Name and report the HTTP write scenario:

```text
http_append_with_full_session_response
```

Separate its store/app timing, server operation timing, emitted response
bytes, and total round-trip time.

### 6. Make concurrency comparisons controlled

Primary same-session batches use:

```text
N ChatController instances
N RestAgentBackend instances
N FetchTransport instances
1 session ID
```

Different-session controls use N cloned generated sessions with different
session IDs but otherwise equivalent content, file sizes, cache preparation,
controllers, backends, and transports.

Start all read requests behind one barrier. Record each latency, completion
order, batch makespan, throughput, and same/different-session ratio.

For controlled write/read overlap:

1. writer acquires the production same-session lock;
2. writer enters the delayed store save;
3. benchmark receives the explicit delay-active signal;
4. read barrier releases;
5. reads queue through the production route;
6. benchmark releases or completes the delayed save.

For ordinary writes, retain all batches and use observed lock acquisition and
release timestamps to label whether each read actually overlapped the lock.
Do not merge overlap and non-overlap samples into one unlabeled result.

### 7. Add separate list and status matrices

Session listing:

- 1 record;
- 50 records;
- approximately 400 records;
- equivalent cloned fixtures with distinct session IDs;
- fresh-process first resolution followed by warm cached resolution.

Request status:

- one inactive 800-message session;
- a small batch of inactive sessions;
- a mixed active/inactive batch;
- fresh-process first access followed by warm cached access.

Do not cross these matrices with every fixture size.

### 8. Record fixture composition and benchmark results

For every generated fixture, record:

- canonical file and compact-JSON bytes;
- core-message, native-history, and remaining session-metadata bytes;
- actual last-50 response bytes;
- message counts by core role and native type;
- tool-call and tool-result counts;
- per-message byte minimum, median, p90, and maximum;
- largest tool-result bytes;
- complete-turn count;
- target and actual core/native counts;
- semantic and fixture hashes.

Each benchmark record includes:

- schema, benchmark, fixture, generated-session, and environment identities;
- selection, mix, and scenario-order seeds;
- operation layer and exact scenario name;
- process/cache state and concurrency topology;
- every raw latency, summary statistics, batch makespan, and throughput;
- request, response, canonical, temporary, and final bytes;
- imports, exports, saves, and reload counts;
- CPU, RSS, allocation, heap, external-memory, and GC fields when collected;
- success/error counts and semantic validation status.

Commit a content-free baseline report under
`test/session_performance/baselines/`. Keep generated sessions and raw run
records under ignored `artifacts/session-performance/`.

### 9. Add minimal benchmark verification

Add:

- one extraction/generator test covering stable-source checks, deterministic
  master mixing, target crossing, fixed last-50, native indices, and semantic
  validation;
- one small Python-runner/result-schema test using the 50-message fixture;
- one local SDK integration proving the real FastAPI,
  `ChatController`/backend/transport path and ASGI byte accounting;
- one concurrency instrumentation test proving independent clients,
  synchronized starts, delayed-save latching, and overlap classification.

Run existing focused store, application, message-route, session-list,
request-status, controller, transport, and frontend SDK integration tests. No
provider API coverage is required.

### Implementation decisions and open questions

- **Decision:** Real selected turn content is retained unchanged.
- **Decision:** One master sequence supplies nested natural fixture prefixes.
- **Decision:** Controlled-tail fixtures are limited to last-50 scaling and
  contention scenarios.
- **Decision:** All five sizes receive the inexpensive core matrix; only
  50/200/800 receive expensive diagnostics.
- **Decision:** Report p90 rather than statistically weak p95.
- **Decision:** Resource peaks may be reported for a scenario group rather
  than attributed to each individual request.
- **Decision:** Actual wire bytes are counted at the ASGI send boundary.
- **Decision:** The HTTP append response is not labeled persistence time.
- **Decision:** Different-session controls use equivalent clones and
  independent SDK client objects.
- **Decision:** Ordinary overlap samples are retained and classified from
  timestamps.
- **Decision:** List/status axes are separate and bounded.
- **Decision:** No storage implementation or specification is part of this
  execution plan.
- **Open:** Exact seeds and the small inactive/mixed request-status batch size
  are local reversible choices recorded during implementation.

### Documentation

- Add `test/session_performance/README.md` with fixture extraction/generation,
  baseline commands, fixed sample policy, process/cache terminology, result
  fields, and generated-workspace reuse.
- State that fixture turns contain unchanged real session content and must not
  be regenerated from a root containing sensitive data.
- Explain natural versus controlled-tail use.
- Explain ordinary versus controlled-delay overlap.
- Update later performance subtasks to reference stable scenario keys.
- Do not create storage, locking, API, frontend, or bridge documentation in
  this benchmark-only phase.

### Task checklist

- [ ] Add stable recent-session enumeration and seeded selection.
- [ ] Select three to five sessions and one self-contained complete turn from
  each.
- [ ] Inspect selected turns for obvious credentials without transforming
  content.
- [ ] Add the turn fixture pool and content-free fixture manifest.
- [ ] Generate one deterministic master turn sequence.
- [ ] Generate natural 50/100/200/400/800 fixtures from master prefixes.
- [ ] Generate controlled-tail variants with identical final 50 messages.
- [ ] Add semantic import/export and SDK-order validation.
- [ ] Add store/application operation and resource counters.
- [ ] Add ASGI byte/timing instrumentation and request correlation.
- [ ] Add delayed-save latching and lock-overlap timestamps.
- [ ] Implement the fixed warmup/sample/process-state policy.
- [ ] Add the all-size raw/core/store/application matrix.
- [ ] Add controlled-tail HTTP and SDK last-50 scenarios.
- [ ] Add representative full-history, resource, fresh-process, and
  concurrency diagnostics.
- [ ] Add separate session-list and request-status matrices.
- [ ] Add the shared result schema and fixture-composition report.
- [ ] Add the four focused benchmark tests.
- [ ] Run focused Python and frontend SDK verification.
- [ ] Commit the small content-free baseline report.
- [ ] Record baseline findings in implementation notes.
- [ ] Return with a separate storage implementation Draft informed by the
  baseline.

### Requirement verification

- **FSS-001 through FSS-013:** Not part of this benchmark-only execution plan;
  they remain incomplete for the later storage implementation plan.
- **FSS-014:** This phase establishes the baseline half of the before/after
  evidence. The requirement remains incomplete until storage optimization is
  implemented and remeasured.
- **FSS-015 and FSS-018:** Extraction records, stable-source checks,
  self-contained native slices, native integrity, and semantic hashes prove
  fixture provenance and validity.
- **FSS-016 and FSS-017:** Generator tests and manifests prove nested natural
  prefixes, minimum target counts, complete-turn stopping, controlled last-50,
  and reproducibility.
- **FSS-019 and FSS-020:** Scenario inventory and counters prove each
  decomposition layer and one-message write boundary.
- **FSS-021 and FSS-022:** Client topology, barriers, latches, and lock
  timestamps prove controlled same/different-session and write/read overlap
  measurements.
- **FSS-023 and FSS-024:** Result-schema validation proves fixed samples,
  warmups, percentiles, ordering seed, outlier retention, and process/cache
  labels.
- **FSS-025:** Representative reports contain Python/Node CPU, memory, GC, and
  storage-operation counters.
- **FSS-026:** ASGI instrumentation tests prove emitted bytes are counted
  without response cloning or reserialization.
- **FSS-027:** Fixture manifests contain the required actual size and
  composition dimensions.
- **FSS-028:** List/status reports contain the separate record-count and
  active/inactive matrices.

### Additional implementation verification

- Run focused `core/python` store, session-list, and request-status tests.
- Run focused `application/python` message-route and concurrency tests.
- Run `npm --workspace @crystal-lattice/frontend-sdk test`.
- Run the explicitly enabled local backend integration scenario rather than
  accepting a skipped integration test.
- Run Ruff, Black, Pyright, TypeScript, and Vitest checks over changed
  benchmark infrastructure.
- Inspect one generated natural 800-message session, one controlled-tail
  800-message session, and one baseline report without copying session content
  into task notes.