# Standard scripts: one shape for install, build and test

Status: Draft plan, not approved for execution.

The repository root has 189 npm scripts in a dozen shapes: `build:cli:archive`,
`install:cli:dev`, `test:cli:archive`, `test:api:openrouter`,
`test:ios:home-connections` beside `manage:build`, `manage:test`,
`desktop:macos:build`. A person or an agent cannot tell from a name what a
command does, what it costs or how long it takes, and has to read the script
to find out. The user asked (2026-12-30) that the local build, the local
installation and the tests — quick, slow integration, and the ones that use
resources that cost money — have standard-looking scripts that are easily
recognized and found, and are documented; the standard belongs in the release
specification beside REL-023 (the release commands already have a shape).

Decisions taken in the conversation before planning (the user, 2026-12-30):

- The shape is product first, `<product>:<stage>[:<level>[:<qualifier>]]`.
- No aliases for the old names; nothing may refer to an old name afterwards
  — an action, an integration test, a build script, or anything else.
- The `core` and `application` names change to the shape as well.
- The first-party plugins' tests leave the root `package.json` (the user,
  2026-12-30, later the same day): "it's just noise" there now. Each plugin's
  tests are run from its own directory, as `AGENTS.md` already says. Later,
  suites of several plugins that are started from the root and run routinely
  can be added — a possible later requirement, not this task's.
- A task of its own (the version work of the same conversation stays with
  `tasks/20261224-release-builds-by-commit.md`).

## Requirements checklist

- [ ] STS-001 Every root npm script that installs, builds, tests or releases a
  product is named `<product>:<stage>`: `install`, `build`, `test`,
  `release:<verb>`. No root script begins with a stage (`test:`, `build:`,
  `install:`). The product name is the same as the product's name in its
  release scripts (REL-024). The first-party plugins are not products of the
  root surface (STS-008).
- [ ] STS-002 Tests come in three levels a name states: `<product>:test` is
  quick — offline, no credentials, free; `<product>:test:integration[:…]` is
  slow or needs local services, simulators, containers, a machine or the
  network fence; `<product>:test:paid[:…]` uses hosted providers or paid
  resources and never runs in a default run. A product exposes a level only
  when it has such tests. A slice of a level is a further qualifier.
- [ ] STS-003 The old names are gone, with no aliases, and nothing refers to
  them: workflows, actions, scripts, tests, `.vscode/tasks.json`, the root
  `package.json`, and every current guidance document. Records under `tasks/`
  are history and are not rewritten.
- [ ] STS-004 One page of the repository's development docs is the index of
  the standard: the shape, the levels with their cost and their gate, and a
  row per product and stage — the command, what it does, what it needs, how
  long it takes, what it costs. The development index, the root README and
  `AGENTS.md` link to it and name the commands as the root names them.
- [ ] STS-005 A repository-level test guards the standard: the shape of every
  root script; every stage the page lists exists and every install, build,
  test and release script is listed; every VS Code npm task names a root
  script; every `npm run` inside a root script names one; no live file and no
  current guidance document names a retired script. Public CI runs it.
- [ ] STS-006 The portable release specification states the standard (REL-023
  extended, new requirements beside it); the tool's and Manage's applications
  of the specification say how each applies to them.
- [ ] STS-007 A VS Code task wraps each standard command of a product that
  had one before (REL-023's rule, kept), and `.vscode/tasks.json` is updated
  with the names.
- [ ] STS-008 The first-party plugins' test scripts are removed from the root
  `package.json` without replacement (the twelve of the inventory), and
  nothing refers to them: the page says how a plugin's tests are run — from
  its own directory, with the command its README names — and the root README
  says the same where it named a script.

Not requirements, boundaries of this task: the scripts' commands do not
change (a rename moves a command, it does not alter it); package-local
scripts (`mobile/…/package.json` and the other workspaces) keep their names —
the root is the standard surface and the page says where a product's own
scripts live; a root `npm test` that runs every product's quick tests is not
added (D-80-5).

## Facts found while planning

- **The inventory** (`package.json` at the root, 189 scripts): 39 `test:*`,
  7 `install:*`, 3 `build:*` are stage first; the rest are product first
  (`cli:`, `manage:`, `desktop:`, `mobile:`, `ui:`, `web:`, `electron:`,
  `vscode:`, `bridge:`, `deploy:`, `ssh:`, `docs:`, `site:`, `roadmap:`,
  `server*`) or repository-wide (`lint`, `lint:fix`, `format`, `typecheck`,
  `server`). The release verbs already follow REL-023 for `cli` and `manage`;
  the desktop's and the mobile's release scripts carry their platform in the
  middle (`desktop:macos:release:build`, `mobile:ios:release:verify`).
- **Who refers to root names** (tracked files, `npm run <name>` or a VS Code
  `npm` task): workflows — `build-crystal-lattice-cli.yml` (`install:venv`,
  `test:cli:agent-access`, `cli:release:build`),
  `build-crystal-lattice-manage.yml` (`manage:release:build`),
  `deploy-static-sites.yml` (`web:build`); live code —
  `application/python/tests/test_cli_download_release_scripts.py` (the five
  `test:cli:*` scripts and `install:venv`), `scripts/repo_run.py`
  (`install:venv`, in a hint), `application/python/agent_terminal_app/webapp.py`
  and `scripts/web-bundle.mjs` (`web:bundle`, `web:bundle:check`, in hints),
  `bridge-elixir/deploy/remote-docker/deploy.sh` (`deploy:bridge`,
  `deploy:authentik`), `mobile/crystal-lattice-control-rn/scripts/install_ios_device.js`
  (`mobile:ios-device:build`), `vscode/crystal-lattice-vscode/test/e2e/vscode.e2e.test.ts`
  (`vscode:package`), `deploy/aws-static-sites/sync-app.sh` (`web:build`);
  `.vscode/tasks.json` — 51 tasks of type `npm`, 47 distinct root names,
  among them `test:core:unit`, `test:application:unit`, `install:cli:archive`,
  `install:cli:dev`, `desktop:macos:*`, `mobile:ios:*`; current guidance —
  39 Markdown files name 104 root names (root `AGENTS.md`, `README.md`,
  `CONTRIBUTING.md`, the application's README and development docs, the CLI
  distribution and release specifications, `deploy/aws-cli-downloads/README.md`,
  the bridge's deployment docs, the mobile's development docs, the frontend
  UI's README, `AGENTS.md` and specification, the web shell's README and
  `AGENTS.md`, the VS Code shell's README, `docs/development/releases.md`);
  records — 23 files under `tasks/` name 34 root names (left alone).
  `maintainer/docs` names no root script (its `npm run` references are
  package-local).
- **What the test scripts need**: `test:cli:agent-access` is gated by
  `RUN_CRYSTAL_LATTICE_OPENROUTER_ACCESS_E2E` and needs `OPENROUTER_API_KEY`
  (a real model-mediated run: paid). The other four `test:cli:*` smoke tests
  build or install the tool and run it (minutes, the installers fetch from the
  download domain: integration). `test:ollama` needs a local Ollama.
  `test:api:*` are the hosted suites (`-m "integration and api …"`: paid).
  `test:ios:embedded-providers:bundle:api`, `…detox:api` and
  `…detox:chatgpt` run hosted models in simulators (paid); the other
  `test:ios:*` run simulators or Detox (integration). `electron:test:e2e` and
  `vscode:test:e2e` launch the real application and a real server
  (integration). `desktop:test:macos-ui*` drive the native UI (integration).
- `test:core` and `test:core:unit` differ only in the explicit
  `-m "not integration"` (the package's `addopts` already excludes
  integration); `test:application` and `test:application:unit` likewise
  (`addopts` excludes `integration`, `docker`, `plugin_install`). The VS Code
  tasks use the `unit` forms.
- **Where repository-level tests run**: `test/` (shared test support and
  cross-cutting tests); `public-ci.yml` runs
  `pytest test/test_deployment_commands.py bridge-elixir/deploy/tests/test_remote_compose.py -q`
  on a push to `main`, after installing the core and the application with
  their dev extras. `public-ci.yml`'s test steps call pytest directly, not
  through npm scripts.
- The release specification (`docs/development/specifications/release/`)
  already has REL-023 (the release scripts' names; a VS Code task wraps
  each), REL-024 (the product's name is the same everywhere), REL-025 (a
  product's command lives in its package), REL-031 (one release page for all
  products), REL-032 (pages name the commands as the root names them).

## Execution plan

Status: Draft

### Design

**The standard.** A root script is `<product>:<stage>[:<level>[:<qualifier>]]`.
For the four stages this task standardizes the second segment is fixed:

| stage | meaning | cost |
| --- | --- | --- |
| `install` | installs the product for development from the checkout | free |
| `build` | builds the product's local forms | free, minutes |
| `test` | quick: offline, no credentials, the default | free |
| `test:integration` | slow: local services, simulators, containers, a machine, the network fence | free, minutes to an hour |
| `test:paid` | hosted providers and paid resources; gated by the script itself, never in a default run | money |
| `release:version`, `release:build-number`, `release:plan`, `release:build`, `release:publish`, `release:current`, `release:verify` (and a product's further release verbs) | the release, REL-023 | — |

Other stages a product already has (`start`, `dev`, `lint`, `tsc`, `format`,
`package`, `pod-install`, `bundle`, platform runs) keep their names: they
are product first already, and this task does not widen their vocabulary.
Repository-wide commands stay bare: `lint`, `lint:fix`, `format`, `typecheck`,
`server`, `server:*`. The repository's own installation is `repo:install`
(all packages) and `repo:install:venv` (the environment alone).

**Products and their names** (the same word as the product's release
scripts, REL-024): `core`, `application`, `cli`, `examples`,
`frontend-sdk`, `frontend-sdk-react`, `frontend-rn-components`,
`reviewer-proxy`, `mobile`, `desktop`, `manage`, `ui`, `web`, `electron`,
`vscode`, `bridge`, `cloud`, `site`, `docs`, `roadmap`, `repo`. The
first-party plugins are not among them: their tests are run from their own
directories (D-80-7).

**The mapping.** Nothing changes in a command; a name moves — or, for the
plugins' tests, a script leaves.

*Quick tests*

| old | new |
| --- | --- |
| `test:core`, `test:core:unit` | `core:test` (the explicit `-m "not integration"`; D-80-4) |
| `test:application`, `test:application:unit` | `application:test` (the unit form's explicit marker expression; D-80-4) |
| `test:examples` | `examples:test` |
| `test:frontend-sdk` | `frontend-sdk:test` |
| `test:frontend-sdk-react` | `frontend-sdk-react:test` |
| `test:frontend-rn-components` | `frontend-rn-components:test` |
| `test:reviewer-proxy` | `reviewer-proxy:test` |

*Integration tests*

| old | new |
| --- | --- |
| `test:core:integration` | `core:test:integration` |
| `test:ollama` | `core:test:integration:ollama` |
| `test:application:integration` | `application:test:integration` |
| `test:application:plugin-install` | `application:test:integration:plugin-install` |
| `test:cli:source-install` | `cli:test:integration:source-install` |
| `test:cli:archive` | `cli:test:integration:archive` |
| `test:cli:default-install` | `cli:test:integration:default-install` |
| `test:cli:powershell-install` | `cli:test:integration:powershell-install` |
| `test:ios:embedded-runtime:bundle` | `mobile:test:integration:embedded-runtime` |
| `test:ios:embedded-providers:bundle` | `mobile:test:integration:embedded-providers` |
| `test:ios:local-provider-settings` | `mobile:test:integration:local-provider-settings` |
| `test:ios:home-connections` | `mobile:test:integration:home-connections` |
| `electron:test:e2e` | `electron:test:integration` |
| `vscode:test:e2e` | `vscode:test:integration` |
| `desktop:test:macos-ui` | `desktop:test:integration:macos-ui` |
| `desktop:test:macos-ui:session-filters` | `desktop:test:integration:macos-ui:session-filters` |

*Paid tests*

| old | new |
| --- | --- |
| `test:api:examples` | `examples:test:paid` |
| `test:api:application` | `application:test:paid` |
| `test:cli:agent-access` | `cli:test:paid:agent-access` |
| `test:ios:embedded-providers:bundle:api` | `mobile:test:paid:embedded-providers` |
| `test:ios:embedded-providers:detox:api` | `mobile:test:paid:detox` |
| `test:ios:embedded-providers:detox:chatgpt` | `mobile:test:paid:detox:chatgpt` |

*The plugins' tests — removed, not renamed* (D-80-7; each is run from the
plugin's directory, as `AGENTS.md` and the plugin's README say, for example
`pytest plugins/openrouter/tests -q`; the page lists the directories)

| removed | what it ran |
| --- | --- |
| `test:plugins:openrouter` | `pytest plugins/openrouter/tests -q` |
| `test:plugins:openai-responses` | `pytest plugins/openai_responses/tests -q` |
| `test:plugins:openai-responses:integration` | `pytest plugins/openai_responses/tests -m "integration and not api and not slow_integration"` |
| `test:plugins:reference` | `pytest plugins/reference-openai-compatible-provider/tests -q` |
| `test:plugins:kimi` | `pytest plugins/kimi-tools/tests -q` |
| `test:plugins:claude` | `pytest plugins/claude-tools/tests -q` |
| `test:plugins:web-fetch-shared` | `pytest plugins/web-fetch-shared/tests -q` |
| `test:plugins:tool-compat-shared` | `pytest plugins/tool-compat-shared/tests -q` |
| `test:api:openrouter` | `pytest plugins/openrouter/tests -m "integration and api and not slow_integration and openrouter"` |
| `test:api:openai` | `pytest plugins/openai_responses/tests -m "integration and api and not slow_integration and openai"` |
| `test:api:fireworks` | `pytest plugins/reference-openai-compatible-provider/tests -m "integration and api and not slow_integration and fireworks"` |
| `test:api:zai` | `pytest plugins/reference-openai-compatible-provider/tests -m "integration and api and not slow_integration and zai"` |

*Build and installation*

| old | new |
| --- | --- |
| `build:cli:archive` | `cli:build` |
| `build:cli:optimized` | `cli:build:optimized` |
| `build:ios:embedded-providers:bundle` | `mobile:build:embedded-providers` |
| `desktop:macos:build` | `desktop:build` |
| `install:venv` | `repo:install:venv` |
| `install:all` | `repo:install` |
| `install:core` | `core:install` |
| `install:app` | `application:install` |
| `install:plugins` | `plugins:install` |
| `install:cli:dev` | `cli:install` |
| `install:cli:archive` | `cli:install:archive` |

*Release — the platform leaves the middle* (the desktop releases on macOS,
the mobile application on iOS; the qualifiers stay where a product has more
than one platform)

| old | new |
| --- | --- |
| `desktop:macos:release:verify` | `desktop:release:verify` |
| `desktop:macos:release:build` | `desktop:release:build` |
| `desktop:macos:release:candidate:start` | `desktop:release:candidate:start` |
| `desktop:macos:release:publish:start` | `desktop:release:publish:start` |
| `desktop:macos:release:watch` | `desktop:release:watch` |
| `mobile:ios:version:bump-patch` | `mobile:release:version` |
| `mobile:ios:release:verify` | `mobile:release:verify` |
| `mobile:ios:release:build` | `mobile:release:build` |
| `mobile:ios:release:testflight` | `mobile:release:testflight` |
| `mobile:ios:testflight:build:start` | `mobile:release:testflight:build:start` |
| `mobile:ios:testflight:start` | `mobile:release:testflight:start` |
| `mobile:ios:testflight:watch` | `mobile:release:watch` |

*Unchanged*: `cli:release:*`, `manage:*`, `desktop:release:version`,
`desktop:install`, `desktop:pod-install`, `desktop:start*`, `desktop:macos`,
`desktop:ios`, `desktop:android`, `desktop:test`, `desktop:lint`,
`mobile:install`, `mobile:pod-install`, `mobile:start`, `mobile:ios`,
`mobile:ios-device*`, `mobile:android`, `mobile:test`,
`mobile:test:integration`, `mobile:tsc`, `mobile:lint`, `ui:*`, `web:*`,
`electron:*` but `test:e2e`, `vscode:*` but `test:e2e`, `bridge:*`,
`deploy:*`, `ssh:*`, `docs:*`, `site:*`, `roadmap:*`, `server*`, `lint`,
`lint:fix`, `format`, `typecheck`.

**The guard** — `test/test_standard_scripts.py`, run by `public-ci.yml`
with the other repository-level tests:

1. *Shape.* No root name starts with `test:`, `build:` or `install:`. A
   root name is either on the short list of repository-wide names or
   `<product>:<stage>…` with `product` in the declared list. For a
   `<product>:test:…` name, the level is `integration` or `paid` when the
   third segment says so, quick otherwise; no other level word exists.
2. *The page.* `docs/development/commands.md` carries the table in a form
   the test reads (one Markdown table row per script: name, what, needs,
   duration, cost). Every install, build, test and release script of the root
   is a row, every row's name is a root script. The other root scripts may
   be rows; a row's name must still exist.
3. *References.* Every `.vscode/tasks.json` task of type `npm` names a root
   script. Every `npm run <name>` inside a root script names a root script.
   No tracked file outside `tasks/` names a retired script — a renamed one or
   one of the removed plugin scripts (the lists above, kept in the test as
   data) — in a `npm run <name>` or `"script": "<name>`.
4. The test names the retired list in its failure: the file, the line, the
   old name and what replaces it (the new name, or "run from the plugin's
   directory").

**Documentation.** A new page `docs/development/commands.md` — *Commands:
install, build, test, release* — is the index: the shape; the levels with
their cost and, for the paid ones, the gate each script requires; a row per
product and stage; where a product's own scripts live; a short section on the
plugins — their tests are run from their own directories, with the command
each README names (the directories listed); the VS Code tasks; and the
retired names with their replacements, for records and for other tasks'
plans that still say an old name. `docs/development/index.md` lists it under
Repository operations; the root `README.md` and `AGENTS.md` name the commands
as the root names them (AGENTS.md's Testing section is rewritten to the new
names; its plugin lines already name pytest directly). Every current guidance
document that names a retired script is updated (the 39 files of the
inventory; the guard keeps the count at zero).

**The specification.** `docs/development/specifications/release/requirements.md`:
REL-023 is extended to the four stages and the levels; REL-040 (the page as
the index, kept equal by a test), REL-041 (no stage-first names, nothing
refers to a retired one; a repository-level test guards it and CI runs it).
`index.md` gets the scope sentence and the sources. The tool's and Manage's
application pages get a line each for the new requirements.

### Implementation decisions and open questions

- D-80-1 The vocabulary and the product names as above (the mapping tables
  are the design; approving the plan approves them).
- D-80-2 Package-local script names are out of scope; the page says where a
  product's own scripts are and that the root names are the standard.
- D-80-3 `repo:` for the repository's own installation; `lint`, `format`,
  `typecheck`, `server*` stay bare (repository-wide commands that are not a
  product's).
- D-80-4 The two `unit` scripts are absorbed into the quick test of their
  product, which takes the explicit marker expression (one quick test per
  product; nothing is lost — the commands are equal).
- D-80-5 No root `npm test`: a product's quick test is run per product; a
  repository-wide quick test can be a later requirement.
- D-80-6 `tasks/` records are not rewritten; the page's retired-names list
  translates them.
- D-80-7 The first-party plugins' twelve test scripts leave the root without
  replacement (the user: "it's just noise"); a plugin's tests are run from
  its directory with its README's command; the page says so. Suites of
  several plugins started from the root and run routinely are a possible
  later requirement — recorded, not built.
- Q-80-1 (open, not blocking): should every paid script refuse to run
  without one uniform gate (today each has its own: a `RUN_…` variable, a
  pytest marker with keys from `.env`)? The page documents each script's
  gate; a uniform gate changes the suites and is a requirement of its own
  if wanted. *Recommendation:* leave it to a later task.

### Documentation

- New: `docs/development/commands.md` (the standard's index).
- Updated: `docs/development/index.md`, root `README.md`, `AGENTS.md`,
  `CONTRIBUTING.md` if it names a script; `docs/development/releases.md`
  (names); the release specification (`index.md`, `requirements.md`); the
  tool's and Manage's application pages of the release specification; every
  current guidance document the guard finds naming a retired script.
- Audience: people and agents working in the repository; the page is written
  for the reader who wants to know "which command do I run, what does it
  cost".

### Task checklist

- [ ] 1. Write the guard test with the retired list and the declared
  products; run it against the current tree and see it fail on the old
  names (the proof it detects them).
- [ ] 2. Rename in the root `package.json` by the mapping (a script does the
  rename and rewrites the root scripts' internal `npm run` references);
  remove the two absorbed `unit` scripts and the twelve plugins' scripts;
  set the explicit marker expressions for `core:test` and
  `application:test`.
- [ ] 3. Update `.vscode/tasks.json` (names; the two `unit` tasks point at
  the quick tests).
- [ ] 4. Update the live callers: `build-crystal-lattice-cli.yml`,
  `test_cli_download_release_scripts.py`, `scripts/repo_run.py`,
  `agent_terminal_app/webapp.py`, `scripts/web-bundle.mjs` where they name
  a retired script; check `deploy.sh`, `install_ios_device.js`,
  `vscode.e2e.test.ts`, `sync-app.sh`, the Manage build workflow and the
  static sites workflow against the mapping.
- [ ] 5. Write `docs/development/commands.md`; link it from the development
  index, the README and `AGENTS.md`; rewrite the guidance documents that
  name a retired script until the guard's document scan is clean.
- [ ] 6. Extend the release specification (REL-023, REL-040, REL-041,
  index) and the two application pages.
- [ ] 7. Add the guard to `public-ci.yml`'s repository-level test step.
- [ ] 8. Verify (below), commit in steps (rename and callers; docs; spec),
  push `main`, `develop` and the task branch, fast-forward the main checkout
  and the Manage worktree, watch `public-ci.yml` pass on `main`.
- [ ] 9. Completion notes; requirements checked with their evidence.

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| STS-001 | The guard's shape check; `npm run` of each renamed script resolves (npm's "missing script" exit code is the failure the guard's reference check would miss, so each renamed name is invoked once with `--help`-free quick scripts or a dry `npm run <name> --if-present` exit-code check) |
| STS-002 | The guard's level check (a `<product>:test:…` name carries `integration`/`paid` or is quick); the page's level column; one quick script per product run for real (the quick suite), one integration script run for real (`cli:test:integration:archive`), a paid script's gate read and recorded, not run |
| STS-003 | The guard's retired-names scan over every tracked file outside `tasks/`, and the VS Code and root-`package.json` reference checks; `git grep` for the retired list as the one-time proof |
| STS-004 | `docs/development/commands.md` exists with a row per install/build/test/release script (the guard's page check); links present in the development index, the README, `AGENTS.md` |
| STS-005 | `pytest test/test_standard_scripts.py -q` passes; it fails on the tree before the rename (step 1); `public-ci.yml` on `main` runs it green after the push |
| STS-006 | The specification's rows read; the two application pages name the new requirements |
| STS-007 | The guard's VS Code check (every `npm` task names a root script); `tasks.json` parsed |
| STS-008 | The twelve names absent from the root `package.json` and from every tracked file outside `tasks/` (the guard's retired-names scan); the page's plugin section read; the root README's line read |

### Additional implementation verification

- `npm run cli:release:plan` and `npm run manage:release:plan` (read-only)
  under the new names; `npm run web:bundle:check`; the renamed CLI build
  workflow dispatched for the head commit without the paid smoke (the store
  holds its forms, so it builds nothing and proves the renamed
  `repo:install:venv` and `cli:release:build` steps in a real run).
- `actionlint` on the changed workflow; ruff and pyright on the test.
