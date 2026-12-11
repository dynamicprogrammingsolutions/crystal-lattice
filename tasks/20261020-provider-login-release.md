# Release Provider Login Updates

Verify and release the merged provider-login work across physical iOS,
internal TestFlight, the cross-platform CLI, and the public macOS desktop
download while preserving the separate website history on `main`.

## Requirements checklist

- [x] Merge `main` into `develop` before release verification, preserving all
  unrelated local changes and the website work already committed on `main`.
- [x] Perform release verification from the existing `develop` worktree; do
  not create another worktree for this release.
- [x] Build and install the current iOS app on the paired physical device, then
  verify Codex and Anthropic login plus representative request, reconnect, and
  citation behavior.
- [x] Build a signed, notarized, stapled universal macOS DMG, install it from
  the package, and verify the production app without Metro.
- [x] Build and upload the same reviewed iOS source to internal TestFlight from
  the local Mac, install it through TestFlight, and complete the agreed smoke
  test.
- [x] Public CI passes on the exact release-candidate `develop` commit, including
  application tests in a clean environment with the Anthropic auth plugin
  resolved through the supported plugin path.
- [ ] After the assistant pushes and verifies `develop`, the user runs the
  release version bump, `main` push, CLI tag publication, TestFlight upload,
  and desktop candidate/publication workflows from the command line.
- [x] Leave the personal config unchanged, including no Fast mode default;
  no config migration is required for this release.
- [ ] Do not update or push `main` until Public CI is green and the user
  reviews the exact source/version plan and gives explicit confirmation.
- [ ] After green develop CI, fast-forward local `main` without losing website
  history or including unrelated files. The user then bumps the CLI version,
  verifies the local archive, and pushes `main`.
- [ ] Build and smoke-test the Darwin ARM64 CLI archive locally, then publish
  the complete official cross-platform CLI release through the maintained
  tag-triggered GitHub workflow and verify public installers/downloads.
- [ ] Publish the macOS release through the maintained GitHub candidate and
  candidate-publication workflow, then verify the public DMG and checksum.
- [ ] Remove obsolete provider-login worktrees, stale safety stashes, test
  credentials, and generated release/smoke artifacts only after their changes
  and evidence are confirmed preserved.
- [ ] Do not add or use partial local public-publication paths for CLI or
  macOS; local artifacts are verification candidates and official publication
  retains the maintained GitHub provenance and credential boundaries.
- [ ] Keep release credentials in ignored owner-only files or secure
  environment values and prevent keys, tokens, passwords, profiles, and
  signing material from entering Git, logs, task evidence, or chat.

## Approved scope and release values

The user approved the release sequence and refined CI correction in this
conversation. No release-value question remains:

- CLI `0.2.5`, following published/source version `0.2.4`.
- iOS marketing version `0.10.0`; query App Store Connect for the next unused
  build number rather than assuming build 16 remains available.
- macOS marketing version `0.9.0`, build `5`; confirm the build has not been
  published before starting the candidate.
- TestFlight “What to Test”:
  `Provider login updates: Codex and Anthropic browser sign-in, Local provider
  authentication settings, provider auth controls, and ordinary requests.
  Connect through the normal application connection flow.`
- Retain completed auth/web acceptance evidence. The new packaged candidates
  need the compact smoke checks under R8 and R9, not another exhaustive manual
  edge-case matrix.
- The user operates external release commands. Local automatic preparation is
  approved in scope; step IDs below allow the user to request individual steps
  without restating the plan.

## Scope and boundaries

- This task coordinates release operations. It does not reopen the provider
  OAuth, browser-auth, native-search, CLI distribution, TestFlight, or macOS
  distribution implementations.
- `main` may be merged into `develop` before the approval gate.
- The local develop-to-main merge and develop push are approved automatic
  operations. Version bumps, the main push, release tag creation, TestFlight
  upload, and public download publication remain user-operated checkpoints.
- Android browser authentication and provider-auth notifications are merged.
  Global attention and optional Anthropic transport follow-ups remain outside
  this release task.
- Implementation and verification of the approved follow-ups are tracked in
  `tasks/20261016-provider-login-experience/040-local-provider-authentication.md`
  and
  `tasks/20261016-provider-login-experience/050-claude-tool-capability-defaults.md`.
  This release task owns only their impact on candidate review and publication.
  Local provider settings physical-device acceptance was confirmed on
  December 1, 2026. The Claude tool-default task was closed on December 2,
  2026 without requiring a separate packaged-CLI acceptance run. The
  refreshed internal TestFlight review remains pending.

## Supporting details

- `main` is checked out in
  `/Users/ferenci84/Dev/Mine/ai-agent-platform-main` and contains the current
  website/deployment history.
- `develop` is checked out in
  `/Users/ferenci84/Dev/Mine/ai-agent-platform` and contains the merged
  provider-login changes.
- The mobile package has maintained local Fastlane lanes for verification,
  signed IPA creation, and internal TestFlight upload.
- The desktop package has maintained local lanes for verification, unsigned
  universal archives, and signed/notarized/stapled review DMGs.
- The CLI official release requires a clean pushed `main`, creates a version
  tag, and publishes the complete supported platform matrix plus CDN assets.
- A local Darwin ARM64 CLI archive is straightforward to build and smoke-test,
  but locally publishing only that platform would violate the complete
  release contract.
- A local desktop CDN publisher exists, but the official two-stage GitHub
  candidate path provides stronger artifact provenance and short-lived AWS
  credentials. This release keeps that official path.
- Required local Apple signing identities and profiles are installed. Local
  desktop Fastlane configuration is present, owner-only, and contains the
  required App Store Connect key path and read-only signing-repository
  settings. The key file is owner-only and signing-repository read access
  succeeds. Mobile and desktop Fastlane `.env` files were subsequently verified
  present with owner-only permissions in the `develop` worktree. Check their
  availability and referenced paths in the release worktree before running
  release commands; do not print secret values.

## Execution plan

Status: Approved

This is the current remaining-work plan. It replaces the earlier release
ordering and retains the completed local iOS, installed macOS DMG, TestFlight
build 15, and provider-login acceptance evidence in Implementation Notes.

Use the existing worktrees; create no new worktree. The assistant performs
local automatic steps when requested by step ID, records evidence here, and
provides the next manual command. The user runs manual release commands.
Automatic execution now includes R1–R3. Plan approval does not authorize
the assistant to run the user-owned release commands beginning at R5. Check boxes reflect observed completion, not approval alone.

| Step | Mode | Outcome / prerequisite |
| --- | --- | --- |
| R1 | Automatic | Focused CI correction and clean-environment local verification |
| R2 | Automatic | Push `develop`; green Public CI on that exact commit |
| R3 | Automatic | Merge verified develop into local `main`; prepare release tools |
| R4 | Skipped | Leave personal config unchanged; no Fast mode default |
| R5 | Manual | Bump CLI version, commit, build/install local CLI and smoke it |
| R6 | Manual | Push `main`; verify CI and production sites/docs deployment |
| R7 | Manual | Official cross-platform CLI release and download verification |
| R8 | Manual | Local upload to internal TestFlight and device smoke |
| R9 | Manual | macOS candidate, installation acceptance, publication |
| R10 | Automatic inventory; manual deletion | Preserve unique work, remove approved obsolete files |

### R1 — Correct CI and verify locally

Use the production descriptor-driven plugin declaration
`path:<absolute repo>/plugins/anthropic-auth-app` in
`application/python/tests/test_anthropic_auth_terminal_lifecycle.py`, with
`plugin_cache_dir` under `tmp_path`. Leave the production installer and
dependency resolution enabled. Remove the auth package's `src` directory from
the subprocess `PYTHONPATH`; keep only paths needed for the test fixture and
application itself. No editable auth install, installer mock, replacement auth
implementation, or manual dependency installation may supply the behavior.

Mark all three tests `integration`. Explicitly run this inexpensive local
integration file in `.github/workflows/public-ci.yml`,
`.github/workflows/release-crystal-lattice-cli.yml`, and
`deploy/aws-cli-downloads/release.sh` so classification does not silently remove
coverage from either CI or the CLI release gate. Retain the actual slash-login,
secret-input, logout, callback-routing, and CLI-subprocess assertions.

Verify in a temporary Python environment with only the normal CI prerequisites
installed (`core/python[dev]` and `application/python[dev]`). The application
`dev` extra supplies `pexpect` so required subprocess coverage cannot silently
skip in clean CI; it does not preinstall the auth plugin. Confirm the auth package
is unavailable before application startup, then let the normal plugin loader
install it and its declared dependencies into the test cache. Run:

```bash
python -m pytest core/python/tests -q -m 'not integration'
python -m pytest application/python/tests -q -m 'not integration and not docker'
python -m pytest application/python/tests/test_anthropic_auth_terminal_lifecycle.py -q -m integration
```

Run the remaining Public CI equivalents locally where practical, plus checks
covering modified workflow/release commands. Inspect failures rather than
weakening coverage. Record results and create a focused commit including this
updated task. Stage only work owned by this release. Concurrent bridge/UI
changes already present in `develop` must remain untouched. Freeze the reviewed
commit for R2; if the branch advances, reassess and use CI for the new commit.

### R2 — Push develop and verify CI

Automatic execution is approved for this step. Prerequisite: R1 passes and its focused commit is reviewed. In the develop
worktree, run:

```bash
cd /Users/ferenci84/Dev/Mine/ai-agent-platform
git push origin develop
git rev-parse HEAD
gh run list -w public-ci.yml -b develop -L 5 --json databaseId,headSha,status,conclusion
```

Select the run whose `headSha` is the pushed commit, then run with its numeric
ID (replace `RUN_ID`):

```bash
gh run watch RUN_ID --interval 600 --exit-status
```

Stop if it fails. Record the successful run ID and source SHA. Never substitute
a successful run from an earlier commit.

### R3 — Prepare main and the release source

Prerequisite: R2 is green. Recheck the separate `main` worktree is clean and its
website history is retained. Fetch origin and fast-forward local `main` to the
reviewed `origin/develop`. Record that source SHA. Do not bump any version and
do not push main: the user owns those operations beginning at R5.

Prepare a Python environment belonging to the `main` checkout and verify
Node/npm, Ruby/Bundler, workspace/package dependencies, and CocoaPods required
by the maintained release commands. Confirm ignored owner-only Apple release
settings and referenced key paths are available in that checkout. If copying
local settings is needed, preserve permissions and ignore rules and do not
print values. Do not reuse a develop editable installation as evidence that the
main release source works. Do not change versions if the current source or
published versions have advanced; report the discrepancy first.

### R4 — Skipped: leave personal config unchanged

The user explicitly declined the Fast mode migration. Do not edit or back up
personal config as part of this step. The obsolete `enable_fast_mode` flag is
ignored; leaving `fast_mode_tier` unset preserves the requested absence of a
Fast mode default. Existing OAuth and web-tool settings need no migration.
This skipped step is not a prerequisite or release blocker.

### R5 — Bump the CLI version and install locally

Prerequisite: R3 complete; R4 is intentionally skipped. Open a terminal in the
main worktree with its own prepared Python environment active. Run the version
bump once (source must still be `0.2.4` beforehand):

```bash
cd /Users/ferenci84/Dev/Mine/ai-agent-platform-main
source .venv/bin/activate
export BUNDLE_FROZEN=true
npm run release:cli:version:bump-patch
git diff --check
git diff --stat
git diff
```

Expected CLI version: `0.2.5`. After reviewing the diff, stage only the maintained
version files and commit:

```bash
git add application/python/pyproject.toml README.md application/python/README.md application/python/docs/installation-macos-linux.md application/python/docs/installation-windows.md application/python/docs/installation-manual.md deploy/aws-cli-downloads/README.md
git commit -m "Bump CLI to 0.2.5"
unset CRYSTAL_LATTICE_PYTHON_RUNTIME_ARCHIVE
npm run install:cli:archive
crystal-lattice --runtime-layout-json
crystal-lattice --help
crystal-lattice agents --details --format json
crystal-lattice auth login codex --help
crystal-lattice auth login anthropic --help
```

Frozen Bundler mode prevents Ruby commands from adding checksums to the
tracked lockfile during release execution. The archive environment override is
cleared so a stale archive cannot be installed. Verify the expected installed layout/version and personal config
loading. Check `/login` and `/logout` discovery without logging out the personal
account. Record the version commit, archive identity, and installation evidence.
No repeat paid provider acceptance is required. Leave iOS marketing version
`0.10.0` and desktop `0.9.0` unchanged; their build numbers are selected under
R8/R9. Do not rerun the patch bump if it has already produced `0.2.5`.

### R6 — Push main and verify automatic deployments

Prerequisite: R5 passes and the reviewed main commit remains unchanged. This
push intentionally triggers Public CI and production landing-page/docs
deployment because this merge changes those paths. Run:

```bash
cd /Users/ferenci84/Dev/Mine/ai-agent-platform-main
git status --short --branch
git push origin main
gh run list -w public-ci.yml -b main -L 5 --json databaseId,headSha,status,conclusion
gh run list -w deploy-static-sites.yml -b main -L 5 --json databaseId,headSha,status,conclusion
```

Watch each matching run with `gh run watch RUN_ID --interval 600 --exit-status`.
Stop on failure and resolve it before publication. Record both run IDs and the
pushed release SHA. Bring the release version back into `develop` at a safe
point, preserving concurrent work, so it does not regress on a future merge.

### R7 — Publish the CLI

Prerequisite: R6 passes and `main` is clean and equals `origin/main`. In the main
worktree with its Python environment active, run these separately and stop if
any fails:

```bash
npm run release:cli:plan
npm run release:cli:gate
python scripts/repo_run.py bash deploy/aws-cli-downloads/release.sh --profile prod --push-tag
gh run list -w release-crystal-lattice-cli.yml -L 5 --json databaseId,headSha,headBranch,status,conclusion
```

Select the run for tag `crystal-lattice-cli-v0.2.5` and the release source SHA,
then run:

```bash
gh run watch RUN_ID --interval 600 --exit-status
npm run release:cli:smoke -- --version 0.2.5
```

The release command creates and pushes `crystal-lattice-cli-v0.2.5`; watching
separately keeps the requested ten-minute status interval. Watch the complete
platform matrix before running download smoke. Do not recreate an existing tag.
Record official release artifacts and the public installer/download smoke.
No Darwin-only public release is introduced.

### R8 — Upload to internal TestFlight

Prerequisite: the reviewed pushed `main` source is unchanged. The mobile pod-install task prepares the embedded iOS runtime and CocoaPods
before upload. Run from the
main worktree with its prepared Python environment active:

```bash
npm run mobile:pod-install
TESTFLIGHT_CHANGELOG="Provider login updates: Codex and Anthropic browser sign-in, Local provider authentication settings, provider auth controls, and ordinary requests." npm run mobile:ios:release:testflight
```

Keep iOS `0.10.0`; allow Fastlane to query Apple for the next unused build
number. Do not disable the lane's verification. Upload internally only, wait for
processing, install from TestFlight, and confirm launch, usable Local provider
auth settings with the keyboard open, normal backend connection, and one login
or authenticated request. Record safe version/build and human acceptance.
Do not repeat the already completed exhaustive auth/web matrix. If preparation
changes tracked release source, stop and review the new source before upload.

### R9 — Build, accept, and publish desktop

From the unchanged pushed main source, dispatch only the candidate:

```bash
MACOS_BUILD_NUMBER=5 npm run desktop:macos:release:candidate:start
gh run list -w desktop-release.yml -b main -L 5 --json databaseId,headSha,status,conclusion
```

Select the matching build-only run, watch it with
`gh run watch RUN_ID --interval 600 --exit-status`, then set that verified
numeric ID explicitly:

```bash
export DESKTOP_CANDIDATE_RUN_ID=RUN_ID
export DESKTOP_CANDIDATE_DIR="$(mktemp -d /tmp/crystal-lattice-desktop-candidate.XXXXXX)"
gh run download "$DESKTOP_CANDIDATE_RUN_ID" -n crystal-lattice-desktop-candidate -D "$DESKTOP_CANDIDATE_DIR"
python3 desktop/crystal-lattice-control-desktop-rn/scripts/verify_desktop_release_candidate.py "$DESKTOP_CANDIDATE_DIR" --commit "$(git rev-parse HEAD)"
open "$DESKTOP_CANDIDATE_DIR/Crystal-Lattice-Desktop-v0.9.0-universal.dmg"
```

Install to `/Applications`; verify build `5`, signature, notarization, stapling,
Gatekeeper, architectures, checksum, launch without Metro, normal connection,
and one representative request. Record acceptance. Candidate artifacts expire
after seven days; if unavailable, create and review a new candidate.

After acceptance, publish that exact run's artifact:

```bash
npm run desktop:macos:release:publish:start
```

Select the new publication run from `gh run list -w desktop-release.yml -b main`,
watch it with `--interval 600`, and record public DMG/checksum/metadata/CDN
verification. Publication uses the existing artifact without rebuilding.

### R10 — Preserve and clean up

Prerequisite: published downloads and TestFlight are verified. Automatically
reinspect candidate worktrees, unique tracked/untracked/ignored files, active
sessions, local credentials, task evidence, safety stashes, generated artifacts,
and any associated processes. Produce the exact deletion commands for review.
Do not force-remove dirty worktrees or drop a stash on the strength of a merged
branch alone.

Candidates from the initial inspection are the Android browser-auth and
provider-auth-notification worktrees, the old iOS bundle-fix worktree, the old
CLI-update/migration worktree, the two login safety stashes, and obsolete
provider-login release/smoke/generated artifacts. Preserve the unique untracked
CLI-update/migration task in the current `tasks/` directory before removing its
old worktree. Preserve unique notification task edits as appropriate evidence
or a recoverable patch. Keep personal sessions/config/credentials and unrelated
worktrees outside cleanup. Keep useful final release evidence.

The user reviews and runs the final exact removal commands. Record each removed
or preserved target, then close the release checklist only with its evidence.

### Implementation decisions and open questions

- Decision: no new release worktree is created.
- Decision: prior local iOS/device and desktop acceptance is retained; new
  packaged releases receive the compact R8/R9 smoke checks.
- Decision: local TestFlight upload is used; GitHub Actions is not used for
  the iOS upload.
- Decision: macOS review uses the official signed/notarized candidate DMG.
- Decision: local Darwin ARM64 CLI build/smoke is included, but local CLI
  publication is excluded.
- Decision: public macOS publication uses the official GitHub candidate path,
  not local AWS credentials.
- Decision: the approved local `main` preparation follows green develop CI;
  the user controls the subsequent `main` push.
- Decision: automatic execution includes pushing `develop` and merging its
  verified commit into local `main`. The user runs all subsequent release
  commands, including version bumps and the main push.
- Decision: the `main` push intentionally triggers production landing-page and
  documentation deployment in addition to Public CI.
- Decision: descriptor-driven normal plugin installation, integration
  classification, and explicit local integration execution in both CI workflows
  and the CLI release gate are approved.
- Decision: all run IDs must match the reviewed SHA; watches use ten-minute
  intervals instead of frequent polling.
- Approved: recorded TestFlight text, CLI `0.2.5`, iOS `0.10.0` with the next
  unused build, macOS `0.9.0` build `5`, and the R8/R9 smoke checks.
- No unresolved material design question remains. Concurrent changes or
  version/source drift must be reported before changing the release scope.

### Documentation

- Record release execution evidence and deviations in this task.
- Update package release runbooks only if execution discovers a repeatable
  correction not already documented.
- Do not add transient credentials, full Apple responses, private signing
  repository details, or personal tester identities to task evidence.

### Task checklist

- [x] Merge `main` into `develop` and preserve unrelated worktree changes.
- [x] Confirm secure local Fastlane credential readiness.
- [x] Run local iOS verification, build, installation, and physical-device
  smoke tests.
- [x] Build, verify, install, and smoke-test the local signed macOS DMG.
- [x] Upload locally to internal TestFlight, wait for processing, install, and
  complete the compact device smoke test.
- [x] R1 — Automatic: correct normal plugin installation, integration markers,
  explicit CI/release execution, and clean-environment verification; commit.
- [x] R2 — Automatic: push `develop` and obtain green CI on the exact commit.
- [x] R3 — Automatic: merge verified develop into local `main` and prepare
  release tools; leave versions and the main push to the user.
- [x] R4 — Skipped by explicit user instruction: personal config remains
  unchanged; Fast mode is not made the default.
- [ ] R5 — Manual: bump CLI with the npm task, commit, build/install, and
  smoke the local archive.
- [ ] R6 — Manual: push `main`, verify CI and production sites/docs deployment.
- [ ] R7 — Manual: release CLI and verify public installers/downloads.
- [ ] R8 — Manual: upload TestFlight and confirm device smoke.
- [ ] R9 — Manual: accept and publish the official macOS candidate.
- [ ] R10 — Automatic inventory and manual cleanup of approved exact targets.
- [ ] Record completion evidence, deviations, and any unresolved release
  blockers.

### Requirement verification

- Branch preservation: inspect the merge graph and worktree diffs before and
  after each branch operation; website commits remain reachable and unrelated
  local files remain uncommitted.
- CI: a clean environment passes core/application unit tests and explicitly
  collects and passes all three Anthropic terminal integration tests with the
  real plugin installed normally from its descriptor. No preinstalled auth
  package or direct auth source path supplies it. Both workflows and the local
  release gate retain that explicit integration invocation.
- Personal config: no migration was applied. Existing OAuth/web-tool choices
  remain intact and no Fast mode tier default was introduced.
- iOS local verification: the signed app installs on the paired physical
  device and the user confirms the agreed production flows.
- macOS local verification: the DMG signature, notarization, stapling,
  Gatekeeper, architecture, checksum, installation, launch, and production
  flows all pass.
- TestFlight: App Store Connect reports the selected version/build as
  processed and internally available, and the physical device installs and
  passes the compact smoke matrix through TestFlight.
- CLI: local Darwin ARM64 archive smoke passes, the official workflow publishes
  every supported platform artifact from the approved `main` commit, and
  public installer/download smoke passes.
- macOS publication: the public candidate has the approved source
  commit/version/build/checksum and passes download verification without being
  rebuilt during publication.

### Additional implementation verification

- Confirm local Apple release files are ignored and owner-readable.
- Confirm no release command stages or commits unrelated `develop` changes.
- Confirm TestFlight remains internal-only and does not notify external
  testers or submit Beta App Review.
- Confirm temporary signing keychains and key files are cleaned up.
- Confirm failed or superseded artifacts are not published and immutable
  public release objects are not overwritten.

## Implementation Notes

- 2026-12-11, R2: Pushed focused commit `61ee0d27c33ffe30047940e12b9f5d063920ab9c`
  to develop. Public CI run `48764306225` passed all four jobs, including core
  and application tests, all three explicitly invoked auth integration tests,
  frontend package suites, repository checks, landing build, and docs build.
  The run was watched at ten-minute intervals.
- 2026-12-11, R3: Fast-forwarded the separate clean main worktree from
  `88d1ce24` to verified `61ee0d27`, retaining website history. Main was not
  pushed; CLI remains `0.2.4`, iOS `0.10.0`, desktop `0.9.0`. R5 begins with the
  user-operated npm CLI patch bump. Reinstalled core/application dev extras
  into main's own Python 3.11.12 environment and verified imports resolve to
  that checkout. Root, mobile, and desktop npm clean installs succeeded;
  Node 20.19.5/npm 10.8.2 satisfy the local package toolchain. Ruby 3.4.10,
  Bundler 4.0.15, both Gemfile dependency checks, and CocoaPods 1.16.2 passed.
  Existing mobile release settings were retained; ignored owner-only desktop
  settings were copied from the approved local configuration. Referenced key
  files exist and are owner-only. No upload, release tag, native app build,
  main push, or personal config change was performed. An incidental Bundler
  checksum addition was reverted; frozen mode verified clean and added to R5.

- 2026-12-11, R1: The user authorized automatic R1–R3, including pushing
  develop and merging the verified commit into local main. All version bumps
  and release operations remain manual from R5. R4 was explicitly skipped;
  personal config was not changed and no Fast mode default was introduced.
- 2026-12-11, R1: Auth lifecycle tests now use the descriptor-driven normal
  path-plugin installer with a per-test cache. Removed direct auth source
  injection, marked all three tests integration, and added their explicit
  execution to Public CI, the CLI workflow, and the local release gate. Test
  setup now installs the existing application dev extra for pexpect; it does
  not install an auth plugin or SDK manually. The CLI subprocess timeout
  accommodates normal plugin installation before the login prompt.
- 2026-12-11, R1 evidence: A temporary clean clone and fresh Python environment
  confirmed the auth package absent before loading. All three local auth
  integration tests passed through real plugin installation (25.61 seconds).
  Core unit tests: 657 passed, 1 expected failure, 27 deselected. Application
  unit tests: 680 passed, 1 skipped, 128 deselected (including release-command
  regression coverage). Workflow security validation, all workflow YAML,
  release shell syntax, and focused Ruff checks passed. Concurrent bridge/UI
  edits were excluded from this verification and are not part of this commit.

- 2026-10-20: Execution began after explicit approval. The unrelated tracked
  edits to `AGENTS.md` and the provider-login task files were temporarily
  stashed, `main` was merged into `develop` as `7402a03b`, and those edits were
  restored without conflict. The untracked notification proof databases and
  this release task remained in place. `main` at `88d1ce24` is now an ancestor
  of `develop`, preserving its website/deployment history. No reverse merge,
  push, build, installation, upload, tag, workflow dispatch, release, or public
  publication occurred in this step.
- 2026-10-20: Desktop Fastlane settings, the App Store Connect key path, and
  signing-repository read access were validated without exposing secret values.
  The missing ignored mobile Fastlane `.env` was derived from the same local
  credentials with mobile-specific identifiers, set to owner-only mode, and
  confirmed ignored by Git. The referenced key file is owner-only. No signing,
  archive, upload, or Apple API mutation occurred during credential readiness.
- 2026-10-20: The maintained iOS release-verification lane passed: five build
  number assertions, embedded application import/action smoke, TypeScript, and
  68 Jest suites with 372 tests. Existing SafeAreaView and test `act(...)`
  console warnings did not fail the lane. A Release physical-device app was
  then built with bundled JavaScript and the embedded Python runtime, signed
  with the Apple Development identity and team provisioning profile. Strict
  deep signature verification passed for bundle
  `com.dynamicprogrammingsolutions.crystallatticecontrolrn`, version `0.10.0`
  build `1`. An ignored isolated current-source backend was prepared at
  `http://192.168.1.82:8767` with dedicated Codex and Anthropic credential and
  session paths; both auth action sets are available. The paired iPhone was
  initially unavailable. After the user's `ready` checkpoint it became
  available and paired; the signed Release app was installed successfully and
  launched by bundle identifier. All human smoke rows remain pending user
  confirmation.
- 2026-10-20: Physical-device acceptance reached the isolated backend after a
  transient test-backend process exit was corrected by running it as a
  persisted detached service. Anthropic integrated browser login completed,
  the credential was saved owner-only, model discovery succeeded, and one
  ordinary Anthropic request returned successfully. Acceptance then exposed
  two release blockers and paused before native-search, reconnect, macOS, or
  TestFlight work:
  1. Anthropic contributes both the production `session_browser_auth` element
     and a generic `session_action` method chooser. Choosing `browser` from the
     generic action starts the backend-owned same-host browser flow, which
     cannot complete through a remote iOS frontend and duplicates the correct
     integrated-browser action.
  2. Creating an unauthenticated `codex-openai` session returns HTTP 400. The
     create-time prompt-cache lifecycle action updates only session metadata,
     but the generic session-action result path performs full request
     initialization while rebuilding unchanged native history. ChatGPT mode
     therefore demands credentials before the empty session containing the
     login UI can exist. Direct traceback and public HTTP reproduction confirm
     this path. Product correction is awaiting explicit approval because it
     changes previously completed authentication/core behavior.
- 2026-10-20: Both acceptance blockers were corrected and committed
  separately. Commit `0d98b4e1` makes session-action transcript rebuilding use
  the existing non-request initialization path; logged-out ChatGPT session
  creation now succeeds with its generated prompt-cache key while request-time
  authentication remains strict. Core lifecycle, prompt-cache integration, and
  native-compaction regression suites passed. Commit `bbe222da` removes the
  duplicate generic Anthropic session login chooser while preserving the
  integrated browser element, terminal command, slash command, callbacks, and
  lifecycle actions; all 93 Anthropic plugin tests and the application terminal
  lifecycle integration passed. The isolated backend was restarted from these
  commits, public `POST /sessions` for `codex-openai` returned HTTP 200, and the
  Anthropic session schema exposes only `anthropic_browser_login` as a visible
  login entry. The machine's current LAN address changed from `192.168.1.82` to
  `192.168.8.10`; the restarted backend is verified at
  `http://192.168.8.10:8767`.
- 2026-11-07: Physical-device acceptance exposed a model-picker refresh issue
  after ChatGPT login. Commit `152065c5` removes the unnecessary credential
  gate from the bundled/public ChatGPT model catalogs while preserving
  request-time authentication and the authenticated `/models` last-resort
  fallback. Commit `961749f0` clears the application model-discovery cache on
  successful ChatGPT login/logout and returns the existing session reload UI
  effect so frontends refetch authentication-dependent schemas. Commit
  `ca4d06ca` changes only the user-facing `codex-openai` default from the
  retired `gpt-5.4-mini` to the maintained `gpt-5.6-sol`; cloud-script and
  OpenRouter profiles remain unchanged. Provider discovery tests passed
  (`106`), ChatGPT auth plugin tests passed (`35`), focused cache tests passed
  (`3`), and the focused default-config assertion passed. The broad
  default-config integration was also attempted but remains blocked before the
  changed assertion by an unrelated existing `main_search` schema expectation.
- 2026-11-07: The isolated acceptance backend was restarted from
  `ca4d06ca` with the dedicated `codex-openai` default updated to
  `gpt-5.6-sol`. A fresh public-HTTP session exposed all 12 ChatGPT model
  options immediately and the temporary verification sessions were deleted.
  The local macOS review lane then produced Crystal Lattice Desktop `0.9.0`
  build `5` from commit `ca4d06ca59d36f6fe570984dd2b85831d019e2e1`.
  Verification passed 51 Jest suites/225 tests, TypeScript, universal archive
  checks, Developer ID signing, Apple notarization (`Accepted`), stapling, and
  Gatekeeper. A separate read-only mount of the actual DMG confirmed version
  `0.9.0` build `5`, both `arm64` and `x86_64`, valid deep signatures,
  notarized Gatekeeper acceptance, a valid staple, and SHA-256
  `4d9fcc99637c934e4602be3792d7491bca4569365dd6aa2af6070cdb60adaf10`.
  The local review metadata correctly records the preserved dirty worktree;
  the later public candidate still requires clean source. Installation and
  human production-app smoke remain pending.
- 2026-11-08: Installing the local desktop candidate exposed an immediate
  AppKit crash when the integrated Anthropic browser action opened its status
  surface. Three crash reports showed main-thread window-animation failures,
  including `-[_NSWindowTransformAnimation dealloc]`, and the backend received
  no login-start request, proving the failure occurred before OAuth or default
  browser presentation. The desktop browser-auth status surface was changed
  from React Native `Modal` to the existing native
  `DesktopWindowManager.openReactWindow` host. The shared controller,
  provider contract, localhost receiver, callback forwarding, and
  `NSWorkspace` default-browser path are unchanged. System window close now
  cancels an active flow or dismisses a terminal one. TypeScript passed, all
  51 desktop Jest suites passed with 226 tests, focused browser-auth tests
  passed with 7 tests, and the native localhost receiver XCUITest passed.
  The first notarization attempt then stalled before upload because two stale
  DiskImages attachments still held the replacement DMG. After terminating
  only the blocked local submitters and detaching those review volumes, the
  DMG passed `hdiutil verify` and uploaded as notarization submission
  `cbdd4073-2b92-4c9d-862e-c9d89b721a49`. Apple accepted it; stapling,
  staple validation, deep signature verification, Gatekeeper assessment,
  universal-architecture verification, and verification of the app mounted
  from the DMG all passed. The finalized DMG SHA-256 is
  `828aca7d150fe44379defa47f9742d47fa3ce4efcda859d20f6a2fba3ca2b37a`.
  Installation and human browser-login acceptance remain pending.
- 2026-11-12: Human acceptance of the notarized desktop candidate exposed two
  related races. The provider callback reached the backend repeatedly within
  milliseconds and the latest Anthropic attempt became `canceled` even though
  the browser authorization succeeded. The desktop app also produced another
  `_NSWindowTransformAnimation dealloc` crash while transitioning from the
  Session actions popover. The shared frontend controller now serializes
  callback consumption, forwarding, and reconnect reconciliation, while the
  desktop provider emits connection availability only on transitions. The
  native window manager retains the closing actions popover until
  `popoverDidClose` and defers the status window until that animation
  completes. The frontend SDK suite passed with 431 tests, the desktop suite
  passed with 226 tests, TypeScript passed, and two focused macOS XCUITests
  passed, including the production popover-to-status-window path. A rebuilt
  notarized candidate and repeated human Anthropic browser-login acceptance
  remain pending.
- 2026-11-12: The focused correction was committed as `cdb21b97`
  (`Stabilize desktop browser login`). The previous review DMG was fully
  detached before rebuilding, so notarization uploaded normally and Apple
  accepted submission `25f7400a-78ba-454e-a90c-9e34091144bd`. Fastlane and an
  independent mounted-DMG check verified version `0.9.0` build `5`, both
  `arm64` and `x86_64`, stapling, deep signatures, Gatekeeper acceptance, and
  source commit `cdb21b9779c0f1111314449652936ca95f4fd400`. The finalized
  SHA-256 is
  `975b616ac248fe1eb6fe87eb8dc4cb4156b7dac6b57bbb1c2ba18db6b9864fff`.
  Replacement installation and repeated human Anthropic browser-login
  acceptance remain pending.
- 2026-11-12: The user installed the `cdb21b97` candidate and confirmed the
  Anthropic default-browser login completed successfully. Backend evidence
  shows exactly one callback submission, an `authenticated` terminal attempt,
  and updated credentials. The only crash report created during replacement
  belongs to the previous candidate process as it exited: its arm64 binary UUID
  is `C15605E2-C5A4-30E0-8B8E-0FB4B457AFA2`, while the installed fixed
  candidate is `BB6F66FA-5AEC-3A9A-99DC-8FCCD1365E0C`. No crash report belongs
  to the fixed candidate. The remaining local macOS acceptance can be covered
  by one web-search request with a visible citation followed by relaunch and a
  same-session follow-up.
- 2026-11-12: The release record through the successful browser-login
  acceptance was committed as `21b92d2b`. The user then completed a real
  Anthropic server-web-search request and exposed an existing desktop/mobile
  inconsistency: the response contained normalized `url_citations` and
  `web_search_sources`, and mobile rendered them, but the desktop assistant
  bubble did not. Desktop now uses the mobile presentation: citations are
  immediately visible with title, URL, and excerpt; the broader consulted
  source list is collapsed and expandable; and links open in the default
  browser. A focused component regression, the complete desktop Jest suite
  (52 suites/227 tests), TypeScript, focused ESLint, and `git diff --check`
  passed. The existing external Claude web-search/fetch tools and Anthropic
  server tools intentionally coexist, so disabling the external tools remains
  the deterministic way to force a native-server-search acceptance request.
  The correction was committed as `45965c68` (`Show desktop citations`).
  A replacement signed/notarized DMG was built from that commit as desktop
  version `0.9.0` build `5`. Apple accepted notarization submission
  `57e20ef1-029f-419d-ae76-72b3323aee35`; stapling, DMG integrity, mounted-app
  deep signature, Gatekeeper, and the universal `arm64`/`x86_64` binary all
  passed. Its SHA-256 is
  `c78a09761b2d04bad7dea834a5c77768b394039ccd9a8c1e6af20a8599c04963`.
  Replacement installation and human citation rendering remain pending.
- 2026-11-12: The maintained local `fastlane ios beta` lane started from the
  reviewed mobile source at `21b92d2b`. Verification passed and the signed
  App Store archive exported successfully as marketing version `0.10.0`, build
  `15`. App Store Connect accepted the upload, completed processing, and
  Fastlane set the approved internal-testing changelog.
- 2026-11-13: The user installed and exercised the replacement notarized
  desktop candidate and internal TestFlight build 15. The corrected desktop
  citation presentation worked as intended, including visible citations and
  the expandable source list. The production desktop and TestFlight provider
  login, ordinary request, reconnect/relaunch, and native Anthropic search
  behavior were accepted as working well. Local iOS, installed-DMG, and
  internal TestFlight verification are therefore complete. The explicit
  `develop`-to-`main` approval gate and all public CLI/macOS publication steps
  remain pending.