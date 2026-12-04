# Session backup v1: directory backend, sync, and restore

Deliver the first working version of session backup: an opt-in application
plugin that backs up every live local session together with its snapshots and
assets to one or more configured remote backends (directory backend first),
keeps them current during work through a debounced asynchronous push, archives
rather than destroys remote data when a session is deleted locally, and
restores all, missing, or explicitly overwritten sessions. Includes the small
framework prerequisites: a post-write `session_saved` lifecycle, store access
from plugin action contexts, asset enumeration, and snapshot export/import
that preserves snapshot IDs.

Parent Task: `tasks/20261128-session-backup-sync/000-main.md`

## Requirements checklist

### Functional requirements

- [ ] **SB-001** An opt-in application plugin backs up every live local
      session as one unit with its snapshots and session-owned assets to each
      configured backend; a `backup_all` action performs the complete initial
      backup.
- [ ] **SB-002** After each successful local session write, the changed
      session (with snapshots and assets) is queued and pushed
      asynchronously after a configurable debounce (default 30 seconds). This
      covers session creation, request checkpoints, application-plugin saves,
      and snapshot restoration.
- [ ] **SB-003** Deleting a session locally archives its remote copy
      (session, snapshots, assets) without destroying remote data. Restoring
      from the archive is not part of v1; archived data is simply retained.
- [ ] **SB-004** Restore all: every backed-up session is restored into an
      empty session root together with its snapshots and assets, and the
      restored sessions load through the application.
- [ ] **SB-005** Restore missing: one or more named absent sessions are
      restored; existing local sessions are left untouched.
- [ ] **SB-006** Restore corrupted: a session that cannot be loaded locally is
      restored only with explicit overwrite; without it the restore refuses
      and reports why.
- [ ] **SB-007** Snapshot IDs and asset content are preserved on restore, and
      a restored session has no missing asset references.
- [ ] **SB-008** Backends are replaceable and can coexist: v1 ships a
      directory backend; several backends may be configured on one instance
      and each is synchronized and reported independently.
- [ ] **SB-009** Remote data is never silently overwritten: a live remote
      copy is replaced only by a newer local revision of the same session whose
      previously pushed revision still matches the remote; otherwise a
      conflict copy is stored and reported.
- [ ] **SB-010** One-shot CLI commands perform sync, status, and restore
      where that makes sense.
- [ ] **SB-011** Framework prerequisites are available to plugins: a gated,
      failure-isolated `session_saved` lifecycle after successful writes, the
      session store in plugin action contexts, asset enumeration, and snapshot
      export/import that preserves snapshot IDs.

### Non-functional requirements

- [ ] **SB-012** No regression: the default configuration and existing local
      session-store, snapshot, and asset behavior are unchanged, and existing
      test suites pass.
- [ ] **SB-013** Save and request paths never perform remote I/O; trigger
      handlers only enqueue work.
- [ ] **SB-014** Pending pushes and archive requests survive restart; the
      worker closes with its application generation and resumes from durable
      state on the next trigger or startup.
- [ ] **SB-015** Credentials are not stored in server settings, and remote
      transfer happens only when the plugin is configured.
- [ ] **SB-016** Behavior is verified at public boundaries: real
      `AgentApplication` with the filesystem store and the directory backend,
      the CLI commands, and the HTTP application-action route.
- [ ] **SB-017** Current documentation describes the new lifecycle, the
      plugin, its configuration, and the CLI commands.

## Scope and exclusions

In scope: the framework prerequisites in SB-011, the application plugin, the
directory backend with a replaceable backend boundary, the sync worker,
archive-on-delete, restore of all/missing/corrupted sessions with snapshots
and assets, CLI one-shot commands, UI elements and notifications for the
actions, documentation, and tests.

Out of scope for v1: an S3-compatible backend (follow-up task), restore from
archive, config-selectable session store (undecided), remote-only sessions
appearing in the session list or lazy hydration, merge, scheduled backups,
retention or pruning, client-side encryption, snapshot selection state,
server settings backup, and conflict backups.

## Requirement questions and decisions

### Decisions

- Decision (user): the plugin is an `ApplicationPlugin` built from existing
  triggers, actions, background processes, and context-provided stores;
  framework change stays minimal and safe.
- Decision (user): snapshots are stored and restored together with the
  session.
- Decision (user): local deletion is an archive action on the remote store,
  never destructive; no restore from archive in v1.
- Decision (user): the directory backend is the first implementation, easily
  replaced by S3 later; several backends may coexist in one instance.
- Decision (user): debounce is configurable with a 30-second default; v1 may
  add CLI commands where sensible.
- Decision (user): one stage; no regression on existing local behavior; no
  paid-service stage.
- Decision (user, direction confirmed in discussion): a post-write
  `session_saved` lifecycle is preferred over hooking `session_save_prepare`.

### Open requirement questions

- Config-selectable session store (constructor injection plus
  `application.session_store` config resolution): the user keeps this
  undecided. This plan excludes it; it can be a sibling task if approved.
- Is a compact plugin-owned specification for the remote layout, sync,
  archive, and restore semantics required before implementation, following
  the `cloud-agent-app` precedent? Recommendation: yes, compact.
- Client-side encryption: v1 relies on backend-side encryption only. Confirm
  this is acceptable for v1 documentation.

## Research and current behavior

### Verified facts

Session persistence today:

- `core/python/agent_app/sessions.py:12` defines `SessionStore`
  (`list_records`, `get_record`, `load(session_id, snapshot_id=)`, `save`,
  `delete`). `FilesystemSessionStore` is the only implementation and is
  constructed directly in `AgentApplication.__init__`
  (`application_future.py:616`); unlike `event_store` and
  `application_notification_store`, it is not injectable.
- Every session write converges on `_save_session_low_level`
  (`application_future.py:4830`): store save, list/request-status cache
  invalidation, reload. It is called from the plain save path (`:4864`) and
  the three reconcile paths (`:1449`, `:1462`, `:1487`). Tool-loop
  checkpoints go through `save_session(reconcile=True)` (`:5322`);
  `create_session` saves at `:4903`; snapshot restore saves at `:4784`.
- Lifecycle triggers are all pre-mutation (`session_save_prepare` at `:4824`,
  `session_delete_prepare` at `:4884`). Each matched lifecycle action builds
  a fresh `AgentCore` (`:1674`); this is cheap because `AgentCore.__init__`
  only creates empty registries and shares the application model cache
  (`core.py:548-572`). Lifecycle exceptions currently propagate.
- Lifecycle and session-action contexts merge a generic layer containing
  `app`, `application`, `session_asset_store`, `runtime_state_root`,
  `runtime_store`, `tool_runtime` (`app_context.py:23-30`,
  `build_lifecycle_context` at `:75`). The session store is not in the
  context and has no public accessor on `AgentApplication`.
- `delete_session` (`:4877`) runs `session_delete_prepare` with the session
  dict in context, then removes only the session file. Session assets are not
  removed by session deletion.
- `save_session` runs `session_save_prepare`, which requires the session's
  `agent_id` to resolve to a configured agent (`:1306-1318`). A restored
  session whose agent is absent on the target device cannot be saved through
  this path; it can be written through the store. `SessionListService`
  reconciles external store changes on the next list call.
- Snapshots: `create_snapshot(session, reason, metadata)` generates a new
  `<session_id>.<stamp_ns>` ID and `created_at` (`sessions.py:278-297`);
  payload is `session.to_dict()` plus `snapshot_id`, `readonly`,
  `snapshot_created_at`, `snapshot_reason`, `snapshot_metadata`.
  `list_snapshots`, `load(snapshot_id=)`, and `delete_snapshot` exist. There
  is no export/import that preserves a snapshot ID, and no snapshot
  lifecycle triggers.
- Assets: `FilesystemSessionAssetStore` (`session_assets.py`) offers
  `store_base64`, `load`, `load_bytes`, `update_manifest`, `delete`; it has no
  enumeration method. `store_base64` fails if the asset directory exists and
  sets `created_at` to now. It is reachable as `app.get_session_asset_store()`
  and as `context["session_asset_store"]`.
- Background work: `get_managed_process_registry(app.get_runtime_store())`
  (`managed_processes.py:197`) provides generation-scoped start, lookup,
  identity-safe removal, and close-on-application-close; `start()` must
  return promptly and `close()` only signals. Documented in
  `plugins/docs/managed-background-processes.md`.
- `server_settings_changed` is replayed on startup only when persisted server
  settings exist (`application_future.py:1988-2001`). Server settings are
  stored in plaintext under the runtime state root.
- Reload reconstructs `AgentApplication` through the owner factory
  (`__main__.py:2021`); managed processes are not restored after replacement.
- CLI local headless commands (`agents`, `models`, `run`, `history`,
  `sessions`, `messages`; `__main__.py:1001`) open their own runtime with
  `open_runtime` and act in-process (`_run_sessions_command` at `:1433`).
- Application plugins are initialized before the session store exists
  (`:604-617`) and receive `app` only in `execute_action`.
- `SessionStoreRecord.revision` is opaque and equality-compared; the
  filesystem revision is a stat tuple, suitable as a same-device change token.

Related work:

- `tasks/20260911-session-performance-and-storage-optimization/` keeps the
  file-backed representation canonical and is not started. This task does not
  change the live session format.
- `tasks/20260806-cloud-workspace-runtime-model/050-single-session-exchange.md`
  (Draft) moves single sessions to a running cloud workspace; different
  mechanism, no overlap.
- Reference plugins: `plugins/session-archive-app` (metadata toggle and
  lock/save pattern), `plugins/session-asset-attachments` (asset store use),
  `plugins/cloud-agent-app` (plugin-owned development specification layout).

### Assumptions to validate during execution

- Firing `session_saved` from `_save_session_low_level` reaches every durable
  write without re-entrancy problems (plugin handlers return no mutations).
- Snapshot payload round-trips byte-for-byte through store-level
  export/import without touching `SessionSnapshotRecord.path`.
- The session-list service picks up store-written restores on the next list
  call without extra invalidation.
- The settings UI schema can express a single enable toggle and debounce
  value while backend definitions stay in `config.json`.

## Execution plan

Status: Draft

### Design

**Responsibilities**

- Framework (`core/python/agent_app`): the `session_saved` lifecycle, session
  store in the generic context layer plus `AgentApplication.get_session_store()`,
  `FilesystemSessionAssetStore.list_assets(session_id)`, and
  `FilesystemSessionStore.export_snapshot(session_id, snapshot_id)` /
  `import_snapshot(payload)`. All additive; defaults and existing behavior
  unchanged.
- Plugin (`plugins/session-backup-app`, class `SessionBackupAppPlugin`):
  configuration, durable state, trigger and manual actions, UI elements and
  notifications, the sync worker, and restore. Remote I/O lives only here.
- Backend boundary (inside the plugin): a small internal protocol
  (`put_bytes`, `get_bytes`, `exists`/`head`, `delete`, `list_prefix`) with a
  `directory` implementation. The S3 implementation is a follow-up task and
  must need no plugin redesign.
- CLI (`application/python`): one-shot `backup` commands that open the local
  runtime and invoke the plugin's one-shot operations.

**Framework additions**

1. `session_saved`: run at the end of `_save_session_low_level` after the
   reload succeeds, only when an application action declares
   `trigger: session_saved`. Exceptions from a plugin action are caught and
   logged (`session_saved_action_failed`) and never fail the save. Context is
   the standard lifecycle context with the persisted session and
   `session_id`; no storage revision is placed in context.
2. `session_store` joins the generic context layer; `get_session_store()`
   returns the opaque store for the documented `SessionStore` surface.
3. `list_assets(session_id)` returns `SessionAssetRecord` values for a session
   without exposing directory layout.
4. `export_snapshot` / `import_snapshot` keep the snapshot payload format
   private to the store and preserve `snapshot_id` and `snapshot_created_at`;
   `import_snapshot` is a no-op when the ID already exists.

**Plugin configuration and state**

- `config.json`, section `application.session_backup`: `enabled` (default
  false), `debounce_seconds` (default 30), `backends` (ordered list of
  `{id, type, ...}`; v1 type `directory` with `root`). Secrets, when an S3
  backend arrives, come from `${env:...}` placeholders or the provider
  credential chain, never from server settings.
- Server settings: one live override, `session_backup_enabled`, following the
  configuration-as-startup-default rule.
- Durable plugin state under `context["runtime_state_root"] /
  session_backup/<backend_id>.json`: last pushed revision per session, known
  snapshot and asset IDs per session, pending operations (`upsert`,
  `archive` with the session payload captured at delete time), last error per
  session. Written atomically; corrupt state is rebuilt from a sweep.

**Remote layout (per backend root)**

```text
sessions/<session_id>/assets/<asset_id>/blob
sessions/<session_id>/assets/<asset_id>/manifest.json
sessions/<session_id>/snapshots/<snapshot_id>.json
sessions/<session_id>/session.json
sessions/<session_id>/meta.json
sessions/<session_id>/conflicts/<utc-stamp>-<device_id>.json
sessions/<session_id>/archived.json
```

`meta.json` is written last and carries the local revision token at push time,
`pushed_at`, `device_id`, and plugin version. A remote session is complete
only when both `session.json` and `meta.json` exist. Archive is a marker
(`archived.json` with `archived_at`, `reason`, last revision) rather than a
move: one atomic write, no large copies, trivially reversible by a future
restore-from-archive task. Restore ignores archived and incomplete sessions.

**Sync pipeline**

- Trigger actions: `session_saved` enqueues `upsert(session_id)`;
  `session_delete_prepare` enqueues a durable `archive(session_id,
  session_payload)`; `server_settings_changed` applies settings, ensures the
  worker is running, and requests a sweep. Handlers return `{}` (no
  mutations) and perform no remote I/O.
- Worker: a managed process owning one debounce queue per backend. Due items
  are pushed as one unit in order assets (skipped when the remote manifest has
  the same `sha256`), snapshots (skipped when the ID exists), `session.json`,
  then `meta.json`. Before replacing a live remote copy the worker compares
  `meta.json.revision` with its last pushed revision for that session; a
  mismatch means another writer pushed, so the local copy goes to
  `conflicts/` and the remote stays. After upload the local revision is
  re-read; if it moved the session is re-enqueued. Failures retry with bounded
  backoff, then stay pending with a notification. The worker checks its
  closed flag before each unit and before recording results.
- Sweep: on worker start and on `sync_now`, compare `store.list_records()`
  with remote `meta.json` and enqueue differences. Nothing is ever inferred
  from local absence; the only remote transitions are upsert, conflict copy,
  and the archive marker from an explicit delete.
- Multiple backends: identical pipeline per backend with independent state
  and status.

**Archive on delete**

The worker first ensures session and assets are present remotely (uploading
from the captured payload and from the local asset store, which session
deletion does not remove), then writes `archived.json`. If that upload fails,
the archive operation stays pending in durable state and is retried.

**Restore**

List remote sessions, skip archived and incomplete ones, apply the requested
session IDs, then per session under `acquire_session_lock`:

| Local state | `overwrite` | Result |
| --- | --- | --- |
| absent | either | restored |
| loads | false | skipped (single-session restore reports refusal) |
| loads | true | replaced after writing a local safety snapshot |
| does not load | false | refused with reason |
| does not load | true | replaced; corrupt original not preserved |

Session: `store.save(Session.from_dict(...))`. Snapshots:
`store.import_snapshot(payload)` for IDs not present locally. Assets:
`store_base64` then `update_manifest` to preserve `provider_refs` and
`metadata`; existing assets with the same `sha256` are skipped; under
overwrite an asset with a different `sha256` is deleted and re-stored. The
result reports `reload_sessions_list` and the restored session IDs.

**CLI**

`crystal-lattice backup sync`, `backup status`, and
`backup restore [--session ID ...] [--overwrite] [--backend ID]` as local
headless commands running one-shot operations in-process. Running them beside
an active server is safe because pushes are idempotent and revision-checked.

**Compatibility and dependency state**

Default configuration is unchanged and the plugin is opt-in. Existing
`SessionStore` test doubles are unaffected because every addition is
optional or store-internal. The live session and snapshot formats are not
changed. No new runtime dependency: the directory backend uses the standard
library; `boto3` arrives with the S3 follow-up as an optional extra.

### Implementation decisions and open questions

- Recommendation: archive as a marker object instead of moving data to an
  `archive/` prefix. A move needs per-object copy plus delete on S3 and can
  stop halfway; a marker is atomic and reversible. Affects persisted remote
  state, so confirm at approval.
- Recommendation: backend definitions in `config.json` (structured lists,
  placeholders for secrets); server settings hold only the live enable
  toggle. Confirm.
- Recommendation: sweep at worker start and on `sync_now` only, with no
  periodic timer in v1. Confirm.
- Recommendation: restore writes through the store rather than
  `save_session`, because `session_save_prepare` requires the session's agent
  to be configured on the target device.
- Recommendation: local CLI command family named `backup`. Confirm or rename.
- Recommendation: add a compact plugin-owned specification for the remote
  layout and sync, archive, and restore semantics under
  `plugins/session-backup-app/docs/development/specifications/` before
  implementation, following `plugins/cloud-agent-app`.
- Open: whether the existing application-lifecycle specification set requires
  an entry for `session_saved`; determine while updating documentation.
- Excluded pending decision: config-selectable session store.

### Documentation

- Update the lifecycle trigger tables in `plugins/docs/application-plugins.md`
  and `plugins/docs/actions.md` with `session_saved`, including gating and
  failure isolation.
- Document `get_session_store()`, context `session_store`,
  `list_assets`, and snapshot export/import in the owning core application
  docs (`core/python/docs/`), describing only delivered behavior.
- Plugin `README.md` and `docs/`: configuration, remote layout, sync and
  conflict semantics, archive on delete, restore table, limitations (no
  restore from archive, no pruning, backend-side encryption only), and that
  transcripts leave the machine only when configured.
- Application CLI docs: the `backup` commands.
- Follow `docs/development/documentation.md` before adding or moving any
  documentation structure.

### Task checklist

- [ ] Add the gated, failure-isolated `session_saved` lifecycle at the single
      write choke point, with focused tests and trigger-table documentation.
- [ ] Expose `session_store` in the generic context layer and add
      `AgentApplication.get_session_store()`, with tests.
- [ ] Add `FilesystemSessionAssetStore.list_assets` with tests.
- [ ] Add `FilesystemSessionStore.export_snapshot` / `import_snapshot`
      preserving snapshot IDs and timestamps, with round-trip tests.
- [ ] Create the `plugins/session-backup-app` project: descriptor, package,
      config schema, server-setting toggle, durable state file, `status`
      action, and tests.
- [ ] Implement the backend protocol and the directory backend against the
      remote layout, with tests.
- [ ] Implement the sync worker: trigger actions, managed-process lifecycle,
      per-backend debounce queues, push unit, conflict copies, bounded retry,
      start and on-demand sweep, resume from durable state; tests.
- [ ] Implement archive on delete with durable pending archive operations;
      tests.
- [ ] Implement restore for all, missing, and corrupted sessions with
      snapshots and assets per the restore table; tests for each row and for
      asset and snapshot preservation.
- [ ] Add UI elements, notifications, and the HTTP application-action test.
- [ ] Add the one-shot CLI `backup` commands with tests.
- [ ] Write the plugin-owned specification and user/developer documentation.
- [ ] Run focused, package, and regression verification; update requirement
      evidence.

### Requirement verification

- SB-001, SB-004, SB-007: integration test with two real `AgentApplication`
  instances over separate session roots and a directory backend. Backup all
  from the first, restore all into the empty root of the second, then assert
  every session loads via `load_session_record`, snapshot IDs match, and every
  asset loads with the original `sha256`.
- SB-002: fake-provider request through `send_request` producing several
  checkpoints, with a controlled clock; assert exactly one push per backend
  after the debounce and that the pushed session equals the final local state.
- SB-003: delete a synced session and an unsynced session; assert both
  remote copies remain with `archived.json`, restore ignores them, and the
  unsynced case is uploaded from the captured payload.
- SB-005, SB-006: remove selected local files and restore by ID with
  existing sessions untouched; corrupt a file and assert refusal without
  overwrite and successful replacement with it.
- SB-008: configure two directory backends and assert independent state,
  transfer, and status.
- SB-009: seed a remote `meta.json` with a foreign revision and assert a
  conflict copy is written and the remote copy is unchanged.
- SB-010: CLI tests for `backup sync`, `backup status`, and
  `backup restore` through the production headless runtime.
- SB-011: framework tests for lifecycle gating, failure isolation, context
  presence, asset listing, and snapshot round trip.
- SB-013: trigger handler tests asserting no backend calls occur during
  save or request execution.
- SB-014: close the application with pending work, construct a new
  application over the same roots and backend, and assert the pending work
  completes and the old worker performs no late writes.
- SB-015: configuration test asserting secrets are read only from resolved
  placeholders or the environment and never written to server settings.
- SB-016: HTTP application-action route test through the production FastAPI
  application for backup, status, and restore.
- SB-017: documentation review of the listed pages.

### Additional implementation verification

- Run `pytest core/python/tests -q` and `pytest application/python/tests -q`.
- Run `pytest plugins/session-backup-app/tests -q`.
- Run the application non-API integration slice if any new test carries the
  `integration` marker.
- Run `ruff check`, `black`, and targeted `pyright` on changed modules.
- Inspect the final diff for unintended changes to default configuration,
  live session or snapshot formats, or client packages.
