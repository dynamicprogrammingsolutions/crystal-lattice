# Isolate test environments across the repository

Prevent one test's imports, configuration or process state from changing what
another test observes. The first delivery fixes the application CI failure.
The remaining work covers other suites and prevention in one handoff.

## Requirements checklist

- [ ] **R1 — Application CI.** Claude profile tests and other affected application
  tests collect independently and run in either order with only core and the
  application installed. Preserve fast coverage, real plugin behavior and the
  existing opt-in gates for external tests. Collection must leave plugin sources,
  plugin modules and logging settings alone.
- [ ] **R2 — Python isolation.** Remove accidental import and environment changes
  in the remaining Python suites. Preserve deliberate suite setup. Test-local
  changes must restore prior values, including absence, on failure and success.
- [ ] **R3 — Other runtimes.** Isolate equivalent leaks in shared frontend and
  Elixir tests, including deployment flags, credential-related state and
  fake-service switches. Keep existing opt-in and safety gates intact.
- [ ] **R4 — Prevention.** Document the isolation convention and automatically
  detect new prohibited collection-time mutations without requiring plugin
  installations in normal core or application CI.

## Scope and approval

The user authorized the narrow application cleanup, now complete. The remaining
repository-wide execution awaits approval. Keep the existing CI install of
`core/python[dev]` and `application/python[dev]`. Do not change runtime plugin
loading, weaken assertions, or move deterministic tests behind integration
markers to avoid fixing imports.

## Ground facts and references

At `8eee87034` a clean Python 3.11 application run failed while collecting
`test_claude_instruction_profiles.py`. Collecting the Claude compaction and
system-message helper modules first concealed the missing `feature_system_message`
import, then the Bash test failed importing `tool_compat_shared`. The Crystal
Lattice access tests also failed alone on a dotted system-message plugin import.
Collecting the fast application suite exposed Claude, Kimi, System Message and
OpenAI Responses source paths and set `LOG_LEVEL` even with integration tests
deselected. Pytest imports modules before applying marker selection.

A static review of 815 tracked Python test and support files found 110 test
modules with top-level `sys.path` edits, 30 calling `load_dotenv` at import,
and one setting an environment variable directly. These are overlapping
candidates. Many paths repeat a suite bootstrap or are conditional. Review
teardown before classifying a site as a leak. Reproduce the inventory with
Python AST traversal of tracked tests and support files, separating module
and class bodies from functions and `conftest.py`. Exclude archives, generated
outputs and copied evaluation scenarios. Also inspect import-time helper calls.

- `test/repo_test_env.py` and suite `conftest.py` files implement intentional
  repository `.env` loading. `test/runtime_env_reset.py` resets application
  overlays only. `test/plugin_provision.py` supports temporary installations.
- Review `plugins/claude-tools/tests`, the OpenRouter and OpenRouter Responses
  test suites, and `plugins/openai_responses/tests/conftest.py` first. The last
  can install a plugin at collection. Preserve embedded-bundle selection.
- `core/python/examples/tests/test_example5_basic_ollama.py` through example 9
  set host and model defaults. Examples 12 and 13 remove a path only on the
  normal return path. Check reload and plugin-manager tests for intentional
  module eviction and cleanup. Audit shared application/server globals and
  temporary import paths left by the production loader in test processes.
- `packages/frontend-sdk/src/integration/harness.ts` assigns `process.env`
  during dotenv lookup and AWS setup, including `ALLOW_AWS_DEPLOY` and a control
  token. `cloud-orchestrator/test/cloud_orchestrator/{router,registry}_test.exs`
  delete `CLOUD_ORCHESTRATOR_FAKE_MANAGED_SSH` even if it had a prior value.
  Review bridge tests and frontend global replacements for proper teardown.

## Execution plan
Status: Draft

The application fix is an independently authorized first delivery. Later
stages can reuse its targeted import isolation. Keep local changes with the
suite that owns them. Shared test support owns reusable isolation primitives.
Suite bootstrap should be minimal, explicit and independent of file order.

### Implementation decisions and open questions

Scope import changes to requested package trees, including submodules and
pre-existing cache entries. Use fixture cleanup or context managers for both
normal and exceptional exits. Avoid resetting the entire interpreter or
process environment. Pass child-only variables in the child's environment.
Review intentional shared setup before choosing precise enforcement rules.
Start with direct, high-confidence mutations and explicit documented exceptions.

### Documentation

Update existing testing guidance for contributors where it describes test
setup, plugin provisioning and verification. Explain suite versus test scope,
restoration of previous values and when process isolation is warranted.
Consult package guidance and the repository documentation conventions before
changing maintained guidance or its checks.

### Task checklist

- [x] **Stage 1, authorized.** Fix the application profile failure and isolate
  direct plugin imports, the context-recording fixture and Ollama collection
  side effects. Run clean-environment collection, individual and reversed
  cases, restoration checks and the application CI command.
- [ ] **Stage 2.** Classify remaining Python candidates, migrate redundant
  paths and environment writes, and verify individual suites independently.
- [ ] **Stage 3.** Correct remaining cross-runtime leaks in their owning
  harnesses, verify cleanup on failure, document the convention and integrate
  the focused prevention check into existing verification.

### Requirement verification

- **R1.** In a clean environment install `python -m pip install -e 'core/python[dev]' -e 'application/python[dev]'`.
  Run `pytest application/python/tests -q -m 'not integration and not docker'`.
  Also run the Claude profiles and access tests alone, then reorder the
  adjacent modules. Compare relevant paths, module identities and `LOG_LEVEL`
  before and after collection and fixture teardown. No hosted calls required.
- **R2.** For migrated suites run affected tests independently and in both
  orders. Seed existing and absent values and include an exception path.
  Exercise shared helpers through production consumers and verify real plugin
  loader tests still cover loading and packaging.
- **R3.** Check environment values and child-process options through the actual
  harnesses with absent and sentinel values, including failed setup and teardown.
  Use local tests for the environment boundary. No AWS deployment or production
  access is part of this task.
- **R4.** Run the new check over maintained suites with positive and negative
  examples. Include module/class bodies, scoped cleanup and intentional
  bootstrap. Confirm normal CI dependency lists remain unchanged.

## Implementation Notes

### Stage 1 — Application isolation

Completed December 14, 2026. `application/python/tests/fixtures/plugin_sources.py`
provides opt-in, function-scoped checkout imports. `plugin_sources` restores
prior modules and submodules even after an exception. `isolated_plugin_installs`
wraps the real pip-target activation and restores only affected package trees
and the search path. It depends on the installer's private activation and module
discovery methods. Recheck `test_plugin_source_isolation.py` if they change.
No runtime code, suite-wide fixture, dependency list or workflow changed.

The Claude profile and access tests now declare their own source needs.
Claude and Kimi compaction import constants after loading the real configured
plugins. Six Codex credential modules share a function-scoped fixture for
live round trips. SDK provisioning remains confined to an opt-in temporary
target when the SDK is missing. The context recorder has one class per test.
The Ollama terminal tests use `tmp_path` and scoped environment changes.

Clean execution exposed two other dependencies on test order. The headless
instruction fixture now registers the same qualified provider module it imports,
including for CLI subprocesses. In tests loading the default configuration or
ChatGPT auth, plugin dependency activation displaced the host's AnyIO modules.
Starlette then failed to catch the second copy's `EndOfStream` exception.
The targeted activation fixture fixes this while still running the installer.
The server configuration test resolves its assets beside the shipped config.

Verification in a fresh local Python 3.11 environment with only the CI package
installs and no inherited `PYTHONPATH` produced these results.

- Both profile tests passed individually as a file and after collecting the
  Claude helper and compaction modules first. All 16 access tests passed alone.
- Full application collection introduced no plugin paths, plugin imports or
  environment changes. A separate 30-test run checked path equality, selected
  module identities and a preset `LOG_LEVEL` after each test. The regression
  cases cover exception cleanup and restoration of a displaced dependency.
- The normal CI application command passed with 839 tests, one Windows-only
  skip, 161 deselected and 14 warnings. Four local CLI and SDK inspection
  integrations passed. Hosted inference, saved-login calls and Ollama runs
  were not performed. All 12 saved-login cases collected successfully.
- Focused Pyright passed for both new Python files. Ruff reported no new
  findings. Three duplicate tests and one unused variable in
  `test_agent_terminal_app_server.py` predate this change.

Stages 2 and 3 remain open. Other collection-time repository and script paths,
remaining server globals, and other package suites still need review.
