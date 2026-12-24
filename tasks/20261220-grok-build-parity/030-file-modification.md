# File modification and notebook editing

Provide `StrReplace`, `Write`, `Delete` and `EditNotebook` for approved workspace changes.

## Requirements checklist

- [ ] File changes follow the selected client’s creation, overwrite, replacement, deletion and notebook cell semantics, including the resulting content and model-visible success or failure.
- [ ] Changes respect the host’s workspace and approval boundaries.

Parent Task: tasks/20261220-grok-build-parity/000-main.md

Depends On: tasks/20261220-grok-build-parity/010-agent-and-plugin-foundation.md

## Evidence and open points

`edit-results-chat.json` records replacement, readback, an unsuccessful repeat and file creation. `StrReplace` expects an exact unique match unless `replace_all` is set. `Write` takes `contents` and can overwrite an existing file. `EditNotebook` identifies the notebook and cell and distinguishes insertion from replacement.

The unified system message instructs the model to read before editing. A permitted first-call replacement succeeded in both tested clients. This evidence supports implementing modification independently of the read tool. Confirm notebook and deletion results directly, since the capture covered their schemas only.
