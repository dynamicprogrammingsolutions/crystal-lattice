# Session backup, sync, and restore

Keep local sessions (with their snapshots and assets) backed up to one or more
external stores, keep the backups current during normal work, and restore
them locally. The local session store remains the working copy; an opt-in
application plugin owns all remote transfer. The first version ships a
directory backend and the minimal framework prerequisites; later tasks in
this directory add enhancements such as an S3 backend.

## Subtasks

- [ ] `tasks/20261128-session-backup-sync/010-session-backup-v1.md`

Follow-up tasks will be added here as sibling subtask files. Anticipated, not
planned or approved: S3-compatible backend, restore from archive,
config-selectable session store (currently undecided), remote-only session
hydration into the session list, retention/pruning, client-side encryption.
