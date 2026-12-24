# CLI updates and user configuration migration

Provide a CLI command to update Crystal Lattice and a way to migrate
release-provided configuration and support files while respecting user changes.
Assess how the existing plugin command mechanism can support migration.

## Requirements checklist

- [ ] **UPM-001 — CLI update:** Users can update their installed Crystal Lattice
  CLI to a newer release through a CLI command.
- [ ] **UPM-002 — Migration baseline:** Migration identifies the version whose
  defaults underlie the user's configuration and files and can obtain the
  original defaults from that release's public Git commit or a previously
  downloaded CLI.
- [ ] **UPM-003 — Default migration:** Migration updates release-provided files
  and named configuration entries, including mixins, providers, and agents,
  that the user has not changed. Customized content is retained unless covered
  by an explicit migration policy.
- [ ] **UPM-004 — Version-specific policies:** A migration configuration
  specific to a version can identify commonly customized keys or entries to
  disregard when detecting user changes and explicitly determine whether their
  values are migrated or overwritten.
- [x] **UPM-005 — Plugin command assessment:** Establish how plugins contribute
  CLI commands and assess whether migration can use that mechanism. Evidence:
  the inspected protocol, application command aggregation, CLI dispatch, and
  production `validate-cloud` binding described below.

Requirements trace to the user's original update/migration request and request
to investigate plugin-defined CLI commands. Command spelling, installation
coverage, policy semantics, and implementation ownership have not been approved.

## Open requirement questions

- Which installation forms must the first update delivery cover: managed
  bundled-Python installations, manually extracted archives, source
  installations, and/or optimized PyInstaller bundles?
- Does "user configuration and files" include data beyond the copied default
  configuration and its support assets? Existing sessions, authentication
  state, credentials, logs, and plugin caches are separate mutable state;
  migrating their formats was not explicitly requested.
- Which initial commonly customized keys or whole entries need migration
  policies, and what outcome is required for each? The request mentions agents
  but does not specify agent IDs, nested keys, or preserve/overwrite choices.

## Handoff status

- Authorized work in this turn: create a new worktree from `main` and create
  this task there.
- Worktree:
  `/Users/ferenci84/Dev/Mine/ai-agent-platform-worktrees/20261006-cli-update-and-config-migration`.
- Branch: `task/20261006-cli-update-and-config-migration`.
- Starting local `main` commit:
  `ccda59f42c9c436f8dd97e217eb5e96473d27fdc`.
- One task file covers the requested capability. No subtasks or task relations
  were requested.
- An execution proposal was presented in the conversation before task creation.
  It remains unapproved.
- **Handoff choice pending:** whether to retain that proposal as a separate
  Draft execution plan or retain only requirements, findings, supporting
  details, and requirement questions. Until the user answers, this file does
  not include an execution plan.
- Implementation has not started. Creating this task does not authorize
  implementation, release publication, deployment, or a commit.

## Findings and supporting details

These are inspected facts and constraints, not additional requirements or an
approved implementation design.

### Distribution and installation

- `application/python/pyproject.toml` declares `crystal-lattice-cli` version
  `0.2.1`. The console entry point is
  `agent_terminal_app.__main__:main`.
- The general released distribution is a bundled-Python runtime. Optimized
  PyInstaller bundles are separate, configuration-specific artifacts with
  different dynamic-plugin restrictions.
- Public installers are
  `application/python/scripts/install.sh` and
  `application/python/scripts/install.ps1`. They obtain a target-specific
  archive from the download domain or an explicit local archive.
- The public download base is
  `https://download.crystallattice.dev/crystal-lattice-cli`; `latest.txt`
  identifies the current release tag.
- Runtime directories are versioned below the install root. The default
  install root is `~/.local/opt/crystal-lattice-cli`. A forwarding command
  selects the runtime. Installing a different release does not remove the
  previous release directory; reinstalling the same target replaces it.
- The scripts currently replace the target runtime and write the forwarding
  command before performing their `--help` and `--runtime-layout-json`
  verification.
- `scripts/build_crystal_lattice_python_runtime_package.py::write_manifest`
  writes `runtime-package.json` with version, layout, platform, architecture,
  and runtime capabilities. It currently records neither the source commit
  nor a defaults fingerprint.
- `application/python/agent_terminal_app/runtime_layout.py` describes source,
  bundled-Python, and optimized layouts and exposes their default-template
  locations. Maintenance scripts under `application/python/scripts/` are not
  copied wholesale into bundled runtime application trees.

### Configuration baseline and copied files

- `application/python/agent_terminal_app/__main__.py::_ensure_default_config`
  creates a missing config from the active runtime's `default_config/config.json`
  and copies its support assets beside the user config.
- Existing top-level support destinations are skipped during creation. A
  directory's presence alone therefore does not establish which defaults its
  individual files contain.
- Copying excludes `auth`, `.plugin_cache`, `__pycache__`, bytecode, and log
  files. Packaging has additional sanitization rules in
  `scripts/build_plugin_packaging_support.py::copytree_sanitized`.
- Config creation does not record the release or commit that supplied it.
  Replacing a runtime does not update an existing user config.
- Configuration is selected through explicit `--config`, `--config-local`,
  or local/home search. Multiple configurations may originate from different
  releases while using the same installed CLI.
- Raw JSON contains placeholders, mixin references, include directives, and
  merge policies. Resolved configuration expands or consumes those controls,
  so it does not faithfully represent the user's source document.
- Named mixins, providers, and agents are mappings keyed by stable IDs.
  Included pricing files, prompt templates, helper scripts, and cloud profile
  scripts are examples of copied support assets.
- At this worktree's starting `main` commit, `default_config/config.json`
  matches the `crystal-lattice-cli-v0.2.1` tag byte-for-byte. The original
  research took place on `develop`, where defaults had changed while the
  package version still read `0.2.1`. A package version alone consequently
  does not identify arbitrary source-build defaults.
- Local tag evidence available during research:
  - `crystal-lattice-cli-v0.1.5`:
    `92f629fb29c383b9d1752674a55b7e1ec88555da`.
  - `crystal-lattice-cli-v0.2.0`:
    `b324c66d742ea557d90e8e6174d863484dd8e9fc`.
  - `crystal-lattice-cli-v0.2.1`:
    `dd72dd4ec86c888f9105ba085fb6e580904134ef`.
- The user explicitly permits assuming release commits will be public.
  Public accessibility of historical commits was not checked over the network.

### Plugin-defined CLI commands

- `core/python/agent_app/app_plugins.py::ApplicationPlugin.get_commands(state)`
  returns command definitions that bind frontend commands to existing
  application actions.
- `ApplicationPluginWrapper.get_commands()` handles optional implementations;
  `AgentApplication.get_application_commands()` aggregates commands and
  attaches their contributing plugin IDs.
- A command definition supplies a `name`, `action_id`, and argument bindings.
  `application/python/agent_terminal_app/__main__.py` uses the action's input
  definitions to parse flags and then calls `execute_application_action`.
- The production example is
  `plugins/cloud-agent-app/src/cloud_agent_app/cloud_agent_app_plugin.py`:
  command `validate-cloud` binds to action `cloud.validate_cloud`.
- Current contributed-command dispatch constructs the normal application from
  the selected user config before discovering commands. This resolves config,
  loads configured plugins, and encounters fatal configuration validation.
  The command is therefore unavailable when the relevant plugin is absent or
  the old config prevents application construction.
- **Assessment:** The existing command/action mechanism can express migration
  commands. Using it solely through normal user-config discovery leaves an
  availability constraint for old or invalid configurations. Implementation
  ownership and how to handle that constraint remain design choices.

### Prior verification evidence

Before creating the worktree, these existing tests passed in the original
`develop` checkout:

```bash
.venv/bin/python -m pytest \
  core/python/tests/test_application_layer_app_plugins_basic.py::test_get_application_actions_and_ui_schema_attach_plugin_id \
  application/python/tests/test_cli_environment_isolation.py::test_parse_contributed_command_uses_action_input_contract \
  -q
```

Result: two tests passed. They exercise plugin command metadata aggregation and
argument parsing from application-action inputs. They do not prove an updater,
migration behavior, an installed-command maintenance flow, or this worktree's
runtime behavior. No dependencies were installed and no implementation tests
were run while creating this handoff.

## Relevant references

- `application/python/README.md`
- `application/python/docs/index.md`
- `application/python/docs/installation-macos-linux.md`
- `application/python/docs/installation-windows.md`
- `application/python/docs/development/cli-distribution.md`
- `application/python/docs/development/specifications/cli-distribution/index.md`
- `application/python/docs/configuration.md`
- `application/python/docs/configuration-mixins.md`
- `application/python/docs/configuration-includes.md`
- `plugins/docs/application-plugins.md`
- `plugins/cloud-agent-app/README.md`
- `.github/workflows/release-crystal-lattice-cli.yml`
- `deploy/aws-cli-downloads/publish-assets.sh`