# Release builds by commit, with release presets

Related: `tasks/20261218-first-run-install-and-start/000-main.md`. This task
completes its 060's PBL-104 (the tool's 0.2.5), COMPLETED VIA this task, and
builds the preset mechanism that answers its 010's Q-22 (INS-110). Since
2026-12-26 (D-70-10) the application's first release goes through this
mechanism too: 060's PBL-105 is COMPLETED VIA this task (RBC-110 below).

## Description

Today the command-line tool can be released in one way only: a version tag
starts a workflow that tests, builds all six archives on GitHub's runners,
creates the GitHub Release and publishes. That cannot finish at the moment:
GitHub has no macOS ARM64 runner to give (dropped three times on
2026-12-23), and building macOS on GitHub is redundant while the release is
driven from a Mac.

This task makes two separations, agreed with the user on 2026-12-24:

- **Where an archive is built** is chosen per target by a release preset:
  GitHub, this Mac (natively, or under Rosetta for the Intel target), the
  Linux container, or a machine over SSH.
- **Building is separated from releasing.** A build is of a commit, never
  of a version label, and is stored under its commit. A version tag then
  only releases: it takes the commit's six archives, verifies them, creates
  the GitHub Release and publishes. Nothing is rebuilt. "Current" (the
  domain's `latest.txt`) becomes a separate switch.

The first release through the new path is the tool's 0.2.5.

## Requirements checklist

- [x] **RBC-101 — Release presets.** A `release-presets/` directory at the
      repository root, with one JSON file per style per product (`cli/`,
      `manage/`) and a `default.json` in each. For the tool, every one of
      the six targets names exactly one environment: `github`, `local`
      (with `via: rosetta` allowed for the Intel target), `container`, or
      `machine`. A file that leaves a target out, names an unknown
      environment, or names two is refused with a message that says which
      line. Both products read the same format.
- [x] **RBC-102 — One build command per target, usable anywhere.** It
      builds one target's archive of one commit (the sources from that
      commit, the target's Python pin from one file), prepares what the
      target needs (the relocatable runtime everywhere), and runs that
      target's smokes where it was built. GitHub,
      this Mac (natively and under Rosetta), the container, and a machine
      call the same command. It lives with the application's scripts
      (CLIDIST-100).
- [x] **RBC-103 — Builds are stored by commit.** A private build store, one
      per download profile (testing, production), holds for each commit
      the archives built from it, each with a record: digest, size, which
      environment built it, when, and which smokes passed; and the result
      of the workflow's test job for that commit. What is not released is
      removed after 30 days. Nothing in the store is public.
- [x] **RBC-104 — An archive counts only after its smokes passed.** An
      archive is stored with its record only after the target's scenarios
      passed against that archive where it was built (the extracted-archive
      smoke everywhere; the Bash installer smoke where there is a Bash
      installer; the PowerShell installer smoke on Windows).
- [x] **RBC-105 — A tag releases, without building.** Pushing
      `crystal-lattice-cli-v<version>` starts a workflow that builds
      nothing. It requires, for the tagged commit, six archives with their
      records and the test result in the store, and refuses otherwise,
      naming what is missing. It checks every digest, and that the tag's
      version is the one the commit declares. It then gives the files their
      public names, creates the GitHub Release with the six archives, and
      publishes to the download domain through the existing publisher and
      its smoke. The same can be started by hand for a tag that already
      exists, and against the testing profile.
- [x] **RBC-106 — Builds start without a tag.** A push to the main branch
      builds the preset's GitHub targets for that commit and stores them;
      a manual run does the same for any commit and any subset of targets.
      The local driver builds the preset's other targets for the same
      commit and stores them. The workflow that built on a tag is replaced
      by these two. *(Amended 2026-12-27, D-72-1: nothing builds on a
      push; a build starts on demand only.)*
- [x] **RBC-107 — "Current" is a separate switch.** A release can be
      published without moving the domain's `latest.txt`, and be made
      current later with one command.
- [x] **RBC-108 — Proven by the tool's 0.2.5.** The release of 0.2.5 goes
      through this path end to end: the Mac targets built on this Mac,
      Windows ARM64 on the UTM machine, the other three on GitHub, stored,
      then released by the tag. What 060's PBL-104
      asks beyond the archives (the public installers replaced, the
      tool's Windows installers, the one-line installers verified on the
      three systems) is checked off in 060.
- [x] **RBC-109 — Documentation and specification.** The developer page
      for the CLI's distribution describes the new procedure (presets,
      building by commit, the store, releasing, "current"); the preset
      format has its page for both products; the CLI distribution
      specification states the new requirements and its release
      requirements no longer say a tag builds.
- [x] **RBC-110 — The application releases by commit, through presets.**
      *(Added 2026-12-26, the user's decision, D-70-10; completes 060's
      PBL-105.)* Crystal Lattice Manage's forms are built by commit with
      the same command, where a preset of `release-presets/manage/` says;
      a form counts once its checks passed; the forms are stored under the
      commit, beside the tool's; the tag `crystal-lattice-manage-v*`
      releases from the store without rebuilding, after a review, and
      publishes to the domain, unsigned for this release; "current"
      (`latest.json`) is a switch of its own; the release carries the
      bundled tool's version. Proven by the application's 0.2.5 with the
      tool's 0.2.5.
- [x] **RBC-111 — One release pattern, specified once.** *(Added
      2026-12-27, D-72-3.)* A generic specification,
      `docs/development/specifications/release/`, states what releasing any
      Crystal Lattice product means, as portable requirements without a
      completion state (the form of the frontend UI specification). It says
      where a product's release scripts are added and where its release is
      documented.
- [x] **RBC-112 — The tool and the application apply it.** Each has its own
      specification, in its package, that applies every generic requirement
      or says why it does not apply, with its state.
- [x] **RBC-113 — Builds start on demand only.** No workflow builds on a
      push. A build starts through the product's `build` command (which
      starts GitHub's part) or by a manual run. A push to `main` runs the
      tests only.
- [x] **RBC-114 — Three commands per product.** At the repository root:
      `npm run cli:release:plan|build|publish` and
      `npm run manage:release:plan|build|publish`, with `:current` as the
      switch; VS Code tasks `Release: CLI: …` and `Release: Manage: …` wrap
      them; each command ends with one line of JSON. The npm scripts and
      the tasks of the superseded path are removed from the root.
- [x] **RBC-115 — `plan` checks what the release will require.** Before
      anything is tagged, the plan names what is missing: forms in the
      store, the tests record, the tag (free, naming this commit, or naming
      another), a version already published on the domain, a machine that
      does not answer, a tool this machine lacks. `publish` refuses on the
      same conditions.
- [x] **RBC-116 — Publishing may be repeated.** A file already published
      under its name with the same bytes is skipped; one with other bytes is
      refused. A repeated publish of a released version succeeds and changes
      nothing.
- [x] **RBC-117 — A release updates the website's release metadata by
      itself.** The release workflow writes the metadata files and commits
      them to `main`; nobody runs a step by hand.
- [x] **RBC-118 — Documented at the agreed places.** A Release section in
      each product's README; one release page in each product's development
      docs; one cross-product page in the repository's development docs with
      a row per product; a Releases paragraph in the root README.
- [x] **RBC-119 — Proven for real.** A `plan` for each product on a commit
      that is not built and on the released one; a build started on demand
      for a new commit of each product through the npm command; the repeated
      publish of the application's 0.2.5 on the testing domain.

- [x] **RBC-120 — The tool's `container` environment, complete and the
  template for other products; the active preset uses GitHub** (the user,
  2026-12-28). A product that builds in `container` brings a Dockerfile
  beside its build command and calls the shared `scripts/build_container.py`;
  the tool's default preset keeps its Linux targets on GitHub, and a
  `container` preset builds them here.
- [x] **RBC-121 — A product declares its version in one place and bumps it
  with one script** (D-73-3, `REL-037`): the application's place is its
  `package.json`; the tool's its `pyproject.toml`. Desktop and Mobile follow
  in their own tasks.
- [x] **RBC-122 — The website names a release by itself, through the
  download domain** (Q-74-1, D-74-1): the release publishes the website's
  two release documents to the domain and starts the website's deployment;
  the website's build fetches them. Nothing is committed, no pull request.
- [x] **RBC-123 — Both macOS applications are signed and notarized with one
  key** (the user, 2026-12-28): the tool's macOS archives hold code signed
  for distribution (so that an application carrying them can be notarized);
  Manage's macOS bundle and disk image are signed, notarized and stapled;
  the desktop app's lane signs with the keychain's certificate when no match
  repository is named. Windows and Linux packages are not signed, and the
  release says so.
- [x] **RBC-124 — The environments that share nothing build together when
  the preset says so** (the user, 2026-12-28: "maybe configurable in the
  preset"): `parallel` in a preset; GitHub first and followed last; the
  local targets one after another; each lane's output in its own live log;
  `-- --sequential` builds one at a time (`REL-039`).
- [x] **RBC-125 — Everything released from this task's state**: the tool
  (0.2.7, with signed archives) released; the application released (0.2.6,
  then 0.2.7 with a correct index) with both macOS forms notarized and
  stapled; the desktop app built, signed and notarized on this computer;
  the website current. Not published: the tool's Windows installers, which
  no release builds (Q-75-1).

- [x] **RBC-126 — Both Windows ways to install the tool are offered, and
  both made when the tool is released**: the one-line PowerShell installer
  and a `setup.exe` per Windows target (`crystal-lattice-cli-v<version>-windows-<x64|arm64>-setup.exe`),
  built by the tool's own build on the host that built the archive, stored,
  published with the archives (domain and GitHub Release), and listed in the
  website's document; the application's build no longer knows the form
  (the user, 2026-12-29; Q-75-1 closed). **Proven by the release of
  0.2.7-2 (2026-12-29):** both installers built — the x64 one on GitHub's
  runner (which needed `choco install nsis`), the arm64 one on the machine
  (which needed NSIS installed) — stored, published on the domain and the
  GitHub Release, listed in `website-release.yaml` and on the production
  download page, their presence checked by the workflow's smoke
  (`--installers`). A real install on Windows is the user's to try (the
  machine was left with no installation).
- [x] **RBC-127 — The website's document for the desktop app is published
  by the desktop release and fetched by the website's build, like the other
  two** (the user's question of 2026-12-29: "didn't we agree that the data
  is fetched at build time from AWS?"): written by the desktop publisher
  from the release's metadata, fetched strictly with the others.

## Open requirement questions

- **Q-70-1 — Which commit becomes 0.2.5?** *Answered 2026-12-24 (the
  user): `b289b181d`*, the commit whose test job and five builds passed on
  2026-12-23. `main` has moved since (the bridge sign-in merges of
  2026-12-24, head `5d48925cc`) and was never built or tested as a release.
  A release tags the commit it was built from, and the tag already points
  there, so it does not move.
- **Q-70-2 — The non-Mac, non-Windows-ARM64 archives of 0.2.5: rebuilt, or
  taken from the old run?** *Answered 2026-12-24 (the user): rebuilt*
  through the new build workflow, so every archive of the release has a
  record from the new path and the first release exercises all of it. (Run
  51437551585 built five targets from `b289b181d` with every smoke green;
  its artifacts are not used.)
- **Q-70-3 — The `container` environment in this task, or after it?**
  The `machine` environment is in the release path since the user's
  decision on Windows ARM64 (D-70-9), so it is in this task before the
  release. What remains to decide is `container` (linux-arm64 built in the
  Linux container on this Mac instead of on GitHub): *recommendation:* in
  this task, as the stage after the release, since the application's
  container build and the driver exist by then. *Answered 2026-12-24 (the
  the application's container build and the driver exist by then).
  *Answered 2026-12-24 (the user): agreed.*
- **Q-71-1 — Where the application's adoption is tracked.**
  *Recommendation:* here, as the stage after the closing items (one home
  for the mechanism; its design facts are below), with 060's stage O
  keeping what is the release's own. The alternative is a task of its own.
  *Answered 2026-12-26 by the user's "record and proceed with all": the
  recommendation stands (the plan of RBC-110 below).*
- **Q-71-2 — The website and the documentation.** Before proceeding, the
  user asked that the website offer the installers at the right place and
  that the documentation linked from it be updated. *Recommendation:* the
  part that is the release's own (the released installers offered, the
  pages that are linked) is planned with RBC-110 and lands with the
  release; 050 keeps the rest (the first-use content, the corrections
  across the documentation, the package managers). The findings and the
  suggestions are in the note of 2026-12-26, and in 060's. *Answered
  2026-12-26 by the user's "record and proceed with all": the
  recommendation stands; the site's shape is D-70-11.*
- **Q-72-1 — What do the automatically deployed docs follow?** The user
  wants the documentation to stay updated automatically; whether it follows
  a released version tag of the tool, every commit, or something else is "a
  deliberate separate decision" (2026-12-27). *Answered 2026-12-27 (the
  user): the docs and the production site update from `main` automatically;
  they can also be published from any branch, and to staging alone; no
  deployment waits for an approval* (D-73-1).
- **Q-72-2 — May the website's production be published from a commit that
  is not on `main`, and does its `production-sites` approval stay?**
  *Answered 2026-12-27 (the user): from any branch; the approval is
  removed* (D-73-1, D-73-2).
- **Q-72-3 — One source for the version and the build number of the Apple
  products?** *Recommendation:* the Xcode project, where Xcode reads both,
  bumped by one script. *Answered 2026-12-27 (the user): agreed — the
  version is in one place and bumped with one script; which place is each
  product's choice* (D-73-3).
- **Q-74-1 — How does the website learn of a release, when the rules of the
  `main` branch take every change through a pull request with an approval
  (which a workflow cannot give itself), and GitHub Actions cannot open
  pull requests there?** *Options:* (1) the release publishes the website's
  release documents to the download domain, and the website's build fetches
  them — no commit, no pull request; (2) one pull request per release,
  merged by a person; (3) a ruleset bypass for the workflow's account.
  *Recommendation:* (1). *Answered 2026-12-28 (the user): option 1* (D-74-1).

## Implementation Notes

- **2026-12-25, stages 1 to 7 written and verified offline.**
  `application/python/scripts/release_cli.py` (with `release_base.py` and
  `build_store.py`) has `build`, `store put|get|status|tests`, `status`,
  `plan`, `run`, `release`, `publish`; `scripts/release_presets.py` reads
  the presets; `release-presets/cli/default.json` (`mac-first`) and
  `github.json` exist. Tests with fakes for GitHub and AWS:
  `test_release_cli.py`, `test_build_store.py`, `test_release_presets.py`,
  `test_release_driver.py`, `test_cli_build_store_stack.py`, and the
  workflow tests of `test_cli_download_release_scripts.py` rewritten for
  the two workflows. **99 tests** in those files and their neighbours
  (`test_cli_distribution_runner.py`) pass.
- **Stage 2, both Mac archives of `b289b181d` built on this Mac by the
  command** (`build/release/b289b181d233/`), each with its two scenarios
  passed here and its record: `darwin-arm64` 92,461,121 bytes, sha256
  `f3256d6e…`, scenarios 34.0 s and 28.5 s; `darwin-amd64` under Rosetta
  91,694,800 bytes, sha256 `b64ecef6…`, scenarios 54.7 s and 82.5 s (the
  record says `via: rosetta`, interpreter `x86_64` 3.11.17).
- **Found and fixed on the way.**
  - *uv reads a request as a path.* A request that names an existing path
    of `uv`'s working directory is taken as that path, and `uv` creates the
    install directory (named after the request) before it reads the
    request: `uv` now runs from an empty directory
    (`test_the_runtime_is_installed_once_and_reused`).
  - *The scenarios run on the target's own interpreter.* The archive
    scenario checks the archive's name against the running platform, so
    under Rosetta it must be started with the x86_64 runtime, as on an
    Intel Mac; `build` starts every scenario with the runtime it built from.
  - *A run started by hand carries the branch's head as its commit*, not
    the commit being built, so such a run is found by what appeared since
    the list before the dispatch, never by commit; a tag's push run is
    found by commit.
- **Design details settled while writing (within the plan's bounds).**
  - The workflows check out *the command* from the branch they run on
    (`main`), and the command checks out *the commit's sources* itself into
    a scratch worktree (on a runner under `runner.temp`, a short path). So
    0.2.5, whose tag is older than the command, can be built and released.
  - The release workflow is thin: it runs `release_cli.py publish`, which
    is also how the testing profile is rehearsed from this machine.
  - The on-demand real-model scenario (CLIDIST-118) is the build
    workflow's manual option `run_agent_access`: it rebuilds the preset's
    GitHub targets, stored or not, and stores nothing.
  - The Windows ARM64 OpenSSL step is kept in the build workflow for the
    first run (nothing consumed it in job 159728588878); it goes after a
    build without it has passed.
  - `deploy/aws-cli-downloads/release.sh` is unchanged and still works
    (its tag push now starts the thin release workflow). Reducing it to the
    new command is a follow-up, not done here.
- **RBC-101, one clarification.** Only `release-presets/cli/` exists; the
  loader is product-agnostic (tested with a second product), and
  `release-presets/manage/` comes with the application's adoption (the
  follow-up task), since its preset is the application's open Q-22.
- **The application suite on this branch (2026-12-25, fresh `HOME`,
  `LOG_LEVEL` unset): 1061 passed, 2 failed, both outside this work.**
  `test_service_reinstall.py::test_every_option_reaches_the_verb_through_the_real_command`
  needs port 9000 free, and Docker's backend holds it on this Mac (pid
  16143). `test_terminal_progress_pty.py::test_progress_toolbar_redraws_for_request_llm_and_tool_phases`
  fails the same way on the untouched base checkout (`0a1af5905`) today;
  neither file nor the terminal code differs on this branch. Both are
  reported to the user, not fixed here.
- **2026-12-25, the go-aheads (the user):** the store on AWS (testing, then
  production), committing and merging, and the Windows machine started.
- **The store on AWS.** Testing and production download stacks updated
  (`up.sh --skip-installer-upload`), both role stacks updated, the
  production repository variables rewritten (only `CLI_BUILD_STORE_BUCKET`
  was new; the others were compared first and equal). The first update was
  refused by CloudFormation's property validation: a lifecycle rule with an
  empty `Filter: {}` (found with `cfn-lint`, which now passes on both
  templates); the rule has no filter instead. The store module needed the
  region the deploy scripts use (`AWS_REGION`, else `us-east-1`).
- **A mistake of mine, and its repair.** Two store tests called the command
  without `--repo`, so it worked on the real checkout: their 7-byte fake
  archives were fetched into the real `build/release/b289b181d233/`,
  overwriting the ARM64 Mac archive built the night before, and a round
  trip then uploaded that fake to the *testing* store. The production store
  did not exist yet. Repaired: the fake files removed, the real archive
  rebuilt (new digest `9d17d79e…`, both scenarios green), the testing
  store's object replaced. The tests now take their own repository by
  default (the fixtures set the command's root), and a test asserts it.
- **Stage 8, Windows ARM64 on the UTM machine: built and verified.**
  `scripts/build_machine.py` holds what reaches a machine (the application's
  build imports it; its 22 tests pass unchanged); `run` builds machine
  targets: the commit's tree as `git archive` writes it and the command's own
  files over it, the machine's own Python with `uv` from pip, the result
  streamed back and checked here against its record. `windows-arm64` of
  `b289b181d`: 111,547,620 bytes, sha256 `163fee7c…`, scenarios passed on
  the machine (archive 122.8 s, PowerShell installer 151.2 s), record says
  `machine`. The machine was left as it was (the user's five PATH entries,
  empty scratch, nothing under the profile).
- **Found on the way (each fixed, each with a test).**
  - On Windows `uv` adds a junction named after the request beside the
    runtime; the helper that finds the runtime now skips links of every kind.
  - A standalone runtime keeps `python.exe` at its root, a venv under
    `Scripts/`: the command finds the interpreter in either.
  - The scenario harness started a `.cmd` launcher through `cmd.exe` as a
    list, so Windows quoted its quotes again and a launcher under a path with
    a space was not found; no GitHub runner has a space in its path. It is
    now one command line (`boot_smoke.windows_command_line`). The commit's
    own harness runs on the machine, so the machine script gives its
    scenarios a space-free scratch directory, as the runners have.
  - The result of a machine build was unpacked one level too deep; it is
    unpacked where builds are kept and checked against its record.
- **One setting on the machine.** Windows' 260-character path limit was
  switched off there (`LongPathsEnabled`, one registry value, done from the
  elevated session): the archive's deepest paths cannot be packed with it
  on, and GitHub's Windows runners have it off too. A 262-character path was
  written and read there afterwards.
- **The application suite on this branch (second run):** 1067 passed, 1
  failed (the port-9000 test; Docker holds the port on this Mac).
- **2026-12-25, on GitHub.** Merged to `develop` and `main` (three merges;
  `main`'s own checkout fast-forwarded each time). Four faults showed only
  there, each fixed and tested:
  - `runner.temp` in a job-level `env` (GitHub gives the `runner` context to
    a step only) made the file invalid, and so failed every push that
    carried it (run 51852462017). `actionlint`, which is installed here,
    would have said so; it now passes on both files.
  - The plan step lacked the `id` its outputs named (actionlint).
  - The runner installs AWS CLI version 1 with pip, which knows no pager
    option (run 51852880346); the store's calls work on both versions, and a
    failed call names the CLI's message (run 51853584085 showed the next
    one).
  - Version 1 answers an empty prefix without `Contents`. The plan job also
    checks out the history now, for a commit given by hand.
- **The build workflow on GitHub (RBC-106).** Run 51854352542 on `main`'s
  head: Test, Plan, `linux-amd64`, `linux-arm64`, `windows-amd64`, Record the
  tests, all green; their archives and records are in the production store.
- **The release commit on GitHub.** Run 51854768299 (`workflow_dispatch` for
  `b289b181d`): its Test job failed once on
  `test_terminal_progress_pty.py::test_progress_toolbar_redraws_for_request_llm_and_tool_phases`,
  the test the user fixed on 2026-12-25 (`a69d2f4bb`), which the release
  commit predates; the rerun passed (728 core, 1005 application). Then
  Plan, the three builds (Linux under three minutes each, Windows x64 ten
  and a half), Record. **The production store holds all six archives of
  `b289b181d` with their records and its passed tests:** three built on
  GitHub, `darwin-arm64` and `darwin-amd64` (under Rosetta) on this Mac,
  `windows-arm64` on the UTM machine.
- **The rehearsal (RBC-105).** Run 51858292163, the release workflow by hand
  with `draft`: in 55 seconds it took the six archives from the store,
  verified them, and created the draft GitHub Release `crystal-lattice-cli-v0.2.5`
  with the six assets (sizes equal to the records). It touched no domain.
  Before it could run, the release environment had to admit `main`:
  `cli-release` admitted the version tags only, and a tag older than the
  workflow cannot be started on itself. `configure-github-actions-vars.sh`
  now keeps exactly two rules, the tag pattern and the command's branch.
- **Stage 10 written:** `publish-assets.sh --keep-current` and
  `--current-only`, `release_cli.py publish --no-current` and
  `release_cli.py current`, the release workflow's `current` input; the
  publisher's tests. A watched run now shows its progress and is named when
  it fails. Committed on the task branch, **not merged** until the release
  has run, so that it runs the code that was rehearsed.
- **The release of 0.2.5 is waiting for the user.** Run 51859754820 (the
  release workflow by hand for the existing tag) started at 22:48 UTC and
  its deployment is `waiting`: `cli-release` has a required reviewer (the
  rehearsal's deployment was approved by hand at 22:46 before it ran).
- **2026-12-26, the user approved the deployment; 0.2.5 is released.** Run
  51859754820: released from the store in 57 seconds, then the workflow's
  own check of the public downloads (the cache on its first attempt, the
  download smoke twice, the second with the installation path on the
  runner). Verified from here, independently of the workflow:
  - `latest.txt` names `crystal-lattice-cli-v0.2.5`; the GitHub Release
    `crystal-lattice-cli-v0.2.5` is published and the latest, with six
    assets (https://github.com/dynamicprogrammingsolutions/crystal-lattice/releases/tag/crystal-lattice-cli-v0.2.5).
  - All six public archives were downloaded and their sha256 digests equal
    the store's records; each is served with `immutable` caching and its
    type (`application/gzip`, `application/zip`).
  - The public `install.sh` and `install.ps1` are byte-identical to this
    branch's (the Windows unpack fix), served with the short cache.
- **The public one-line installers on the three systems, each in a place of
  its own (2026-12-26).**
  - macOS (this Mac, `darwin-arm64`): in a fresh home with a path of its
    own, the tool installs into `v0.2.5-darwin-arm64`, the command is
    `~/.local/bin/crystal-lattice`, and `version` answers 0.2.5.
  - Windows ARM64 (the UTM machine): the PowerShell one-liner under a
    profile folder with a 16-character account name and with Windows' path
    limit switched back on for the check; `v0.2.5-windows-arm64`, the
    command under `AppData\Local\Programs\Crystal Lattice\bin`, `version`
    answers 0.2.5 (`win32-ARM64`); 28,827 files, the deepest path 251
    characters and opened through the tool's own Python; **no note on the
    limit**. The machine was left as it was (the limit back off for
    building, the user's five PATH entries, no scratch).
  - Linux (`linux-arm64` container on this Mac, a user of its own):
    `v0.2.5-linux-arm64`, `~/.local/bin/crystal-lattice`, 0.2.5. The
    workflow's check ran the Linux x64 installation path on its runner.
- **A slip of mine on the first macOS attempt, repaired.** I gave the
  installer a fresh home but my shell's path: it installed the bundle under
  the scratch home as it should, and put the command into the first writable
  directory of my path, `/Library/Frameworks/Python.framework/Versions/3.12/bin`
  (a file created at 07:32:04; nothing of the user's was replaced: their
  command is `~/.local/bin/crystal-lattice`, untouched since May). I removed
  that file before the second attempt, which isolated the path too. To know:
  with neither `~/.local/bin` nor `~/bin` on the path, the installer takes
  the first suitable writable directory on the path; a verification of it
  must isolate the path as well as the home.
- **The held-back commits merged** to `develop` and `main` after the release
  (the "current" switch, the environment script, the notes); `main`'s own
  checkout is level and clean.
- **Still open here:** stage 11 (the `container` environment); the "current"
  switch run once against the testing domain; the evidence cells in the
  specification.
- **2026-12-26, for 060 (recorded there in full).** The tool's Windows
  installers of 0.2.5 built (ARM64 on the UTM machine, x64 on a cloud
  machine), run silently for real on both, published unsigned to both
  domains with green smokes; the application's real test with the released
  archive passes on both Windows machines. Two corrections to the
  application's own check and test came out of it (`package-checks/windows.ps1`
  names the bundle's folder as the installer does; `real_cli.rs` compares
  paths as paths). One setting on the UTM machine is worth knowing: its
  user's PATH has four entries, not five; the fifth was an installer's, from
  my December-22 checks, and is gone.

- **2026-12-26 — D-70-10: the application through this mechanism; the
  website and the documentation checked.** The user chose the new
  mechanism for the application's first release (RBC-110) and asked to
  discuss, before proceeding, the website and the documentation linked
  from it.
  - *Fact.* The website (`landing_page/`) offers the tool's two one-line
    installers in the hero and in "Getting started", in both variants;
    they follow `latest.txt`, so they deliver 0.2.5 already. A "Manual"
    tab goes to GitHub's latest release. The tool's Windows installers and
    the application are absent; `src/content/releases/` holds the desktop
    application's metadata only.
  - *Fact.* GitHub's "latest release" becomes the application's once its
    tag is pushed after the tool's, so "latest downloads" on GitHub would
    lead a user of the tool to the wrong release.
  - *Fact.* The tool's installation pages do not offer the Windows
    installer; the manual page goes to GitHub's latest release. Two
    current pages still describe the tag building the release:
    `docs/development/releases.md` (missed by this task's documentation
    table) and the release section of `application/python/README.md`.
  - *Fact.* The application's documentation is not registered in
    `docs_site/packages.toml`, so it is not published; its install section
    is marked "Not implemented". The website's content rule forbids
    offering an installer before it passed its checks on its system and is
    available from the public endpoint.
  - *Suggestion.* Links name the product on the download domain; one
    release-metadata file per product in the website, written by the
    release and checked by the content tests; the application as the
    primary download per platform; the one-line installers kept for the
    terminal; a download list with digests in place of the GitHub link;
    the application's pages registered and linked; the two stale pages
    corrected now. Open: Q-71-1, Q-71-2, 050's Q-50-1, 060's Q-60-7 to
    Q-60-9.
- **2026-12-26, the application on the mechanism (13.1 to 13.5).**
  - *The command.* `desktop/crystal-lattice-manage/scripts/release.py`
    mirrors the tool's: a form of a commit is built by the commit's own
    `build.py`, verified, checked on its system, recorded, and stored under
    `crystal-lattice-manage/<commit>/<target>/<form>/` (the files, the
    build's manifest and the record, the record last); `plan`, `run`,
    `status`, `release`, `publish` and `current` as for the tool.
  - *Found and fixed on the way.*
    - The tree sent to a machine lacked `scripts/build_machine.py` since the
      helpers moved there on 2026-12-25; earlier machine builds had worked
      only because my ad hoc syncs had put the file in the machine's
      workspace. It travels with the tree now.
    - A target directory kept from one build to the next can hold another
      version's files: the first container rehearsal collected a 0.0.0
      package beside 0.2.5's. Only the built version's files are collected.
    - The application's publisher refused every release after the first (it
      checked that the indexes were not published yet); it checks the
      versioned files only now, and learned `--keep-current` and
      `--current-only` (36 offline checks).
    - A clean working tree at the commit was built in place and a container
      build then mounted it. A release build now runs only in a checkout the
      job owns: a runner's own, or a scratch worktree (one per commit; a
      container's own, since it mounts volumes over its folders).
    - Four of the application's unit tests install an archive named for macOS
      on whatever system runs them; on Linux the application refuses it, as
      it should. They name their own system's archive now.
    - This Mac's Rust lacked the Intel target the universal bundle needs; it
      was added to the package's pinned toolchain (1.93.1).
    - 2026-12-27. A build in a clean working tree at the commit was built in
      place and a container build then mounted that tree. A release build
      runs only in a checkout the job owns: a runner's own, or a scratch
      worktree (a container's own, since it mounts volumes over its folders).
    - 2026-12-27. Two builds of one commit that start together shared a
      scratch checkout, and the second read it half made. It is made under
      another name and renamed into place under a lock.
    - 2026-12-27. The Windows machine keeps one directory per check, and its
      script took the first installer whose name began with the product's:
      an older 0.2.4 installer left there in December was installed and
      checked for a 0.2.5 form, and the first form's check passed on it
      because it asserts nothing about the tool. Every destination is cleared
      before a check is sent, and the three scripts run the file the manifest
      describes, at the size it records (cd814ed6e on `main`).
    - 2026-12-27. The tests of the command depended on where they run (a
      runner sets `GITHUB_ACTIONS`); they set what they need now.
    - 2026-12-27. Public CI's "Repository checks" was red on every push
      since the by-commit workflows landed, and "Run application unit
      tests" since the release quick reference was rewritten in the
      morning: the repository's security validator
      (`scripts/check_github_actions_security.py`) still named the old
      release jobs, so the new ones looked unauthorized; the quick
      reference had lost the VS Code task column a test requires; and a
      task file ended in a blank line. None was seen because only the
      release workflows and the application build's own test job were
      watched. All three fixed; the validator now knows the by-commit
      jobs and both release environments.
    - 2026-12-27. The release's runs failed three times before publishing,
      each on a step only the real workflow reaches: (1) the tag was not on
      the origin (below); (2) the verification called `codesign` on a Linux
      runner, and (3) it counted the application bundle as missing in a
      release directory, which keeps files only. The verification names the
      checks a system cannot make, verifies with the command's own
      `build.py`, and takes a mode in which only files are expected. The
      publication then ran from here in its draft mode against the
      production store and GitHub: verified, planned, 29 assets in the
      draft. The domain's part was rehearsed on the testing domain.
    - 2026-12-27. The first real release failed after the review: a tag made
      locally for the publication's dry run was taken as an existing tag, and
      the command dispatched a run for it without pushing it, so the
      workflow's checkout found no tag (run 52099949005). Both commands ask
      the origin now and push a local tag that names the commit (4a2c9bfda).
  - *Outside the repository.* The GitHub environment `manage-release`
    (policies `main` and `crystal-lattice-manage-v*`, one required reviewer);
    both roles updated; the repository variable set.
  - *The candidate release commit is `main`'s head.* Everything the release
    needs is on `main`; the Mac, container and machine forms are built for
    that commit, GitHub builds its two for it, and the tag names it.

- **2026-12-27, the stage of one release pattern (RBC-111 to RBC-119).**
  Written: the generic release specification (requirements without a
  state, as the frontend UI specification is), the tool's and the
  application's applications of it, the cross-product release page, the
  tool's release page, both products' READMEs, the root README. Changed:
  both build workflows start by hand only; `release_checks` in
  `release_base.py` and `plan`'s `release` report, which `release` refuses
  on; `<product>:release:plan|build|publish|current|verify` at the root and
  the tasks; the workflows' inner step renamed `publish-from-store`; both
  release workflows end with the website's metadata (committed to `main`
  when it changed, the site's deployment started by hand there: a push
  made with the workflow's token starts no workflow); the publishers skip
  a file published with the same bytes and refuse others.
  **Application suite 1165 passed**, docs site 20.
- **Found by the real runs, and fixed.**
  - *A build workflow started from a task branch cannot read the store*:
    the role trusts `main` and the version tags only (runs 52155575474
    and 52155581254 stopped at Plan). By design; a platform fact of the
    generic specification now, and the on-demand proof was made from
    `main`.
  - *A copy from the store fails now and then* (two forms in about thirty
    copies named "not in the store" although they were there). The fetch
    is tried three times, and a form that keeps failing is named with the
    reason (`fetch_folder` in `build_store.py`).
  - *A repeated publication always stopped at the metadata*: it carried
    `published_at`, the time of the run. The publisher now reads the time
    of the version's first publication from the published metadata and
    keeps it; shown on the testing domain (29 files recognized, none sent
    again, the time kept).
  - *The tool's driver could not build a local target*: it handed `build`
    a hand-made namespace without `--source`. It takes the options from
    the command's parser now.
  - *The tool's driver built here and on machines and stored nothing*:
    only GitHub's targets reached the store (the application's driver
    stored). It stores now; `9354c35a4`'s two Mac targets were built and
    stored through `cli:release:build`.
  - *A repeated release sent every asset to the GitHub Release again*:
    assets that are there with the same size are left.
  - *The application's plan asked the domain for `…-macos.dmg`*: the
    published name is `…-macos-universal.dmg`; it asks the publisher's
    name now.
- **The evidence of the stage.**
  - A push to `main` builds nothing: `60ff8e2ac` and `96520011a` started
    Public CI only (https://github.com/dynamicprogrammingsolutions/crystal-lattice/actions/runs/52170336423 is green on all four jobs — the
    first green CI on `main` since the by-commit workflows landed — and
    the sites' deployment, https://github.com/dynamicprogrammingsolutions/crystal-lattice/actions/runs/52170336437, for the pages).
  - `manage:release:build -- --targets windows-amd64` of `60ff8e2ac`:
    https://github.com/dynamicprogrammingsolutions/crystal-lattice/actions/runs/52170516769, Test, Plan, Build, Record all green; the plan
    afterwards names what is left and that the version is taken.
  - `cli:release:build` of `9354c35a4`: both Mac targets built here and
    stored by the driver; GitHub's three by https://github.com/dynamicprogrammingsolutions/crystal-lattice/actions/runs/52173919132, with the
    tests record.
  - `manage:release:publish -- --sha cd814ed6e` repeated the
    application's release: https://github.com/dynamicprogrammingsolutions/crystal-lattice/actions/runs/52177153111 — 29 files left on the
    domain, no asset sent, the website already naming the version.
  - `cli:release:publish -- --sha b289b181d` repeated the tool's:
    https://github.com/dynamicprogrammingsolutions/crystal-lattice/actions/runs/52177493415 — six archives left, no asset sent, the website step
    the same.
  - `plan` on real commits: `b289b181d` (the tool) and `cd814ed6e` (the
    application) ready, their tags naming them; `9354c35a4` not ready —
    the store incomplete and "the version 0.2.5 is taken; bump it before
    building".
- **Not shown by a run:** the website step's commit (no release had
  anything to commit); covered by the workflow's test. The sites'
  production deployment of this stage's pages waits for the approval of
  `production-sites`.

- **2026-12-28 — The tool's `container` environment (stage 11, Q-70-3, D-73-5),
  and the application's version in one place (D-73-3).**
  - **One module for every product's container**, as `build_machine.py` is
    for machines: `scripts/build_container.py` (`docker_command`,
    `source_digest`, `image_label`, `image_built_from`, `ensure_image`). The
    application's build calls it for its image now (its three image
    functions became one call; its 31 script tests pass).
  - **The tool's image:** `application/python/scripts/linux.Dockerfile`
    (`python:3.11-slim-bookworm`, uv, curl; 205 MB for arm64, 185 MB for
    amd64). It holds only what the command needs: the runtime an archive is
    built from is fetched by uv for the target, as everywhere else.
  - **The way** (`release_cli.py build_in_container`), the machine way's
    three steps: `docker create` (the caches as named volumes, one per
    architecture) → the tree and the command's files as two `docker cp -`
    streams (`stream_tree`, which the machine way uses too) → `docker start
    --attach` and the exit code from `docker inspect` → `docker cp` of the
    commit's result folder as one stream, unpacked and checked by
    `receive_result`, the machine way's check → `docker rm --force`, always.
    A dry run touches nothing — its test found that the first version
    called Docker and built the image before printing.
  - **Real builds** of `acb2e01c75c4` through `run --profile test --preset
    container` (the testing store, an unreleased commit): `linux-arm64`
    (both Linux scenarios passed there, 12.1 s and 10.1 s) and `linux-amd64`
    under emulation on this Mac (7 min 12 s in all; 20.9 s and 19.7 s). Both
    records name what GitHub's record of the same target names: CPython
    3.11.18 and uv 0.14.0.
  - **Tests:** `test_build_container.py` (11) over `fixtures/fake_docker.py`,
    which answers the calls the way makes and records the streams it
    receives; a preset test for `release-presets/cli/container.json`.
  - **The presets:** `default.json` unchanged — the Linux targets stay on
    GitHub (the user's choice); `container.json` builds them in the
    container and leaves Windows x64 to GitHub.
  - **The application's version:** `package.json` is the place (it is what
    `plan` reads); `src-tauri/tauri.conf.json`, `Cargo.toml` and
    `Cargo.lock` carry the number (their tools need it there) and are moved
    with it by `scripts/bump_version.py` (`npm run manage:release:version`),
    which refuses when the carriers disagree and touches no other entry
    that carries the number (four other crates in `Cargo.lock` share
    0.2.5). The tool already had its script. `REL-037` states the rule for
    every product.
  - **Found before a build, by reading Tauri's code:** the first version
    made `tauri.conf.json` point at `../package.json` (Tauri accepts a path
    to a package.json). Tauri resolves that path against the working
    directory of the process that reads the configuration — Tauri's command
    line, started here from the package folder, and cargo, started from
    `src-tauri` — so the pointer would have failed the build
    (`tauri-utils` 2.10.4, `config.rs`, `PackageVersionVisitor`). The
    bundle's configuration carries the number instead.
- **2026-12-28 — The releases of 0.2.6, and what the real runs found.**
  - **The probe of a Windows machine** (`machine_answers`, shared by both
    products through the driver): the first plan with a Windows target to
    build called the machine "not answering (`true` is not an operable
    program)": the probe ran `true`, which cmd.exe does not have. A login
    with no command asks only whether SSH admits the account; the machine
    answers now. Regression: `test_the_probe_of_a_machine_runs_no_command`
    (fails against the old probe).
  - **The fetch from the machine** (`build_on_machine`): the real build of
    `windows-arm64` built and recorded the archive on the machine, and the
    fetch then asked the machine's `tar` for a folder that had the machine's
    default workspace in front of the finished one twice
    (`C:\crystal-lattice-build\C:\crystal-lattice-build\cli-…`) — the
    dry run printed the right folder, the real run passed the finished
    workspace back through `Machine.path`, which prefixes its own. December
    25's log shows the same failure at the same step; the archive reached
    the store then because it was copied across by hand, which left the
    defect in the command. The folder is built in one call now.
    Regression: `test_the_machine_way_brings_the_result_back_from_the_commit_s_own_folder`,
    over `fixtures/fake_ssh.py` (fails against the old fetch path).
  - **A release started by a tag skipped two steps.** The tool's 0.2.6 was
    the first release that reached the release workflow through its tag
    (run 52337859595, event `push`); the repetitions of 0.2.5 were started
    by hand. On a push the `inputs` context is empty, and "Verify published
    downloads" and "Update the website's release metadata" were conditioned
    on `inputs.draft != true && inputs.current != false` alone: both were
    skipped. The publication itself ran (the GitHub Release, the domain,
    `latest.txt`), and the public smoke was run from here and passed; the
    website kept naming 0.2.5. Both release workflows condition those steps
    on the event now: a tag always verifies and updates the website; the
    two options mean something only by hand. Regression:
    `test_a_release_started_by_a_tag_verifies_and_updates_the_website` (fails
    against the old condition). The release is repeated by hand for the same
    tag, which is the documented way of finishing a release whose run fell
    short: the website step then runs.
  - **The website step then failed on the tool's Windows installers**
    (run 52340134813, HTTP 403): the tool's document on the website lists
    the installers from the domain's index of them, and that index is
    published by the application's release (only a Windows machine builds
    them). The tool's release normally comes first — the application
    carries the tool's released archives — so the tool's document is
    written from the archives alone until the application's release, which
    writes the document again with the installers
    (`fetch_json_when_there`: a missing key is "not there", any other
    failure is the failure). Tests: the `site` test's second half, and
    `test_a_missing_index_on_the_domain_is_none_and_other_failures_are_not`.
  - **The website's commit cannot go to `main` by the workflow** (run
    52341780277: "GH013: Repository rule violations found … Changes must be
    made through a pull request … 4 of 4 required status checks"). The rules
    of `main` are: a pull request with **one approving review**, four status
    checks, the branch up to date; a workflow cannot approve its own pull
    request. The step had never reached its push before (no release had
    anything to commit). The step now pushes a branch
    `release-metadata/<tag>` and opens one pull request per tag (a repeated
    release renews it); the merge is the one step by hand, and it starts the
    website's deployment. The job gives back `actions: write` and takes
    `pull-requests: write`. `REL-035` ("without a step by hand") is
    therefore **in progress** for both products until Q-74-1 is decided.
  - **The application's build on a machine** fell over
    (`ModuleNotFoundError: No module named 'build_container'`): `build.py`
    imports the shared container module since this morning, and the list of
    what travels to a machine did not carry it. The list carries it now, and
    the test checks every module the build takes from the repository's
    scripts, not the one that was missing once.
- **2026-12-28, the afternoon — the website through the domain (Q-74-1,
  D-74-1), and signing both macOS applications (the user's decision)**
  - **The website** (option 1, chosen by the user): the release workflows
    publish the website's two release documents to the download domain
    (`deploy/aws-cli-downloads/publish-website-release.sh`, under each
    product's prefix as `website-release.yaml`, mutable, cached for a
    minute, "changed"/"same" on the last line) and start the website's
    deployment when either changed; the landing page's build fetches both
    strictly before Astro (`landing_page/scripts/fetch-releases.mjs`), and
    keeps the committed files only as the fallback for a domain that does
    not answer. The interim pull-request step is gone; the job's permission
    is `actions: write` again. The role both workflows assume may write all
    three download prefixes: no AWS change. The two documents were first
    published from here with the release's own commands, before the commit
    was pushed — the push touches `landing_page/`, and the site's build
    would have failed on a domain holding nothing. Proven: the site's
    deployment run 52354125609 succeeded, and the live download page names
    the tool's 0.2.6 read from the domain. (A test's synchronous child
    process cannot be answered by the test's own HTTP server — the test's
    child runs asynchronously.)
  - **The keys.** The user named the Issuer ID and the key
    ("Crystal Lattice Fastlane", the `.p8` already in
    `~/.config/crystal-lattice/apple/`); `notarytool history` proved it.
    The three values are in `~/.config/crystal-lattice/apple-release.env`
    (mode 600, outside the repository), following the user's convention
    there. `codesign` uses the keychain's Developer ID key without a
    dialog.
  - **Manage's signing (`signing_environment`)**: the three variables name
    the key; `APPLE_SIGNING_IDENTITY` or the keychain's identity; Tauri
    gets `APPLE_API_*` and the identity. First real run (commit
    `d31b25e29`): the `app` form was signed and **accepted by Apple**, but
    Tauri 2.13 staples nothing and does not notarize the image — Gatekeeper
    still said "Unnotarized Developer ID"; the `app-with-cli` form was
    **refused**: Apple's service unpacks the tool's archive the
    application carries, and found three Tcl libraries in the amd64
    archive unsigned or without a secure timestamp. Consequences, both
    implemented: (1) `scripts/code_signing.py`, shared by both products —
    recognizes code by its bytes, signs what is not signed for
    distribution (libraries with a timestamp, executables with the
    hardened runtime and an interpreter's entitlements), notarizes and
    staples; the tool's build signs the package's code before archiving on
    a Mac with the key (the record names the identity), so **the tool needs
    0.2.7** before Manage's `app-with-cli` can be notarized — 0.2.6 is
    published and immutable; (2) Manage's build finishes the release after
    the bundler: staples the application, makes the image from the stapled
    application without Finder, signs, notarizes and staples it.
  - **Found while making it work**: the packager runs with an isolated
    `HOME`, under which `codesign` finds no keychain ("no identity found")
    — the build names the login keychain (`CRYSTAL_SIGNING_KEYCHAIN`).
    The unsigned application build started before the decision was stopped
    (nothing published), and its Linux container stopped with it.
  - **The sequence that follows from it**: the tool's 0.2.7 first (its Mac
    archives built here with the key named — 64 code files in each signed,
    both scenarios passed on the signed runtime, the record names the
    identity; the version bumped with its script), then Manage's 0.2.6
    from a commit after it, built with the key, so that both its macOS
    forms are notarized. The desktop control app's lane takes the same
    three variables and signs with the keychain's certificate when no
    match repository is named (`release_key_test.rb`).
  - **GitHub could not find the commit** (run 52362856511, "not our ref"):
    the commit was built before it was pushed. `plan` now says so
    beforehand ("the commit is on the origin (GitHub builds it there)",
    blocking) and both drivers stop before starting GitHub
    (`commit_on_origin` in `release_base.py`; tests in
    `test_release_checks.py`, `test_release_driver.py`,
    `test_release_manage.py`). A second run (52363665690) failed on my own
    new test, which asserted a Mac's behavior on GitHub's Linux runner;
    it says now what happens off a Mac. Both cost a rebuild: a release is
    keyed by its commit.
  - **The builds run one after another today** (local, machines,
    containers, GitHub last). The user asked whether they must; they need
    not — only the local builds share what forbids overlap — and agreed to
    make the independent environments run together right after today's
    releases (next change of this task). **Done the same evening, before
    Manage's build, at the user's prompting** ("maybe configurable in the
    preset"): a preset's `parallel` key (both default presets say true);
    `run_lanes` in `release_base.py` — GitHub first and followed last, one
    lane per machine target and per container target, the local targets in
    one lane one after another; a lane's output stays its own and is shown
    under its title; a failure does not stop the other lanes and the
    failures are raised together; each lane stores what it built;
    `-- --sequential` restores one environment at a time (`REL-039`).
- **2026-12-28, the night — the releases on the lanes, and what they found**
  - **The tool's 0.2.7** (commit `be300d0bc180`): built with 64 code files
    signed in each Mac archive; released by its tag (run 52378278308): the
    website's documents were published by the workflow's own step ("the
    website's cli document: changed") and the site's deployment started by
    it (52378639617) — the first release that needed no hand for the
    website. Two earlier attempts of its build failed on GitHub for
    reasons of mine (the commit not pushed; my test asserting a Mac's
    behavior on Linux), and one driver lost the network when this Mac fell
    asleep: `caffeinate` wraps every long build now, and the watch asks
    the run's state before it says "failed".
  - **Manage's build of `d3878ef70`**, all four environments at once:
    GitHub 21 min, this Mac 27 (both Mac forms signed, notarized, stapled
    and stored), the container 15, the Windows machine 22 — 27 minutes in
    all, where the lanes one after another took about 85. Apple accepted
    the `app-with-cli` form (submission `8b31111b`) with the tool's signed
    archive in it. Found on the way: `disk_image_of` called the build's
    `run()` without `cwd` (the test's fake now demands the real
    signature); a notarization upload stalled with no connection for half
    an hour (`notarize` bounds the wait and makes a stalled attempt again);
    the lanes' reported durations were measured to the last lane's end.
  - **Manage's 0.2.6 released** (run 52393953351, 29 assets). Two things
    wrong in the details: (1) the index declared the macOS image "unsigned:
    not checked, which only a Mac can" — the publisher's planner runs on a
    Linux runner. Moving the release job to a macOS runner was the quick
    answer and the wrong one (the runner was never acquired: capacity), so
    it is back on Linux and the build states each Mac file's signature in
    its manifest, which the planner reads where it cannot check. 0.2.6's
    manifests predate that, and its metadata is immutable on the domain
    (the publisher refused a repetition with other bytes, by its rule), so
    **Manage 0.2.7** is built and released for a correct index. (2) The
    tool's Windows installers were not published: they are a separate
    publication (`--kind cli`) of a `cli` form that no release builds
    any more — for 0.2.5 they were published by hand on 2026-12-27. The
    website's tool document lists six archives and no installers now
    (Q-75-1).
  - **The desktop app** built on this Mac from its own lane with the
    release key and no match repository: signed, notarized, stapled —
    "Ready for review: Crystal Lattice Desktop 0.9.0 (1)", DMG
    `Crystal-Lattice-Desktop-v0.9.0-universal.dmg`; Gatekeeper: "accepted,
    Notarized Developer ID" for the image and the universal application
    inside it. The application inside is not stapled on its own (the lane
    staples the image only): for the desktop app's task.


- **2026-12-29, afternoon — build numbers, the target filter, the release
  environment (RBC-128 to RBC-131).** Agreed with the user in the morning
  (D-78-1…3), implemented after their go-ahead ("you can proceed"; builds
  to try the commands, no release). Found on the way: the website's CLI
  document was still written by **Manage's** `release.py site` (`site`
  wrote both documents, and the CLI workflow ran the application's script)
  — the same mis-ownership as the installers were; it is now the tool's own
  (`release_cli.py site`, RBC-131), and each workflow publishes its own
  document only. Facts checked first: since the `v0.2.7` tag, zero files of
  the shipped code changed — so the installers arrive as `0.2.7+2`, the
  build-number case itself. Where `+` was checked: names, tags, `latest.txt`,
  the install scripts (the version is a string to them), NSIS (display only),
  the website's validators; **not yet proven on GitHub** (a release with `+`
  in its tag name and the download page's GitHub link) — the user's release
  carries that proof; the fallback (`-`, a post-release in Python's
  versioning) is one constant (`release_base.BUILD_SEPARATOR`). What a run
  requires: the Apple key for a form signed here and the machine's address
  for a target built on it, complained about before anything is built; a
  dry run and a single `build` stay without (a test builds unsigned); a
  test never reads the developer's files (`CRYSTAL_LATTICE_CONFIG_DIR` is
  isolated in `conftest.py`). The Windows machine's **user name** was not
  recoverable from any file (the earlier values were lost with the first
  compaction); `windows-build.env` holds the host (from UTM) and leaves the
  user for the user to fill in. The desktop's `candidate:start` runs through
  `scripts/with_release_env.py desktop` and requires `MACOS_BUILD_NUMBER`
  (from `desktop-release.env` or the process). Trial build: the
  `darwin-arm64` target of `0.2.7+2` (commit `5ade5bbb5`): built from the
  environment file alone (no `source`/`export`; 64 of 64 code files signed),
  the archive `crystal-lattice-python-runtime-v0.2.7+2-darwin-arm64.tar.gz`
  stored, its package metadata `Version: 0.2.7+2` (what `--version` prints);
  `plan --target darwin-arm64` says the tag `crystal-lattice-cli-v0.2.7+2`
  is free and the version unpublished. The other five targets are the
  user's build; `windows-build.env` needs the machine's user name. Suites: application default run 1,213 passed; the focused release
  suites 222; Manage scripts 40 and publisher offline 39; landing page 56;
  actionlint and the security check clean.

- **2026-12-29, later — the tests out of the build (RBC-132, D-79-1).** The
  user saw where the time went: the build workflows ran the repository's
  tests (CLI 2.6 min, Manage 3.4 min — the same three pytest commands the
  public CI runs on a push to `main`) and recorded the outcome in the store
  (`tests.json`), which `plan`, `release` and `publish` required. Removed:
  the `Test` and `Record the tests` jobs of both build workflows, `store
  tests` and the tests record from `build_store.py`, `release_cli.py` and
  Manage's `release.py`, "the workflow's tests" from every complaint; REL-008
  and REL-015, the product requirements and the docs say a build checks what
  it builds. Kept: each target's scenarios (the archive installs and
  starts), each form's verification and package check — they check the
  thing built, which no other step does. The Windows machine's account name
  was read from this session's first message through the Crystal Lattice CLI
  (`snapshots` → `messages --snapshot`, 1,054 messages of 2026-12-26) and
  written to `~/.config/crystal-lattice/windows-build.env`; `plan` says the
  machine answers.

- **2026-12-29, evening — four commits had not reached the origin.** The
  user's `cli:release:build` (from the develop checkout) started the old
  workflow with its Test job (run 52608200749): the build-number work, the
  `0.2.7+2` declaration, the stage notes and the tests removal were pushed
  while the user pushed `main` too, every push was refused as a
  non-fast-forward, and the "in sync" check printed the origin's hash
  without comparing it with this branch's head — reported as success four
  times. Rebased the four commits onto the user's `main` (one conflict:
  `scripts/release_environment.py`, which the user's other task had taken
  from this worktree and extended for deployment entry points — theirs kept,
  a superset), pushed, and verified by content: `origin/main` and
  `origin/develop` contain this head (`49521e80d`), the develop checkout and
  the Manage worktree are on it, the workflow there has no Test job and the
  version is `0.2.7+2`. **Rule for the sync from now on:** a push counts
  only when `git merge-base --is-ancestor <head> origin/<branch>` says so.

- **2026-12-29, night — the user's first build of 0.2.7+2 (run 52611512835).**
  Two lanes failed. GitHub: `windows-latest` has no NSIS, and the new
  installer step stopped the build ("makensis is not installed") — the
  workflow now installs it (`choco install nsis`) before the build step.
  The machine: "the commit's tree could not be sent" — the tree send
  replayed by hand arrived in 13 s (125 MB), so the lane's session that was
  to make the workspace had failed itself (the machine busy while the other
  lanes built), which nobody saw: the prepare calls captured their output
  without looking at the exit status. Now a session that fails itself (exit
  255) is tried up to three times, a prepare that does not make it is the
  error with the machine's words, and a tree that does not arrive says why.
  Still missing on the machine: NSIS itself (neither Program Files nor a
  Tauri copy; no choco there) — its setup script installs it, or the one
  download it makes; the user's go-ahead asked for.

- **2026-12-29/30, night — 0.2.7-2 released (the user asked me to run it,
  correct what failed, finish the release and see it on the website).**
  - NSIS 3.11 installed on the machine with the user's go-ahead (its
    session is elevated; the setup script's own download via `curl.exe`;
    `Invoke-WebRequest` from SourceForge returns an HTML page — the
    script's comment already knew).
  - The user's second build (run 52616829517): GitHub's three succeeded
    (the NSIS step works); the machine lane stopped at once with "No route
    to host". Nothing on either side: the VM cannot sleep (no sleep state,
    no event), its adapter was up, no SSH connection reached it, and it
    answered minutes later. The lane had given up after 15 s. Now it waits
    up to two minutes for the machine before it prepares anything and again
    before it fetches (CLIREL-045, `3ae30dd96`). The machine lane then
    built windows-arm64 alone in 18 min and stored both forms.
  - A build's runtime was registered in the user's registry on the machine
    (`py -0p` named a Python under the build's workspace): `uv python
    install --no-registry` on Windows (`dec0e8d8b`); the stale key removed.
  - The first publish (`a6346a1b1`, `0.2.7+2`, run 52625233027) failed its
    verification: **the download domain answers 403 for a `+` in a URL**
    (the object is there under `%2B`), while `latest.txt` already named
    `+2` — the one-line installers were broken for a moment. `current
    --version 0.2.7` made the last good release current again at once.
    D-78-1's fallback applied: `BUILD_SEPARATOR = "-"`, the declared
    version `0.2.7-2`, docs and tests (`ef17ec720`); a package's metadata
    spells it `0.2.7.post2`, which `--version` prints (a fact, documented;
    semver reads `-2` as a pre-release — for Manage's and the desktop's
    tasks to weigh). The doc sync of `bump_version.py` keeps a version
    only before `-<digits>` (an archive name `v9.8.7-darwin-arm64` must
    still be replaced).
  - All six targets of `ef17ec720` built and stored in 15 min — the first
    run of the three lanes together without a failure (GitHub 10, local
    11, machine 15). Released by its tag; three runs followed before the
    website's document was published, each fixing one real defect of the
    new `site` step, which had never run in a real release:
    1. "names no current version" — a swallowed read; the read is tried
       three times and the error is carried (`702a6bd44`, `3abd3f9e9`).
    2. The cause: `download_base_url` returned the *domain* by default and
       the *tool's base* in a workflow, and `current_version_at` appended
       `/crystal-lattice-cli/latest.txt` — the workflow read
       `/crystal-lattice-cli/crystal-lattice-cli/latest.txt`. The base is
       the tool's everywhere (`0c342e00a`); Manage's `release.py` had the
       same two readings under `MANAGE_DOWNLOADS_BASE_URL`, fixed likewise.
    3. `publish-website-release.sh` got `--base-url "$cli_BASE_URL"` (and
       Manage's `$manage_BASE_URL`), a variable nothing sets — the usage
       error. Both workflows fixed, and a test reads the four build and
       release workflows for any variable a step names that nothing sets
       (`8fe1e0a0e`).
  - The release of 0.2.7-2 then completed (run 52692288652): the store
    published (six archives, two installers), `latest.txt`, the GitHub
    Release, the verification from outside, `website-release.yaml`
    (`version: 0.2.7-2`, `buildNumber: 2`, 8 files), and the website's
    deployment (run 52692501048) deployed the download page, which lists
    the installers. `npm run cli:release:verify -- --version 0.2.7-2`
    passed here: six archives, the Bash installer installing from the
    domain.
  - The `+2` publication withdrawn: its eight objects on the domain
    deleted and invalidated, its GitHub Release and tag removed. What was
    published for 0.2.7 before remains.
  - The machine after the release: NSIS present; no installation of any
    kind (no uninstall key, nothing under `.local\opt` or `.local\bin`,
    no command on PATH, no service, task, shortcut or registry entry of
    ours); the user's own `~/.crystal` state (a config of 2026-12-22,
    empty runtime and sessions) and the build workspaces under
    `C:\crystal-lattice-build` were left as they are.
  - Pushes: `main` = `origin/main` = `origin/develop`; the user's develop
    checkout holds three local commits of their own ahead of
    `origin/develop` (untouched) and will rebase onto it at their next
    push.

## Decisions recorded

- **D-70-1 — Presets at the root** (`release-presets/cli/`,
  `release-presets/manage/`), one mechanism for both products. *User,
  2026-12-24.*
- **D-70-2 — Rosetta for the Intel target, for now**, chosen in the preset
  (`local`, `via: rosetta`). An EC2 Mac alternative is set up by a
  follow-up task (the facts are below). *User, 2026-12-24.*
- **D-70-3 — A local driver drives a mixed release**, with GitHub as one
  environment among others; the driver's `release` pushes the tag. *User,
  2026-12-24.*
- **D-70-4 — Builds by commit; a tag only releases; "current" separate.**
  *User, 2026-12-24.*
- **D-70-5 — A release tags the commit it was built from.** The archive
  carries the version its commit declares (`pyproject.toml`), and the tag's
  version must equal it. Stamping a version at release time is not done:
  the released archive would not be what was built and tested. The one
  case that needs a rebuild is a version change without a code change.
  *Agent's proposal; confirmed with the plan's approval, 2026-12-24.*
- **D-70-6 — The store is a private S3 bucket per profile**, created by the
  download domain's stack (one more resource and policy there, outputs
  `BuildStoreBucket`), with a lifecycle rule of 30 days. Not GitHub
  artifacts (they expire); not GitHub Releases per commit (a tag per
  build); not the public bucket (anything in it is served). *Agent's
  proposal.* Creating or changing it is an AWS change: it waits for the
  user's approval at execution, testing profile first.
- **D-70-7 — Tests are evidenced by the workflow.** The record of the test
  job is written to the store by the build workflow only after the job
  passed; the release requires it. The local driver does not run the unit
  tests itself.
- **D-70-8 — The first default preset is `mac-first`** (table below), with
  `github.json` keeping today's behavior for anyone without a Mac.
- **D-70-9 — Windows ARM64 is built on the UTM machine**, as the
  application is: the `machine` environment, the machine named by the
  environment variables of the application's build (never in the preset;
  no address in the repository). *User, 2026-12-24.* It needs on the
  machine Python, `uv` and Git for Windows, and no OpenSSL: on the runner
  nothing of the build consumes what the vcpkg step installs (the fact is
  below). The step stays in the GitHub path of the command until the first
  build there shows whether it is needed; then it goes or stays for good.
- **D-70-10 — The application's first release goes through this
  mechanism** (RBC-110): built by commit, stored, released by the tag
  without rebuilding; not by the local publisher from this machine, as
  060's plan said until now. *User, 2026-12-26.* Its plan is Draft until
  first; the user asked to discuss the website and the documentation
  first.
- **D-70-11 — The application's download is the primary**, with one
  primary install path for each OS; the tool alone is on the download
  page. *User, 2026-12-26.* It answers 050's Q-50-1 for every system.
- **D-70-12 — "Record and proceed with all."** The plan of RBC-110 is
  approved on D-70-11 and on the recommendations for Q-60-7, Q-60-8,
  Q-71-1 and Q-71-2 (GitHub builds the x64 forms; 060's M is superseded
  and P dropped; the adoption is tracked here; the release's own part of
  the website and the documentation lands with the release). *User,
  2026-12-26.* The user checks the site and the downloads when they are
  up.
- **D-71-13 — No review before a release.** The required reviewers of the
  `cli-release` and `manage-release` environments are removed: a release
  does not pause for an approval. The environments stay, with their branch
  policies (`main` and the version tags): pushing the tag, or dispatching
  for a tag that exists, is the release's deliberate act. *User,
  2026-12-27, after approving three runs of the application's 0.2.5.* The
  pages that promised the review say so now. RBC-105's and this plan's
  "waits for the review" are superseded by this decision.
- **D-71-14 — The release role lists the application's download prefix.**
  Without the list permission S3 answers a HeadObject for a key that is not
  there with "Forbidden", and the publisher asking whether a version is
  published yet stopped on it (the fifth run). The tool's prefix was
  listed; the application's was not. The template grants it, applied to
  both profiles. *Found by the release; an infrastructure change within
  the task's approved scope.*
- **D-72-1 — Builds are on demand only.** No workflow builds on a push to
  `main`; a build starts through the product's `build` command or by a
  manual run. Twelve pushes on 2026-12-27 started twelve builds of each
  product; three ran at once for commits that differed in task files only.
  *User, 2026-12-27.* Amends RBC-106.
- **D-72-2 — Three steps per product, named `<product>:release:<step>`.**
  `plan`, `build`, `publish`, and `current` as the switch, at the
  repository root; the product comes first, as the existing
  `desktop:…:release:…` and `mobile:…:release:…` scripts have it, and
  because `release:cli:plan` already named the superseded path. The
  application is `manage`, as its tag, preset, workflow and environment
  are. *User, 2026-12-27.*
- **D-72-3 — One generic specification, applied by each product.**
  `docs/development/specifications/release/` holds portable requirements
  without a completion state, as the frontend UI specification does; each
  product applies them in its own specification, with its state. The user
  approved the ownership, the scope, the file set and the overlap with
  `distribution-and-first-run` that were proposed on 2026-12-27.
- **D-72-4 — Where scripts are added and where a release is documented**
  are requirements of the generic specification (RBC-111, RBC-118): a
  product's command lives in its package, what several share at the
  repository level; the npm scripts at the root only; a Release section in
  the product's README, one release page in its development docs, its
  application of the generic specification, a row on the cross-product page,
  and a paragraph in the root README. *User, 2026-12-27.*
- **D-72-5 — The website stays as it is in this stage.** The documentation
  is deployed automatically, as the user prefers; what it follows is Q-72-1;
  the deploy commands must work from any branch or commit. *User,
  2026-12-27.*
- **D-72-6 — Desktop, Mobile and the Website wait.** Their facts and the
  recommendations made on 2026-12-27 are recorded below and applied in
  their own tasks. *User, 2026-12-27.*
- **D-72-7 — The tool and the application are finished on the model now**,
  although the user may review the specifications and ask for changes.
  *User, 2026-12-27.*

- **D-78-1 — The build number is `+N` in the version string.** Standard
  build metadata in semver and a local version in Python's versioning, so
  one value in one place, and the program reports it without generated
  code. If `+` causes trouble in a URL anywhere, it is turned to `-` (a
  post-release in Python's versioning, which also sorts after the
  version). *User, 2026-12-29.* **Turned to `-` on 2026-12-29** (the
  fallback the user chose): the download domain answered 403 for a `+` in
  a URL (the object was there under `%2B`), and the one-line installers
  read `latest.txt`. Consequences, now facts: a package's metadata spells
  `0.2.7-2` as PEP 440 does, `0.2.7.post2`, and `crystal-lattice
  --version` prints that; semver reads `0.2.7-2` as a *pre*-release, which
  sorts before `0.2.7` — a reason for Manage and the desktop to weigh
  before they adopt a build number (their own tasks).
- **D-78-2 — No `complete` command; a target filter instead.** Completing a
  published version is the next build of that version. The filter selects
  targets (not steps); a publication still needs every target of the
  commit. *User, 2026-12-29.*
- **D-78-3 — The environment files are named per program**
  (`cli-release.env`, `manage-release.env`, `desktop-release.env`), with
  the shared concerns (`apple-release.env`, `windows-build.env`) included
  by a line; all under `~/.config/crystal-lattice/`. *User, 2026-12-29.*

- **D-79-1 — A build runs no tests of the repository.** "Building shouldn't
  be mixed up with running tests. When we decided to build, we already made
  sure that the version we are building works. If it's part of a pipeline,
  then tests are included already." The build workflows' test job and the
  store's tests record are removed (the public CI runs the same tests on the
  push); a build checks what it builds. REL-008 and REL-015 follow. *User,
  2026-12-29.*

## Execution plan

Status: Approved (the user, 2026-12-24)

### Design

**The command.** `application/python/scripts/release_cli.py` is the one
entry point (CLIDIST-091, CLIDIST-100): the workflow and the driver call
the same subcommands.

| Subcommand | What it does |
|---|---|
| `build --target T [--sha S]` | checks out the commit's sources into a scratch worktree; prepares the target's runtime with `uv` (the pin per target in one table in this file); runs the existing packer with explicit platform and arch; runs the target's scenarios through the existing `run_distribution_smoke.py`; writes the archive and its record under `build/release/<sha>/<target>/` |
| `store put --sha S` | uploads what was built to the store (archive and record per target) |
| `status --sha S` | what the store holds for a commit, and what is missing |
| `plan --preset P --sha S` | where each target is built and whether the store already has it; prints only |
| `run --preset P --sha S` | the driver: builds the preset's `local` targets here, dispatches the build workflow for the `github` targets and waits, stores everything, prints `status` |
| `release --sha S` | the gate of today's `release.sh` (the tag exists nowhere else, the tree is clean), pushes the tag, watches the release workflow |

`--dry-run` prints the commands on every subcommand that changes something.

**Rosetta.** The packer runs the target's own interpreter (it creates the
environment with it and installs with its pip). For `darwin-amd64` on this
Mac the command installs uv's x86_64 macOS runtime, which macOS runs under
Rosetta; pip then fetches x86_64 wheels. Nothing third-party is compiled
for that target (checked in the Intel runner's log: only the repository's
own pure-Python wheels are built), so no x86_64 toolchain is needed.

**The store.** Layout: `crystal-lattice-cli/<sha>/<target>/` with the
archive and `record.json`; `crystal-lattice-cli/<sha>/tests.json` from the
workflow. Helpers in `deploy/aws-cli-downloads/lib/common.sh` next to the
existing ones (`store_put`, `store_get`, `store_missing`), so the workflow,
the driver and the publisher share them. The role the workflow assumes
already trusts the main branch and the release tags; it gets write and read
on the store's prefix.

**The two workflows.**

- `build-crystal-lattice-cli.yml`: on push to `main`, and by hand (`sha`,
  `preset`, `targets`). Jobs: Test (the three pytest commands of today);
  Plan (reads the preset, emits the GitHub targets as the build matrix);
  Build (one per target: the command, then `store put`); Record (writes
  `tests.json` once every build of the run is stored). Nothing is
  published.
- `release-crystal-lattice-cli.yml`: on a version tag, and by hand (`tag`,
  `profile`, `draft`). Jobs: Release (fetches the commit's archives from
  the store, verifies as RBC-105 says, creates the GitHub Release as
  today's job does); Publish downloads (today's `publish-assets.sh` and
  `smoke.sh`, with the archives from the store in place of the GitHub
  Release's assets). By hand with `profile: test` and `draft: true` it
  rehearses against the testing domain without publishing a release.

**The first default preset, `mac-first`:**

| Target | Environment |
|---|---|
| darwin-arm64 | local |
| darwin-amd64 | local, `via: rosetta` |
| linux-amd64 | github |
| linux-arm64 | github |
| windows-amd64 | github |
| windows-arm64 | machine (the UTM machine) |

`machine` (a machine over SSH: the application's build's variables and
helpers; for this preset the Windows ARM64 VM through UTM) is part of the
release path and comes before it. `container` (linux-arm64 in the Linux
container on this Mac) is the stage after the release if Q-70-3 says so;
until it exists the loader refuses it by name.

**Machines.** The application's build already reaches a machine over SSH
(`build.py`: the `Machine` type, the sync of the workspace, the command run
inside it). Those helpers move to one module that both the application's
build and this driver call, so there is one way to reach a machine; the
application's build is verified unchanged by its tests and one dry run.
The UTM machine needs Python, `uv` and Git for Windows: an inventory when
the user has started it, and whatever setup is missing, once.

**What stays.** The packer, the scenario scripts, the publisher, its smoke,
the domain and its stack, `release.sh`'s gate and tests (its `--watch`
follows the release workflow, which no longer builds).

### Implementation decisions and open questions

- Q-70-1, Q-70-2 and Q-70-3 are answered; D-70-5 and D-70-6 are confirmed
  (all 2026-12-24).
- The release of 0.2.5 needs no tag change (Q-70-1): the tag exists, so
  the release workflow is started by hand with the tag (production,
  published), after one rehearsal with `profile: test`, `draft: true`.
- The npm scripts `release:cli*` keep their names; `release:cli` calls the
  driver's `release`. `test_root_package_json_exposes_cli_release_scripts`
  holds.
- The EC2 Mac lab, and the application on the presets, are follow-up tasks
  (created when their turn comes; not planned here).

### Documentation

| What | Where | Reader |
|---|---|---|
| The preset format, the environments, and how a product reads a preset | `release-presets/README.md` | Maintainers releasing either product |
| The procedure: build by commit, the store, release by tag, "current", the two workflows | `application/python/docs/development/cli-distribution.md` | Maintainers releasing the tool |
| The store in the download domain's stack and its helpers | `deploy/aws-cli-downloads/README.md` | Whoever operates the domain |
| New requirements; CLIDIST-114 and CLIDIST-116 say "where it was built" | `application/python/docs/development/specifications/cli-distribution/requirements.md` and `technical-spec.md` | Maintainers |

### Task checklist

- [x] **RBC-128 — A build number tells builds of one version apart.** The
  CLI's version string may carry a build (`0.2.7-2`: the second build of
  0.2.7; a version without one is its first build). `cli:release:version`
  bumps the version and drops the build; `cli:release:build-number` bumps
  the build. The tag, the archive and installer names, `latest.txt`, the
  program's `--version` and the website's document all carry it; the
  domain's current-version comparison knows a later build is newer. The
  separator is `-`: `+` was tried first and the download domain answered
  403 for it in a URL, so it was turned the same day (D-78-1). The program
  reports `0.2.7-2` as `0.2.7.post2`, Python's spelling of a post-release.
  *User, 2026-12-29 (D-78-1).* **Proven by the release of 0.2.7-2**
  (2026-12-29, the tag `crystal-lattice-cli-v0.2.7-2` on GitHub, the
  archives and installers by name on the domain, `latest.txt`, the
  website's document with `buildNumber: 2`, the production download page);
  the `+2` release that preceded it was withdrawn (its objects, release and
  tag removed).
- [x] **RBC-129 — `--target` selects what a build builds.** `plan` and
  `run` (the `cli:release:plan` and `cli:release:build` commands) take
  `--target NAME` (repeatable); every environment builds only those targets
  of the commit; the store keeps what was built before; publishing still
  requires every target. *User, 2026-12-29 (D-78-2).*
- [x] **RBC-130 — The release environment comes from one file per
  program.** `~/.config/crystal-lattice/cli-release.env`,
  `manage-release.env` and `desktop-release.env` are loaded by their
  program's release commands automatically (nothing already set in the
  process is overridden); the shared `apple-release.env` and
  `windows-build.env` are included by a line. A command that misses a value
  it needs complains before doing anything, naming the variable and the
  file. No `source`/`export` line is needed in the instructions anymore.
  *User, 2026-12-29 (D-78-3).*
- [x] **RBC-131 — The website's CLI document is written by the CLI's own
  tooling**, from the store's records of the released commit, as the
  Manage and desktop documents are by theirs; it carries the build number.
  Manage's `site` command writes the Manage document only.
- [x] **RBC-132 — A build runs no tests of the repository.** The build
  workflows have no test job and write no tests record; the store's
  "complete" means every form is stored with its record; `plan` and
  `publish` no longer name "the workflow's tests". The tests run on the push
  to `main` (the public CI runs the same three commands the build's test job
  ran); what a build checks is what it builds — each target's scenarios, each
  form's verification and package check. *User, 2026-12-29 (D-79-1).*
- [x] 1. The command (2026-12-25): the target table (pins, scenarios,
      runners), `build`, the scratch worktree of a commit, the record; unit
      tests with fakes.
- [x] 2. Local proof on this Mac (2026-12-25): `darwin-arm64` and
      `darwin-amd64` (under Rosetta) built for `b289b181d`, their scenarios
      green here, records written.
- [x] 3. The store (2026-12-25): the stack's bucket, policy and lifecycle
      applied to the testing and the production profile; the role's access in
      both; the repository variable; the module's tests; a real `put` and
      `status` on both.
- [x] 4. Presets (2026-12-25): the directory, `cli/default.json`
      (`mac-first`), `cli/github.json`, the loader and its refusal tests
      (17), the README.
- [x] 5. The build workflow (2026-12-25): runs 51854352542 (`main`) and
      51854768299 (the release commit), every job green; archives and
      records in the production store.
- [x] 6. The release workflow (2026-12-26): the draft rehearsal run
      51858292163 and the release run 51859754820 both green; 0.2.5 is
      published and verified from here.
- [x] 7. The driver (`plan`, `run`, `status`, `release`), tested with
      fakes (2026-12-25); `release.sh` kept as it was.
- [x] 8. Machines (2026-12-25): the machine helpers in one shared module
      (`scripts/build_machine.py`), the application's build verified by its
      tests; the driver's `machine` way with tests using no machine; the UTM
      machine inventoried and made ready; a real `windows-arm64` archive
      built there by the command, its scenarios green there.
- [x] 9. The release of 0.2.5 (2026-12-26): the commit complete in the
      production store (three archives built on GitHub, two on this Mac, one
      on the Windows machine), the rehearsal, the release by the existing
      tag after the environment's review; `latest.txt` names 0.2.5, the six
      public digests equal the store's records, the public installers are
      this branch's.
- [x] 10. "Current" as a switch (2026-12-26): written, tested, merged, and
      run against the testing domain: 0.2.5 published with `--keep-current`
      (`latest.txt` stayed at 0.1.1), then `release_cli.py current
      --version 0.2.5 --profile test` (`latest.txt` names 0.2.5, the smoke
      green). The run found that the released commit's own publisher lacked
      the option; today's publishers are laid over the commit's checkout now.
- [x] 11. The `container` environment (Q-70-3; 2026-12-28): the shared
      helpers (`scripts/build_container.py`, used by the application's
      build too), `linux.Dockerfile`, the driver's way
      (`build_in_container`), eleven tests with a fake `docker`, one real
      `linux-arm64` build of `acb2e01c75c4` in the container (both Linux
      scenarios passed there; stored to the testing store) — and the
      `linux-amd64` one under emulation, below.
- [x] 12. Documentation and specification (2026-12-25): the developer
      page, the domain's README, the presets' README, the scripts' README,
      the technical specification, rows CLIDIST-120 to 125 and the reworded
      114, 116, 118. Their evidence cells name the releases of 0.2.5 and
      0.2.7-2 (filled in 2026-12-30; the rows no longer speak of a test
      result in the store, which a build no longer writes).
- [x] 13. The application on the mechanism (RBC-110). *Draft of
      2026-12-26:* its preset, its builds by commit on this Mac, the UTM
      machine, GitHub and the container, the store beside the tool's, its
      tag's release from the store, the website's and the pages' part of
      the release — done in the Manage task and proven by its releases
      0.2.5, 0.2.6 and 0.2.7 by commit (the last on 2026-12-28).

### Requirement verification

| Requirement | Evidence |
|---|---|
| RBC-101 | The loader's unit tests: each preset file loads; a missing target, an unknown environment and a doubled one are refused naming the line; both product directories load with the same loader |
| RBC-102 | The same command's invocation in the build workflow, in the driver's local plan and on the machine (asserted in the workflow tests and the driver's tests); a real `darwin-arm64` and a real `darwin-amd64` archive built on this Mac by it, with the Rosetta record saying so; a real `windows-arm64` archive built on the UTM machine by it |
| RBC-103 | Done 2026-12-25: both stacks expose `BuildStoreBucket` (testing first); `store put` and `store status` for real on both; no distribution has the store as an origin (the stack's test). Its not being served was not probed with a URL |
| RBC-104 | The command's tests: a failing scenario leaves no record; the real builds of stages 2 and 8 with their scenario results in the records |
| RBC-105 | Done 2026-12-26: the rehearsal by hand with `draft` (run 51858292163: one job, no build, the draft release with six assets in 55 seconds); the refusal of an incomplete commit is tested with fakes (`test_release_refuses…`, `test_publish_refuses…`), not on GitHub, since the first complete commit was the release's; the real release run 51859754820, by hand for the existing tag |
| RBC-106 | Done 2026-12-25: the workflow tests; the push to `main` (run 51854352542) built and stored its three GitHub targets with the test record and released nothing; a dispatch for the release commit (run 51854768299) did the same |
| RBC-107 | The publisher's tests for the option that keeps `latest.txt` and for the command that sets current; one run of each against the testing domain, 2026-12-27: 0.2.5 published with `--keep-current` (`latest.txt` stayed at 0.1.1), then `release_cli.py current --version 0.2.5 --profile test` (`latest.txt` names 0.2.5, the smoke green). The run found that a tag older than the option was switched by that tag's own publisher; today's publishers are laid over the commit's checkout (4f638b03b) |
| RBC-108 | Done 2026-12-26: the GitHub Release of `crystal-lattice-cli-v0.2.5` with six assets; all six public archives downloaded, digests equal to the store's records; `latest.txt` names 0.2.5; the workflow's download smoke passed (run 51859754820) |
| RBC-109 | Written and current as of 2026-12-27: the CLI distribution developer page (the by-commit procedure, presets, the store, the switch); the tool's README (`Making A CLI Release`, `GitHub Release Workflow`) and the release quick reference, which still described a tag that builds until today; the presets README; both publishers' READMEs; the OIDC role's scripts; the distribution specification's rows |
| RBC-110 | Proven 2026-12-27 by the application's 0.2.5: built by commit in four environments through `release-presets/manage/default.json`, stored complete, tagged, released from the store by run 52124394049 (GitHub Release with 29 assets; the production domain's `latest.json` names version 0.2.5 and `cd814ed6e`); the website's Download page and the first step of Getting started offer it from metadata the release wrote. Items 13.1 to 13.10 above |

### Additional implementation verification

- The whole path once against the testing profile before production: a
  build stored, a draft release created, the testing domain updated and its
  smoke green.
- The Rosetta archive is installed and started by the real one-line
  installer on an Intel macOS system if one is at hand; otherwise its
  record says it was built under Rosetta and 060's verification on the
  three systems covers the rest.
- After the merge: the push to `main` starts the build workflow for the new
  head, and the release workflow is not started by it.

## Execution plan: the application on the mechanism (RBC-110)

Status: Approved on 2026-12-26 by the user's "record and proceed with all",
given after the discussion: on D-70-11 for the website, and on the
recommendations for what was left open (Q-60-7, Q-60-8, Q-71-1, Q-71-2).
The user checks the site and the downloads when they are up and may ask
for changes.

### Design

**The tool's three steps, with the application's own build.** A form (a
target in one of its two forms) is built from a commit's sources by
`desktop/crystal-lattice-manage/scripts/build.py`, checked on its system,
and stored under the commit. The tag then releases the commit's ten forms
from the store without building. "Current" (`latest.json`) is a switch of
its own.

**One command**, `desktop/crystal-lattice-manage/scripts/release.py`. What
is not the product's comes from the tool's mechanism: the scratch checkout
and the GitHub and workflow helpers of `release_cli.py`, the store's calls
of `build_store.py` (given a prefix), the preset loader. What is the
product's lives here: the targets and forms, the build, the checks, the
record, and the release directory the publisher takes.

| Subcommand | What it does |
|---|---|
| `build --target T --form F [--sha SHA]` | Checks the commit out. For `app-with-cli` on Windows it builds the tool's installer first (the form `cli`, from the tool's released version). Runs `build.py build`, then `build.py verify`, then the package check of that system. Writes the record: the manifest, the commit, the environment, the checks. Nothing is written when a check fails. |
| `store put`, `get`, `status` | The form's files and record under `crystal-lattice-manage/<commit>/<target>/<form>/` of the store's bucket; the workflow's `tests.json`. |
| `plan`, `run`, `status` | The targets GitHub builds and that are not stored; the dispatch of the build workflow; what the store holds. |
| `release` | The tag of a commit whose ten forms are stored. It starts the release workflow and builds nothing. |
| `publish` | In the workflow: fetches the ten forms, verifies each against its record and with `build.py verify`, lays out the release directory, makes the GitHub Release, and calls the local publisher (`publish-assets.sh --kind manage --allow-unsigned`). |
| `current` | Sets, keeps or clears `latest.json`, through the publisher. |
| `site` | Writes the website's release metadata from what the domain serves. |

**Where each form is built** (`release-presets/manage/default.json`):
`macos` on this Mac; `windows-arm64` on the UTM machine (`build.py`'s own
machine build, the machine named by the system's environment variables);
`linux-arm64` in the Linux container on this Mac (`build.py`'s own);
`windows-amd64` and `linux-amd64` on GitHub, in the build workflow.

**A form counts when** `build.py verify` passes and the package check of
its system passes where the form was built: on the Mac, `package-check.py
macos`; on the Windows machine, `package-check.py windows` from this Mac;
in the container, `package-check.py linux`; on a runner,
`package-checks/windows.ps1` or `linux.sh`.

**The workflows.** `build-crystal-lattice-manage.yml`: a push to `main`, or
a dispatch with `sha`, `preset`, `targets` and `cli_version`; Test, Plan,
one Build job per GitHub target (its forms in sequence, each through
`release.py build`), Record. `release-crystal-lattice-manage.yml`: a tag
`crystal-lattice-manage-v*`, or a dispatch with `tag`, `draft` and
`current`; `Release from the build store` in the environment
`manage-release` (that tag pattern and `main`; no required reviewer since
D-71-13),
then `Verify published downloads` with `smoke.sh`. `manage-release.yml` is
replaced by the two.

**The store.** The tool's bucket, under the prefix
`crystal-lattice-manage/`. The GitHub role gets that prefix: a second
parameter of the role template, applied to the testing profile first and
then to production.

**The bundled tool.** `app-with-cli` carries the tool's released version,
0.2.5. `build.py` pins the released archives from the public domain and
records their digests; on Windows the installer of the tool alone is built
from the released archive first and is not published again.

**The version.** The application's package says 0.2.5 in the commit that is
built.

**The release's order.** Everything the release needs is on `main` first,
so that GitHub and this Mac build the same commit: `main` is fast-forwarded
to it. GitHub builds its two targets on the push. The Mac, the UTM machine
and the container build theirs for that commit. Then the tag; the workflow
publishes to production without a pause (D-71-13) and checks the public
files. The website and the pages follow in the next change, which
deploys them.

**The website** (D-70-11). The application's download is the primary, with
one primary install path for each OS: the installer with the tool, in a
Download page reached by the hero's primary button, with every system
listed and the one the browser names offered first. The tool alone is on
that page: the two one-line installers, the Windows installer, and the
archives with their digests. "Getting started" installs through the
Download page. Links name files on the download domain; none goes to
GitHub's latest release. One release-metadata file per product in the
site, in the style of the desktop application's, written by `release.py
site` after a publication and checked by the site's content tests. The
application's installers appear when they are on the public domain, as the
site's content rule says.

**The documentation.** The application's pages lose "Not implemented"
where the release delivers it, say that the packages are not signed, and
are registered on the documentation site. The tool's installation pages
offer the Windows installer and link the domain's files. The two pages
that still describe the tag building are corrected.

### Implementation decisions and open questions

- The website's metadata is a file in the repository, written after the
  publication: the site stays a static build that reads nothing at build
  time, and the file is reviewed like any other change.
- The Download page shows every system; it does not hide the others when
  one is recognized.
- The application's release keeps the checks a publication from this
  machine had: the publisher's (every file against its manifest, both
  forms of every target, no overwrite) and the smoke.
- No signing in this release (D-60-2 of 060); the pages say so for this
  release.
- Open: nothing that blocks execution. The user's check may change the
  site's wording and layout; that is a later change, not a reopen.

### Documentation

| What | Where | For |
|---|---|---|
| The application's release by commit, command by command | `desktop/crystal-lattice-manage/docs/development/releases.md` | Whoever releases |
| The application's preset | `release-presets/README.md` | Maintainers |
| The store's second prefix, the two workflows, the environment | `deploy/aws-manage-downloads/README.md`, `deploy/aws-cli-downloads/README.md` | Whoever publishes |
| The by-commit path in the quick reference and the tool's README | `docs/development/releases.md`, `application/python/README.md` | Maintainers |
| Installing the application; the unsigned note | `desktop/crystal-lattice-manage/docs/index.md` and its pages | Users |
| Installing the tool with its Windows installer; the domain's files | `application/python/docs/installation*.md`, `README.md` | Users |
| The Download page and the metadata | `landing_page/` (content, tests, content specification) | Users |
| The requirements | the CLI distribution and the first-run specifications | Maintainers |

### Task checklist

- [x] 13.1 (2026-12-26) The version 0.2.5 in the application's package (it
      was already, in all four files).
- [x] 13.2 (2026-12-26) The preset `release-presets/manage/default.json`,
      with its loader test.
- [x] 13.3 (2026-12-26) The store's prefix `crystal-lattice-manage/`: the
      application's command stores under it with the store module's calls;
      the role's second prefix, the application's tag pattern and its
      environment, applied to the testing and the production profile and
      read back from both roles; the repository variable
      `MANAGE_BUILD_STORE_BUCKET` set.
- [x] 13.4 (2026-12-26) `release.py`: `build` in the four environments,
      `store`, `plan`, `run`, `status`, with 18 tests using the tool's fakes.
      Proven for real: both Mac forms (built, verified, checked on this Mac),
      one Windows ARM64 form on the UTM machine (built there, checked there
      through the wrapper), both Linux ARM64 forms in the container (the
      rehearsal; checked there). GitHub's path waits for the run.
- [x] 13.5 (2026-12-26) The two workflows (actionlint clean, a test reads
      them); the environment `manage-release` with the tag pattern, `main`
      and the required review; `manage-release.yml` removed and the tests
      that read it pointed at the build workflow.
- [x] 13.6 (2026-12-27) `main` at the release commit `cd814ed6e`; the ten
      forms built and stored: the Mac's two (checked here), the container's
      two (checked in it), the machine's two (checked there, with the
      corrected check), GitHub's `windows-amd64` and `linux-amd64` two
      (checked on the runners); the store reported complete with the tests
      record passed (build run 52096119675).
- [x] 13.7 (2026-12-27) `release`, `publish`, `current`, `site`; 21 tests
      with the tool's fakes.
- [x] 13.8 (2026-12-27) The release. The tag
      `crystal-lattice-manage-v0.2.5` names `cd814ed6e` on the origin; the
      release run 52124394049 passed both its jobs ("Release from the build
      store", "Verify published downloads"). The GitHub Release is public
      with 29 assets (the fourteen files, their digests, the metadata). The
      production domain: `latest.txt` names the tag; `latest.json` says
      version 0.2.5, `source_commit` `cd814ed6e`, `cli_version` 0.2.5,
      fourteen files of both forms and five systems, and what is unsigned;
      one file downloaded independently of the workflow matched its digest.
      Before it passed, four runs failed (each on a step only the real
      workflow reaches: the tag not on the origin; `codesign` on Linux; the
      bundle counted missing in a release directory; the publisher not told
      the release was allowed to be unsigned), and a fifth on the role's
      missing list permission (D-71-14). Rehearsed on the testing domain
      with the fourteen real files: the publisher's four steps, and its
      smoke with every size and digest.
- [x] 13.9 (2026-12-27) The website, on `main` (48ed8717b): `/download` (a
      `downloads` section and `Downloads.astro`), the hero's primary action
      to it, the first step of "Getting started" on both variants installing
      the application (five `manual` methods), the token
      `$release:<product>:<target>:<form>[:<kind>]`, `release.py site`, 17
      content tests, both variants build. The metadata files were written
      by `release.py site` from what the two domains serve. The staging
      site deployed; the production site and the documentation wait for the
      review of `production-sites` (run 52124958059), a rule of the site's
      deployment that was not changed.
- [x] 13.10 (2026-12-27) The documentation: the application's install
      section and its by-commit procedure, its README's status, the
      publisher's README (36 checks, the two switches, the workflow), the
      presets README, the specification's "Where the truth is built", the
      documentation site's registry and navigation (built; its 20 tests
      pass), the landing page's content specification and content system,
      the tool's README and the release quick reference (both corrected to
      the release by commit), and the pages that promised a review (they
      say a release does not pause, D-71-13).
- [x] 13.11 (2026-12-27) The evidence in this file, in 060 (PBL-103 done;
      PBL-105 released, left for the user's verification of the downloads)
      and in 050 (WEB-101 and WEB-103 done).

### Requirement verification

| Requirement | Evidence |
|---|---|
| RBC-110 | The command's tests with fakes; the ten records of the release commit in the store, each with its checks; the GitHub build runs of that commit; the release run |
| PBL-105 (060) | The GitHub Release with its files; every public file equal to its record; `latest.json`; the smoke; the tag on the commit built |
| WEB-101 and WEB-103 (050, the release's part) | The Download page built for both variants with the metadata; the content tests; the application's pages on the documentation site |

### Additional implementation verification

- The whole path once against the testing profile: the forms stored, a
  publication with `--no-current`, then `current`.
- Each application installer installed and started once more from the
  public domain, on the Mac, the UTM machine and a container.

## Supporting details

- **Fact — today's workflow** (`.github/workflows/release-crystal-lattice-cli.yml`):
  tag `crystal-lattice-cli-v*` and dispatch (`run_agent_access`); jobs Test
  (three pytest commands), Build (matrix: linux-amd64 `ubuntu-latest`,
  linux-arm64 `ubuntu-24.04-arm`, darwin-amd64 `macos-15-intel`, darwin-arm64
  `macos-15`, windows-amd64 `windows-latest`, windows-arm64 `windows-11-arm`;
  Python request `3.11`, for Windows ARM64 `cpython-3.11-windows-aarch64-none`;
  OpenSSL for Windows ARM64 from the runner's vcpkg), publish (the GitHub
  Release), publish-downloads (`publish-assets.sh`, `smoke.sh`). Its tests
  are 27 in `application/python/tests/test_cli_download_release_scripts.py`.
- **Fact — what exists and is reused.** `build_runtime_archive.py` builds
  the current platform's archive with a supplied runtime or one it prepares
  with `uv`; `run_distribution_smoke.py` runs the scenarios (`archive`,
  `default-install`, `powershell-install`, `agent-access`,
  `source-install`), reached by npm `test:cli:*`; `release.sh` is the local
  gate with `--push-tag --watch` (12 tests); `publish-assets.sh
  --assets-dir` validates and publishes all six archives with the installers
  and `latest.txt`; `promote-github-release.sh` publishes a GitHub Release's
  assets to a profile; the packer is
  `scripts/build_crystal_lattice_python_runtime_package.py`
  (`--platform`, `--arch`, `--python-runtime`, `--version`).
- **Fact — the role's trust.** `github-oidc-role.yaml` trusts the
  configured GitHub environment, the tags `crystal-lattice-cli-v*` and
  `crystal-lattice-desktop-v*`, and `refs/heads/<GitHubBranch>`. A build
  workflow on that branch can already assume the role; only its policy
  needs the store.
- **Fact — the Intel build compiles nothing of third parties.** Job
  159728658974 (darwin-amd64, run 51437551585): the only "Building wheel"
  lines are the repository's own projects.
- **Fact — nothing in the Windows ARM64 build consumes OpenSSL.** Job
  159728588878 (windows-arm64, the same run): after the vcpkg step, every
  line that mentions OpenSSL belongs to that step's own output or to the
  variables it exports; no third-party wheel is built; the packer and the
  build entry point never read `OPENSSL_DIR` or `VCPKG_*`. The step was
  added on 2026-09-13 ("Build Windows ARM OpenSSL"), when a dependency
  evidently had to be compiled; none is today.
- **Fact — the UTM machine on 2026-12-24.** Off (it did not answer a
  ping); the user starts it. What it has for the tool's archive (Python,
  `uv`, Git for Windows) is inventoried when it runs.
- **Fact — this Mac.** Rosetta runs x86_64 code; `uv` 0.12.22; Docker
  24.0.7. uv names runtimes `cpython-3.11.<n>-macos-<aarch64|x86_64>-none`.
- **Fact — machines in the application's build.** `--machine
  user@host[:port]`, or `CRYSTAL_LATTICE_<SYSTEM>_BUILD_{HOST,USER,PORT,KEY,
  WORKSPACE}`, or `CRYSTAL_LATTICE_BUILD_MACHINE`; workspaces
  `C:\crystal-lattice-build` and `$HOME/crystal-lattice-build`; the lab
  `deploy/aws-build-lab` (`up.sh`, `run.sh`, `down.sh`; Linux and Windows).
- **Fact — EC2 Mac (for the follow-up task).** A Mac instance runs on a
  dedicated host with a 24-hour minimum allocation, so a day costs the same
  however long it is used; by recollection roughly $16 for an M1 host-day
  and $26 for an Intel host-day, to be read from the Price List API before
  anything is created. The account's Mac host quota may be zero by default.
  The M1 host gives native ARM64 (and Intel under Rosetta); only the Intel
  host gives a native Intel archive.
- **Fact — the scenarios per target in today's matrix.** The
  extracted-archive smoke on all six; the Bash installer smoke on all but
  `windows-arm64` (no Bash installer there); the PowerShell installer smoke
  on Windows.
- **Decision of the user, 2026-12-23, still in force.** No release run
  requires a real model call (CLIDIST-118): the hosted smoke stays on
  demand.

## Completion notes: the application on the mechanism (RBC-110)

**Outcome.** Crystal Lattice Manage 0.2.5 is released by commit: built
where `release-presets/manage/default.json` says (the Mac here, Windows
ARM64 on the UTM machine, Linux ARM64 in the container, the two x64 targets
on GitHub), each form verified and checked on its system, recorded and
stored under `cd814ed6e`; tagged `crystal-lattice-manage-v0.2.5`; released
from the store by run 52124394049 (GitHub Release with 29 assets; the
production download domain, with the workflow's smoke passed); the website's
Download page, the first step of Getting started and the documentation offer
it from metadata the release wrote. Both release environments publish
without a review (D-71-13).

**Requirement evidence.** RBC-101 to RBC-109 were closed earlier (the
tool's 0.2.5, 2026-12-26, and the switch on the testing domain, 2026-12-27);
RBC-110 by the application's 0.2.5 above (items 13.1 to 13.11 and the
verification table).

**Verification performed.** 82 tests of the mechanism, 48 of the
application's scripts and 21 of its command, the documentation site's 20,
the website's 17 content tests, both site variants built; the real runs:
the ten forms built and checked in four environments, the store complete,
the publication rehearsed on the testing domain with the real files, the
draft publication from this machine, the release run, and the production
pages read from their public addresses.

**Plan deviations and findings.** The release took six runs; each failure
was in a step only the real workflow reaches, each is fixed with a
regression test, and the built forms and the tag were never changed (the
command is today's tooling): the tag decided by the origin; the
verification portable (no Mac-only tools elsewhere) and in a mode for a
release directory; the publisher told what the release was allowed and
which commit it is of; the role listing the application's prefix
(D-71-14). The candidate commit moved four times before it was built for
the last time (the unit tests on Linux; tests independent of the runner;
the check that ran a stale installer; the half-made checkout of two builds
starting together).

**Unresolved or deferred.** PBL-105 of the first-run task waits for the
user's check of the published installers on their own systems (the package
checks passed on files of equal digests when they were built). The main
plan's stage 11 (the tool's `container` build environment) is not done. The
rule that requires a review of the production site's deployment
(`production-sites`) was left as it was.

## Supporting details: the other products, for their own tasks

Recorded 2026-12-27 from the workflows, the Fastfiles and the npm scripts as
they are (facts), with the recommendations made in the discussion. Applied
when each product adopts the pattern (D-72-6).

**Desktop (`desktop/crystal-lattice-control-desktop-rn`).** *Facts:*
`desktop-release.yml` starts by hand on `main` only; one job verifies,
signs and notarizes the universal DMG with App Store Connect keys and match
(secrets), and keeps it as a workflow artifact named by the run; a second
run publishes that candidate by its run id. The marketing version is in
three disagreeing places (the project says 1.0, the scripts default to
0.9.0, `package.json` says 0.0.1) and no script bumps it. The build number
is an environment variable, else the GitHub run number, else 1. Xcode is
pinned to 26.1.1. *What the model is missing:* the version and the build
number declared by the commit in one place; a build by commit in the store
(the signed DMG, its manifest, the notarization ticket, the Xcode version)
instead of an artifact by run; a publish job bound to an environment; a
build dispatched for a commit from any pushed branch.

**Mobile (`mobile/crystal-lattice-control-rn`).** *Facts:* `ios-testflight.yml`
starts by hand on `main` only, in the `testflight` environment; one job
builds the signed IPA and uploads it in the same run when asked. The
marketing version is in the Xcode project and bumped by a one-line script;
the build number is chosen while building — `max(GitHub run number, the
latest TestFlight build of the version + 1)`, read from App Store Connect —
so one commit builds twice with two numbers. Nothing is kept unless it is
uploaded. Xcode is pinned to 26.6 (the desktop's workflow says 26.1.1).
There is no Android workflow. *What the model is missing:* the build number
declared by the commit (Apple refuses a second upload of the same version
and build); build and upload as two steps; the store by commit; a publish
that waits for Apple's processing (the only check of the destination a
store product has); release notes from one source (the tag's annotation)
instead of an ad-hoc input; "current" has no meaning on TestFlight, and
the App Store submission is a step of its own or out of scope (Q-72-3).

**Website (`landing_page`, `docs_site`, `deploy/aws-static-sites`).**
*Facts:* `deploy-static-sites.yml` deploys on a push to `main` that touches
the sites or the docs, and by hand for the head of `main`; production waits
for the `production-sites` review. *Recommendations (not adopted; the
website stays as it is in this stage, D-72-5):* a commit is the identity
(no version, no tag); build once and store, so staging and production
deploy the same bytes; two named targets instead of "current"; nothing
deploys on a push; the commands work from any worktree for any pushed
commit; a product's release ends with the site showing it; a commit
marker in the built pages tells which commit each target shows.
*Questions:* Q-72-1 (what the automatically deployed docs follow) and
Q-72-2 (production from a commit not on `main`; whether the approval
stays).
- **D-73-1 — The website and the docs: automatic from `main`, and
  publishable from any branch.** They deploy on a push to `main` that
  touches them, staging and production both; they can also be published
  from any branch, to production or to staging alone; nothing waits for an
  approval. This answers Q-72-1 and Q-72-2. The commands for the second
  part are the website's own task; the approval is removed now (D-73-2).
  *User, 2026-12-27.*
- **D-73-2 — No review before a site deployment.** The `production-sites`
  environment's required reviewers are removed; its branch policy stays.
  Done 2026-12-27 with `PUT repos/…/environments/production-sites`
  (`reviewers: []`): the environment's rules are `branch_policy` only, as
  the three others'.
- **D-73-3 — A product declares its version in one place and bumps it with
  one script.** Which place is the product's choice (the recommendation
  for the Apple products is the Xcode project). This answers Q-72-3.
  *User, 2026-12-27.*
- **D-73-4 — The specifications are reviewed.** The user read the three
  release specifications on 2026-12-27 and asked for no change. *User,
  2026-12-27.*
- **D-73-5 — The tool's `container` environment is built, as the template
  for the other products; the active preset stays on GitHub.** "Build the
  tool's container environment to make it complete and used as a template
  for other products, but in the active preset, use github." So:
  `release-presets/cli/default.json` keeps the Linux targets on GitHub;
  `release-presets/cli/container.json` builds them in the container. This
  closes Q-70-3. *User, 2026-12-28.*
- **D-74-1 — The website learns of a release through the download domain.**
  "I choose the option 1." The release publishes the website's two release
  documents to the domain and starts the website's deployment; the website's
  build fetches them. Nothing is committed, no pull request, no bypass; the
  rules of the `main` branch stay as they are. Closes Q-74-1. *User,
  2026-12-28.*
- **D-75-1 — Both macOS applications are signed and notarized with one key,
  the App Store Connect team key; the tool's archives hold code signed for
  distribution.** "I want notarization for both MacOS App (desktop and
  manage as well)." The key is the one the desktop workflow already used
  ("Crystal Lattice Fastlane"), placed by the user's convention under
  `~/.config/crystal-lattice/`; a release on this Mac needs the key only —
  no match repository where the keychain holds the certificate. *User,
  2026-12-28.*
- **D-77-1 — The tool's Windows installers are the tool's release's own.**
  "For the CLI both PowerShell one-liner and the setup.exe should be
  available, and built when we release the CLI. I don't really understand
  how they would be owned by the manage app." So: the installer sources
  moved from the management application's package into the tool's
  (`application/python/scripts/windows-installer/`), its build compiles the
  installer beside each Windows archive, its store keeps it, its release
  publishes it, and the application lost the `cli` form and its `--kind
  cli` publication. Closes Q-75-1. *User, 2026-12-29.*
- **2026-12-29 — the user runs the next releases themselves, for now, to
  see where the time goes** ("I want to run release myself instead of you
  running, that you would run anyway because something was updated" — "I
  asked it now … because I want to see why it takes so much time, but it's
  not a rule"). The agent names what is due and hands over the commands;
  where the time goes is written in the implementation notes below.
- **D-75-2 — The environments that share nothing build together, as a
  preset's `parallel` says; both default presets say so.** "Did you update
  the build script to build things in parallel (at least what consumes
  independent resources like the GH actions, windows machine and the AWS,
  maybe configurable in the preset?" — "Ok" to doing it before the
  application's release. *User, 2026-12-28.*

## Execution plan: one release pattern for every product (RBC-111 to RBC-119)

Status: Approved (the user, 2026-12-27: "create the specifications and the
task changes, and resume the work previously suspended. Also finish the
work with CLI and Manage using the agreed model … remove any redundant
build trigger from the github actions.")

### Design

**The pattern.** Every product releases in three steps. `plan` looks and
checks everything the release will require; `build` makes the commit's
forms where a preset says and stores them (it starts GitHub's part and
waits); `publish` is the deliberate act: the tag, then the workflow that
releases from the store, checks the public downloads and updates the
website's release metadata. `current` stays a switch. At the repository
root each step is an npm script named `<product>:release:<step>` and a
VS Code task; each command ends with one line of JSON.

**The verbs people use, and the plumbing.** People use `plan`, `build`,
`publish`, `current`. The rest is plumbing for the workflows and the
machines and leaves the quick reference: `build` (one form), `store …`,
`targets`, `status`, `run` (what the `build` script calls), and the step
the release workflow runs, renamed `publish-from-store` so that "publish"
means one thing for people. `site` (the website's metadata, for both
products) moves from the application's command to the shared
`release_base.py`, and both commands offer it.

**`plan` as the preflight.** `release_checks` in `release_base.py` gathers
the same facts for both products and `plan` reports them: the store
(every form, the tests record), the tag (free, naming this commit, or
naming another), the version on the download domain (published? current?
a newer one current?), the machines a build would need (do they answer?),
the tools of this machine for what is left to build, and the origin.
`release` (the `publish` script) runs the same checks and refuses on the
ones that block: an incomplete store, a missing test record, a tag that
names another commit.

**The workflows.** Both build workflows lose their `push` trigger; a build
starts by the `build` script's dispatch or by hand. Both release workflows
gain a last step: the website's release metadata, written from what the
domains serve and committed to `main` when it changed (which starts the
site's deployment). `main` is not protected; the job already has
`contents: write`.

**The publishers.** "A version is immutable" becomes "the same bytes are
skipped, other bytes are refused": before uploading, each versioned file
that is already published is compared by size and digest. The tool's
publisher had no such check (it overwrote); it gains the same rule for the
six archives.

**Out of scope here:** Desktop, Mobile, the Website (the section above),
the basis of the automatic docs deployment (Q-72-1), the `production-sites`
approval.

### Implementation decisions and open questions

- *Decided:* the npm name is `<product>:release:publish` for the command's
  `release`; the command's inner step is `publish-from-store` (D-72-2).
- *Decided:* the website's metadata is written by the release workflow of
  either product, from what the domains serve, so a release ends with the
  site naming it without a step by hand (RBC-117).
- *Open, not blocking:* Q-72-1, Q-72-2, Q-72-3.

### Documentation

- New: `docs/development/specifications/release/` (generic, no state);
  `application/python/docs/development/specifications/release/` and
  `desktop/crystal-lattice-manage/docs/development/specifications/release/`
  (applications, with state); `application/python/docs/development/releases.md`
  (the tool's release page).
- Rewritten: `docs/development/releases.md` as the cross-product page.
- Updated: both products' READMEs, the root README, `docs/development/index.md`,
  the application's docs index, the presets README, both publishers'
  READMEs, the docs site's navigation, `cli-distribution`'s requirements
  where they name the push trigger.

### Task checklist

- [x] 20.1 The generic specification (RBC-111).
- [x] 20.2 The tool's and the application's applications of it (RBC-112).
- [x] 20.3 Both build workflows without the `push` trigger (RBC-113).
- [x] 20.4 `release_checks`, `plan`'s report, `release` refusing; the rename
      of the workflow's step; `site` shared (RBC-115, RBC-117).
- [x] 20.5 The release workflows update the website's metadata (RBC-117).
- [x] 20.6 The publishers skip the same bytes and refuse others (RBC-116).
- [x] 20.7 The npm scripts and the VS Code tasks; the superseded ones
      removed (RBC-114).
- [x] 20.8 The documentation at the agreed places (RBC-118).
- [x] 20.9 Tests for all of the above.
- [x] 20.10 Proven for real (RBC-119).
- [x] 20.11 Merged to `develop` and `main`; the docs site deployed. Merged
      (`96520011a`); the website's deployment that the release of 0.2.7-2
      started (2026-12-29, run 52692501048) built and deployed the web
      app, staging and production + docs, all with success.

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| RBC-111, RBC-112 | The three specifications exist, are linked from the development indexes and the docs site's navigation, and the docs site builds. |
| RBC-113 | A test reads both build workflows and asserts they have no `push` trigger; a real build of a new commit, started by `npm run <product>:release:build`, stores its forms. |
| RBC-114 | A test maps every `<product>:release:<step>` script and task to its command verb; the real runs of the three commands below. |
| RBC-115 | Tests with fakes for each failing check; the real `plan` of a commit that is not built and of the released one. |
| RBC-116 | The publishers' offline tests; the repeated publish of 0.2.5 on the testing domain succeeds and changes nothing. |
| RBC-117 | The workflow files carry the step and pass the security validator; the release workflow run for the existing tag performs it (nothing to commit when the metadata is unchanged). |
| RBC-118 | The pages exist at the agreed places and link each other; the repository's documentation tests pass. |
| RBC-119 | The run addresses recorded in the completion notes. |

### Additional implementation verification

- `scripts/check_github_actions_security.py` and `actionlint` on the four
  workflows.
- The application's test suite and the tool's release tests in full.

## Completion notes: one release pattern for every product (RBC-111 to RBC-119)

**Outcome.** Every product's release has one shape now, specified once:
`docs/development/specifications/release/` states 36 portable
requirements without a completion state, in the form of the frontend UI
specification; the tool's and the application's specifications apply them,
each `REL-###` by name, with their state and evidence. Both products
release through `npm run <product>:release:plan`, `:build` and `:publish`
from any checkout. Nothing builds on a push. `plan` checks everything a
release will require and `publish` refuses on what blocks. A publication
may be repeated: the same bytes are left, the time of the version's first
publication stays, and a repeated release sends no asset again. Each
release workflow updates the website's release metadata itself.

**Requirement evidence.** In the implementation notes of 2026-12-27 above,
run by run; the rows of both product specifications name the test or the
run of each requirement.

**Verification performed.** The application suite (1165 passed), the
desktop scripts' tests, the docs site's tests and its build, `actionlint`
and the repository's workflow validator; the real runs listed in the
notes, among them a push to `main` that built nothing, two on-demand
builds through the commands, and both releases repeated on production
through the commands.

**Deviations from the plan.** `site` was to move to the shared base; it
stays in the application's command (its documents are mostly the
application's) and both release workflows call it. The publisher's
metadata time, the store's fetch and the driver's two defects were found
by the real runs and fixed within the stage. The Windows ARM64 target of
the tool's on-demand build was not asked for: its machine was not named in
the shell that ran it.

**Unresolved or deferred.** Q-72-1 (what the automatically deployed docs
follow), Q-72-2 (the website's production from a commit not on `main`;
its approval), Q-72-3 (one source for the version and the build number of
the Apple products); Desktop, Mobile and the Website on the pattern (their
facts are in the supporting details above); the tool's `container`
environment (Q-70-3, stage 11 of the first plan); the `production-sites`
approval of this stage's pages; the user's review of the specifications,
which they said may bring changes.

- **2026-12-29, the morning — the desktop app's number, and the installers
  named.** *D-76-1 — The desktop application's version is the other
  products' number: 0.2.7.* "I would like the Crystal Lattice Desktop to
  have the same version number (0.2.7)." Its version is in one place now,
  the lane's `DEFAULT_MARKETING_VERSION`, which the Xcode project follows
  and the README's example names; `npm run desktop:release:version` bumps
  it (patch, or a version given) after checking the carriers
  (`test_desktop_bump_version.py`, 4 tests; the editor task
  `Release: Desktop: Bump Patch Version`). It was 0.9.0, the last
  published one (build 4); nothing compares the two — the application has
  no updater — and the next release is `0.2.7 (1)`. Q-75-2's other part
  stays open: the build number is not declared by the commit, and the
  application inside the image is not stapled on its own. The lane's
  verification passes with 0.2.7 (`desktop:macos:release:verify`).
  **Q-75-1, said plainly:** the tool's Windows installers are the
  `setup.exe` forms of the tool — its released archive and `install.ps1`
  wrapped by NSIS (`build_cli_installer`), published under the tool's
  prefix with `--kind cli`; the download page promises them ("a Windows
  installer … to inspect it, place it yourself") and its test requires
  two; since 0.2.6 of the application no release builds that form, and
  the live page lists no Windows entry in the tool's manual download.
  *Recommendation:* the tool's release builds the form on its Windows
  targets (the machine, GitHub) and publishes it with its archives. Found
  by hand: the form's result is filed under the tool's version while the
  machine build fetches under the application's — they coincide tonight
  only by luck — one more reason for the tool's release to own it.
  Documentation made true: Manage's install page (the macOS application is
  signed and notarized; Windows still SmartScreen), the publisher's README
  (the installers: built by no release today), the release guide (the
  desktop app's version and command), the desktop release page ("The
  version").

- **2026-12-29 — the installers became the tool's own (RBC-126), and the
  website's desktop document follows the others (RBC-127).**
  - *Moved:* `cli-installer.nsi`, `uninstall-cli.ps1`, `run-script-with-log.ps1`
    and an icon from the management application's `scripts/` to
    `application/python/scripts/windows-installer/`;
    `windows_installer.py` compiles the installer from an archive with the
    commit's own sources and checks the result is a Windows program.
    `release_cli.py build` calls it for a Windows target right after the
    archive (one more step), the record names the installer, `build_store`
    verifies and keeps it and calls a Windows target without one "stored
    without its installer" (not releaseable), `publish` gives the GitHub
    Release eight files, `publish-assets.sh` puts eight on the domain
    (`--current-only` still reads the six: `latest.txt` names no
    installer), the smoke's `--installers` expects them, and the website's
    tool document takes them from the store's records.
  - *Removed from the application:* the `cli` form, `build_cli_installer`,
    `find_makensis`, the publisher's `--kind cli` and the installers'
    metadata (`crystal-lattice-cli-v<version>-windows-installers.json`), the
    smoke's kind; its publisher's offline checks went from 46 to 39.
  - *Proven:* the real compiler (NSIS 3.13, Homebrew) on this Mac compiled
    the installer from the real 0.2.5 Windows archive with the moved
    sources: 93,922,952 bytes — the size of the installer published for
    0.2.5, to the byte of `Content-Length`. Not yet proven: a build on
    GitHub's Windows runner and on the machine (NSIS is preinstalled on the
    runner; the machine has Tauri's copy, and its setup script now installs
    NSIS 3.11) — the first release carries that proof.
  - *The website's desktop document:* `write-website-release.py` writes it
    from `release-metadata.json`; `publish-assets.sh` publishes it with the
    download and says `changed` or `same`; the desktop workflow reads its
    version from the lane and from the verified candidate (it had `0.9.0`
    written four times — wrong since the desktop app took 0.2.7), starts
    the website's deployment when the document changed (`actions: write`,
    entered in the workflow checker); `fetch-releases.mjs` fetches three.
    The document for the released 0.9.0 (4) was written from the domain's
    own metadata and published by hand: it equals the committed file line
    for line. The committed fallback copies stay as they are (the tool's
    keeps 0.2.5 with its two installers until a release carries them again).
  - *Tests:* `test_windows_installer.py` (7), `test_desktop_website_release.py`
    (5), the store's two, the build's two, the publisher's and workflow's
    assertions, the landing page's fetch tests (5); the application suite
    1,190 passed (two failures were this worktree's stale editable install,
    0.2.5 against 0.2.7 — reinstalled, passing).

## Execution plan: the container as a template, the website through the domain, both macOS applications notarized, the environments together (RBC-120 to RBC-125)

Status: Approved (the user, 2026-12-28: "Build the tool's container
environment to make it complete and used as a template for other products,
but in the active preset, use github. Please finish this task commit
everything and try the release on all product, so that in result we will
have everything up to date (Also the iOS app and MacOS desktop, built on
this computer). Then let me know the next step."; "I choose the option 1.";
"Please guide me how to set up the keys for notarization. I want notarization
for both MacOS App (desktop and manage as well)."; "Did you update the build
script to build things in parallel (… maybe configurable in the preset?)".)

### Design

- **The container environment** (D-73-5): one shared module,
  `scripts/build_container.py`, as `build_machine.py` is for machines. A
  product brings a Dockerfile beside its build command; the image is
  labelled with the digest of its sources and rebuilt when they change; the
  commit's tree is streamed in, the product's own build command runs in the
  container, and the result comes back as one stream and is checked here.
  The tool's default preset keeps its Linux targets on GitHub; its
  `container` preset builds them here.
- **The website through the download domain** (Q-74-1, D-74-1): the release
  workflows write the website's two release documents from what the domains
  serve, publish them under each product's prefix as `website-release.yaml`
  (mutable, cached for a minute, invalidated), and start the website's
  deployment when either changed; the landing page's build fetches both
  strictly before Astro runs, and keeps the committed copies only as the
  fallback for a domain that does not answer. Nothing is committed and no
  pull request is opened: the `main` branch takes changes through a pull
  request with an approval, which a workflow cannot give itself.
- **Signing both macOS applications with one key** (D-75-1): the key is the
  App Store Connect team key, named by three variables
  (`~/.config/crystal-lattice/apple-release.env` locally); the identity is
  the keychain's "Developer ID Application". `scripts/code_signing.py`, shared:
  recognizes code by its bytes, signs what is not signed for distribution
  (libraries with a secure timestamp, executables also with the hardened
  runtime and an interpreter's entitlements), notarizes (a stalled submission
  is made again; a verdict is final), staples. The tool's Mac archives hold
  signed code before they are archived (Apple's service looks inside an
  archive an application carries). Manage's build hands Tauri the identity
  and the key, then finishes what the bundler leaves out: staples the
  application, makes the image from the stapled application without Finder,
  signs, notarizes and staples the image. The desktop app's lane takes the
  same three variables and signs with the keychain's certificate when no
  match repository is named.
- **The environments together** (`REL-039`): a preset's `parallel`; lanes in
  `release_base.run_lanes` — GitHub first and followed last, one lane per
  machine target and per container target, the local targets in one lane one
  after another; each lane stores what it built, writes a live log, and a
  failure does not stop the others but is raised with them. `-- --sequential`
  restores one at a time. The plan says before building that the commit is
  not on the origin when GitHub is to build part of it.
- **Order of the releases**: the tool first (its Mac archives signed), then
  the application from a later commit, so that its `app-with-cli` form
  carries archives Apple accepts.

### Task checklist

- [x] 50.1 The shared container module; the application's build on it.
- [x] 50.2 The tool's image, way and `container` preset; docs; real builds.
- [x] 50.3 The application's version script (D-73-3, `REL-037`).
- [x] 50.4 D-73-1/D-73-2 recorded; the `production-sites` approval removed;
      the site deployed without a review (runs 52170336437, 52242809669).
- [x] 50.5 Versions bumped; the tool's 0.2.6 released (found and fixed on
      the way: the machine probe, the fetch from the machine, two steps
      skipped on a tag-started run, the installers' index, the rules of
      `main`, the Actions pull-request setting).
- [x] 50.6 The website through the domain; proven by the tool's 0.2.7 (run
      52378278308) and the site's deployments (52354125609, 52378639617).
- [x] 50.7 The key verified; `apple-release.env`; the signing module; the
      tool's archives signed (0.2.7: 64 code files in each); Manage's
      finishing pass; the desktop lane on the keychain.
- [x] 50.8 The environments together: lanes, the preset key, live logs, the
      origin check, the watch wording, the retried submission.
- [x] 50.9 The desktop app built, signed, notarized and stapled here
      ("Ready for review: Crystal Lattice Desktop 0.9.0 (1)").
- [x] 50.10 The application: 0.2.6 built in 27 minutes with both Mac forms
      notarized and stapled and released (run 52393953351); its index named
      the image "not checked" (the planner on Linux), so 0.2.7 — built in
      25 minutes from the commit whose manifests state each Mac file's
      signature — was released (run 52405358976) with a correct index; the
      published image and the application in it are "Notarized Developer ID"
      to Gatekeeper, both stapled.
- [x] 50.11 The task file, the documentation, the commits, `develop`, the
      report.

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| RBC-120 | `test_build_container.py` (13 tests), `test_release_presets.py`; the real builds of `acb2e01c75c4` in the container (arm64 and amd64, records name the environment `container`) |
| RBC-121 | `bump_version.py` and its tests; `test_the_version_is_in_one_place_and_the_carriers_agree`; the bumps 0.2.5 → 0.2.6 → 0.2.7 by the scripts |
| RBC-122 | `test_the_website_s_release_document_is_published_to_the_domain`, `fetch-releases.test.mjs`; runs 52378278308 (the step published the documents and started the deployment), 52393953351; the live download page naming 0.2.6 and then 0.2.7 of the tool |
| RBC-123 | `test_code_signing.py` (12), `test_release_cli.py` (the identity passed and recorded), Manage's `test_scripts.py` (40), `test_plan_release.py`; Apple's history: the tool's archives signed → the application's `app-with-cli` accepted (submissions `8b31111b`, and both forms of 0.2.7); the desktop DMG accepted (`b1535204`) and Gatekeeper's "Notarized Developer ID" on the image and the application inside it; the published `crystal-lattice-manage-v0.2.7-macos-universal.dmg` downloaded from the domain: digest as published, "Notarized Developer ID", ticket stapled, the application in it stapled |
| RBC-124 | `test_release_lanes.py` (6), the two driver tests of threads, the preset tests; the application's build of `d3878ef70`: GitHub 21 min, this Mac 27, the container 15, the machine 22, all at once |
| RBC-125 | the tool's 0.2.7 (run 52378278308, smoke passed, six assets); the application's 0.2.7 (run 52405358976, 29 assets, index 0.2.7 with `cli 0.2.7` and only the Windows installers unsigned); the website's documents on the domain (cli 0.2.7, manage 0.2.7) and the site's deployments started by the workflows (52378639617, 52394566791, 52406135179); the desktop DMG "Ready for review" on this computer |

## Completion notes: the container as a template, the website through the domain, both macOS applications notarized, the environments together (RBC-120 to RBC-125)

**Outcome.** The tool's `container` environment exists, is the template for
the other products, and the active preset stays on GitHub (RBC-120). A
product declares its version in one place and bumps it with one script
(RBC-121; the application's and the tool's). The website names a release
by itself through the download domain — nothing committed, no pull
request — and two releases did so (RBC-122). Both macOS applications are
signed and notarized with one key: the tool's archives hold code signed for
distribution, Manage's bundle and image are notarized and stapled, the
desktop app built, signed, notarized and stapled on this computer
(RBC-123). The environments that share nothing build together, as the
preset says; both default presets say so, and the application's release
went from about 85 minutes to 25 (RBC-124). Everything is released: the
tool 0.2.7, the application 0.2.7, the website current (RBC-125) — except
the tool's Windows installers (Q-75-1).

**Released, and how it was verified.**

| What | Where | Verified by |
| --- | --- | --- |
| Crystal Lattice CLI 0.2.7 (`be300d0bc180`) | GitHub Release `crystal-lattice-cli-v0.2.7`, six assets; the domain; `latest.txt` | run 52378278308; the public smoke; 64 code files signed in each Mac archive, both scenarios on the signed runtime |
| Crystal Lattice Manage 0.2.7 (`05a877e29`) | GitHub Release `crystal-lattice-manage-v0.2.7`, 29 assets; the domain; `latest.json` 0.2.7, `cli 0.2.7`, unsigned: the two Windows installers only | run 52405358976; the image downloaded from the domain: digest as published, Gatekeeper "Notarized Developer ID", ticket stapled; the application in it likewise |
| Crystal Lattice Manage 0.2.6 (`d3878ef70`) | released first (run 52393953351) | its index named the image "not checked": superseded by 0.2.7 the same night |
| The website | the documents on the domain (`crystal-lattice-cli/website-release.yaml` 0.2.7, six files; `crystal-lattice-manage/website-release.yaml` 0.2.7, 14 files); the site deployed by the workflows | runs 52354125609, 52378639617, 52394566791, 52406135179; the live download page read from the domain |
| Crystal Lattice Desktop 0.9.0 (1) | on this computer: `build/macos-release/Crystal-Lattice-Desktop-v0.9.0-universal.dmg` | Apple accepted (`b1535204`); Gatekeeper "Notarized Developer ID" on the image and the application in it; not published |
| The iOS app | a Release build for the simulator on this computer | `xcodebuild … build` succeeded (`CrystalLattice.app` 0.10.0 (1)); not signed, not uploaded |
| `main` and `develop` | `main` fast-forwarded with every commit; `develop` merged | `develop` contains `main` |

**Verification performed.** The suites that own the changed code:
application 172 tests across the release modules (lanes, presets, checks,
drivers, signing, packaging), Manage's script suite 40, the landing page's
content tests 21 and its fetch tests 4, the publisher's offline checks 46,
the workflow validator and `actionlint`. On the real path: four releases by
tag, two by-hand repetitions, four full builds on the lanes, Apple's
notarization history (nine submissions today, two refused before the
runtime was signed, seven accepted), Gatekeeper's assessment of every
image and bundle from outside.

**Plan deviations and findings.** (1) The releases were made twice for the
application because the publisher's planner, on a Linux runner, declared a
notarized image unsigned; fixed in the manifests (the build states each Mac
file's signature), not by a macOS runner (never acquired: capacity). (2)
The tool needed 0.2.7 before the application could be notarized with it:
Apple's service looks inside the archive an application carries. (3) The
builds were made parallel before the application's release, at the user's
prompting, not after it as first agreed. (4) Two of my own mistakes cost a
rebuild each: a commit built before it was pushed (now a blocking check),
and a test asserting a Mac's behavior on GitHub's Linux runner. (5) One
experiment of mine wrote the user's keychain search list
(`security list-keychains -d user -s`); it named the login keychain only,
which is the default, so nothing changed. (6) This Mac slept twice under
long builds; `caffeinate` wraps them now.

**Unresolved and deferred.** Q-75-1: the tool's Windows installers — the
`cli` form no release builds, published by hand for 0.2.5 and for no
version since; the website's tool document lists six archives and no
installers. Q-75-2: the desktop app's version and build number in one
place with one script (D-73-3 for Desktop), and stapling the application
inside its image as Manage's build does. The mobile app's local build and
upload with the same key (its own task). Windows signing (the Azure
Artifact Signing account). The website's own commands to publish from any
branch (REL-036). PBL-105, the user's own check of the installers.

## Execution plan: build numbers, the target filter, the release environment (RBC-128 to RBC-131)

Status: Approved

### Design

- **The version string is the one place.** `application/python/pyproject.toml`
  keeps `X.Y.Z` or `X.Y.Z+N`. `bump_version.py` parses both; `--bump build`
  raises `N` (a version without one goes to `+2`), the other bumps drop it.
  Documentation references carry the version without the build, and the
  doc sync never touches a string followed by `+` or `-`. `release_base`
  gains the grammar (`parse_version`, `version_key` with the build as a
  fourth number, a first build being `1`). Names, tags and `latest.txt`
  carry the whole string; the NSIS script uses it for display only.
- **The website's CLI document** moves from Manage's `release.py site`
  (`tool_document`) into `release_cli.py site`, which writes
  `landing_page/src/content/releases/cli.yaml` from the released commit's
  records: `version`, `buildNumber` (omitted for a first build, as the
  desktop's), `tag`, `unsigned`, archives then installers. The CLI workflow
  runs that command and publishes `cli.yaml`; Manage's workflow publishes
  `manage.yaml`. The site's validator accepts an optional `buildNumber`.
- **The filter**: `plan` and `run` take `--target` (repeatable; `--targets`
  stays as the comma-separated form). `chosen_targets` accepts both.
- **The environment**: `scripts/release_environment.py` (beside
  `code_signing.py`) — `load(program)` sources
  `~/.config/crystal-lattice/<program>-release.env` through bash
  (`set -a; source FILE; env -0`) when it exists and merges only names the
  process lacks; `missing(names)` and `complaint(program, names, why)` build
  the sentence. Entry points: `release_cli.py main` (`cli`), Manage's
  `release.py` and `build.py` mains (`manage`), the desktop's release
  scripts (`desktop`). Each command requires what it needs: `plan`, `run`,
  `release`, `publish-from-store`, `current` — `AWS_REGION`; `run` with a
  darwin target here — the three Apple names; with a machine target and no
  `--machine` — the machine's host and user; Manage likewise per target;
  the desktop's scripts — what they read (`MACOS_BUILD_NUMBER` where a
  build starts; `AWS_REGION` where they publish). The machine variables keep
  their precedence: `--machine` beats the environment.
- **On this machine** the four files are created outside the repository with
  the user's values; nothing of them is committed.

### Implementation decisions and open questions

- Q-76-1 (open, the desktop's task): the desktop app adopts `+N` and the
  commit-declared build in its own task; Manage likewise (Tauri's product
  version on Windows must be checked there).
- D-78-4: the "nothing to release" guard in `plan` is not built (not asked).

### Documentation

- `docs/development/releases.md`: the build number, the two bump commands,
  `--target`, the environment files; `application/python/docs/development/releases.md`
  and its specification (CLIREL-041 build number, CLIREL-042 filter,
  CLIREL-043 environment, CLIREL-044 own document); the Windows install
  page and the application README where the version string is shown;
  `deploy/aws-cli-downloads/README.md` (names with a build); Manage's
  release docs for the environment file; `landing_page` content docs
  (optional `buildNumber`).

### Task checklist

- [x] 60.1 `bump_version.py`: the build, `--bump build`, doc guard, npm script, VS Code task; tests.
- [x] 60.2 `release_base`: `parse_version`, `version_key` with the build; tests.
- [x] 60.3 `release_cli.py site` writes the CLI document (with `buildNumber`); Manage's `site` writes its own only; workflows; tests.
- [x] 60.4 `--target` on `plan` and `run`; tests.
- [x] 60.5 `scripts/release_environment.py` + loaders and requirements in the CLI, Manage and desktop entry points; tests with an isolated HOME.
- [x] 60.6 The website validator accepts `buildNumber`; tests.
- [x] 60.7 Create the environment files on this machine (outside the repository).
- [x] 60.8 Documentation; a real single-target build of `0.2.7+2` to try the commands; the suites.

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| RBC-128 | `test_bump_version` (parse, `--bump build`, version bump drops the build, docs untouched for a build bump), `test_release_base` (`version_key` across builds), `test_release_cli` (names, tag, document with `buildNumber`), the workflow test; a real `darwin-arm64` build of `0.2.7+2` named with the build and `--version` reporting it. |
| RBC-129 | `test_release_driver`: `run --target` plans only that target in every lane; `plan --target`; `--targets` still accepted. |
| RBC-130 | `test_release_environment` (isolated HOME: loading, sourcing an included file, the process wins, missing names); each entry point's complaint test. |
| RBC-131 | `test_release_cli` site tests (archives then installers, `buildNumber`, first build without one); `test_release_manage` keeps its own document only; the workflow test. |

### Additional implementation verification

- `pytest application/python/tests -q` (default run), ruff, pyright on the new module; actionlint and the security check; the landing page's tests; a `run --dry-run` and one real `--target darwin-arm64` build of the `+2` commit.

## Execution plan: the stored version form and its spellings (RBC-132 to RBC-136)

Status: Approved (the user, 2026-12-30: "Please proceed with both")

### Design

- **Stored — two fields, one place.** `application/python/pyproject.toml`
  declares the release under a table of its own:
  ```toml
  [tool.crystal-lattice]
  version = "0.2.7"
  build = 2
  ```
  `[project] version` is generated from the pair (`"0.2.7.post2"`, with a
  comment saying it is generated), because setuptools needs the Python
  spelling as a static field. Nothing else stores the version or the build.
  This is the model macOS and iOS use (`CFBundleShortVersionString`,
  `CFBundleVersion`); no separator of any system is stored.
- **Derived — three spellings, one module (`release_base.py`), each used
  only where its system reads it:**

  | system | function | spelling | where it is used |
  | --- | --- | --- | --- |
  | files | `file_version(version, build)` | `0.2.7-2` | archive and installer names, store keys, the tag, `latest.txt`, the website's document, the documentation |
  | Python | `python_version(version, build)` | `0.2.7.post2` | `[project] version` (generated) → the package's metadata → `crystal-lattice --version` |
  | semver | `semver_version(version, build)` | `0.2.7+2` | provided for the products that need it; the tool uses none of it |

  A first build (`build = 1`) spells `0.2.7` in all three.
- **Readers.** `read_stored(text) -> (version, build)` reads the two lines
  of the table; `declared_version(repo, commit)` reads them at the commit
  (`git show`) and returns the file spelling, so `release_cli.py`,
  `build_store.py`, the website document, `latest.txt`, the tag and the
  verification do not change. `parse_version(text)` stays the parser of the
  *file* spelling (names, `--version` arguments, `latest.txt`), with
  `build_number(text)` as its helper.
- **The bump script.** `bump_version.py --bump major|minor|patch` raises the
  version and sets `build = 1`; `--bump build` raises the build. Both rewrite
  the generated `[project] version` and sync the documentation with the file
  spelling as today (the documentation carries the version without the
  build; a string followed by `-N` is left alone, as before).
- **The check.** `plan` refuses a commit whose generated `[project] version`
  is not the pair's Python spelling — "the Python spelling is stale: run
  `cli:release:version` or `cli:release:build-number`" — so a hand edit
  cannot ship a `--version` that lies. A unit test checks the working tree.
- **Nothing published changes.** For `0.2.7` build `2` every published name,
  key, tag, marker and document stays what it is; a test maps the released
  pair to the released spellings.
- **Manage and the desktop** import the CLI's `release_base` already
  (Manage's `release.py` puts the tool's scripts folder on its path); when
  their tasks adopt a build they store their own pair and call the three
  functions — no second implementation.

### Requirements added 2026-12-30

- [x] RBC-132 The tool declares its release as two fields in one place —
  `version` (`X.Y.Z`) and `build` (a positive integer) under
  `[tool.crystal-lattice]` in `application/python/pyproject.toml` — and
  nothing else stores either.
- [x] RBC-133 Each system's spelling is derived by one module and read only
  by that system: files, URLs, keys, the tag, `latest.txt` and the website's
  document carry `X.Y.Z-N` (no `N` for the first build); Python's metadata
  carries `X.Y.Z.postN`, generated into `[project] version`, and the
  installed program reports it; semver's `X.Y.Z+N` is provided for the
  products that need it.
- [x] RBC-134 `cli:release:version` raises the version and resets the build;
  `cli:release:build-number` raises the build; both regenerate the Python
  spelling and leave the documentation as before. `plan` refuses a commit
  whose generated spelling is stale.
- [x] RBC-135 A release's published names do not change: for the same pair
  the file spelling, the tag, `latest.txt` and the website's document are
  what 0.2.7-2 has.
- [x] RBC-136 The model is documented where the version was: the tool's
  release page, its README, the repository's release page, the tool's
  specification, and the portable specification (REL-037 kept; REL-040 new:
  the stored pair, the three spellings, and the rule that a product whose
  updater follows semver precedence bumps the version for a build that must
  reach its users).

### Implementation decisions and open questions

- D-78-5 The stored form is the pair in a `[tool.crystal-lattice]` table of
  `pyproject.toml`, not a file of its own; `[project] version` is generated
  and guarded (the user, 2026-12-30: "Version OK").
- D-78-6 Python's spelling is the post-release `X.Y.Z.postN` — setuptools
  keeps it verbatim and it sorts after `X.Y.Z` — not the local version
  `+N`, which pip's resolver ignores on an index.
- D-78-7 The semver spelling is `X.Y.Z+N`; semver's precedence ignores build
  metadata, so an updater that follows it does not offer build 2 to a user
  on 0.2.7. The rule for updaters is the specification's (RBC-136); the tool
  has no updater and uses none of it.
- D-78-1 (the string `X.Y.Z-N` as the one place) is superseded by D-78-5 to
  D-78-7 (2026-12-30, executed); its `-` remains the file spelling, as a
  derived form.
- Q-78-1 (open, Manage's and the desktop's tasks, Q-75-2): where each stores
  its pair when it adopts a build (Manage: its Tauri configuration or its
  manifest; the desktop: `marketing_version` and `build_number`, a pair
  already), and what its updater does with the semver rule.

### Documentation

- `application/python/docs/development/releases.md`: the version section
  (the pair, the spellings table, what `--version` reports), a
  troubleshooting row for the stale spelling.
- `application/python/README.md`, `docs/development/releases.md`: the
  sentence on the version.
- `application/python/docs/development/specifications/release/`:
  CLIREL-041 reworded to the pair and the spellings; a row for the stale
  check; `index.md` where it describes the version.
- `docs/development/specifications/release/`: REL-040 new; `index.md`
  sources (the decisions).
- Manage's application page: one sentence — it declares `X.Y.Z` only today
  and will use the shared functions when it adopts a build (its own task).
- The task file: decisions, Implementation Notes, Completion Notes.

### Task checklist

- [x] 1. `release_base.py`: `read_stored`, `file_version`, `python_version`,
  `semver_version`; `declared_version` over the pair; `parse_version` and
  `build_number` kept as the file spelling's helpers; the docstring says
  what is stored and what is derived.
- [x] 2. `pyproject.toml`: the table; `[project] version` generated, with
  its comment.
- [x] 3. `bump_version.py`: the pair, the regeneration, the doc sync
  unchanged.
- [x] 4. `release_cli.py`: `plan`'s stale check and its message.
- [x] 5. Tests: `test_release_versions.py` (the spellings for builds 1, 2
  and 12; `read_stored`; the released pair's names), `test_bump_version`
  (both bumps write the pair and the generated field; the doc sync
  unchanged), `test_release_cli.py` (`plan` refuses a stale spelling); the
  existing suites green.
- [x] 6. The documentation above; the specification rows.
- [x] 7. Verify (below); commit; push `main`, `develop` and the task branch;
  fast-forward the main checkout and the Manage worktree.
- [x] 8. Completion Notes; the requirements checked with their evidence;
  D-78-1 marked superseded.

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| RBC-132 | `test_release_versions.py`: the table holds the two fields and `[project] version` equals the derived spelling (fails when either is edited alone); `plan` on the head commit |
| RBC-133 | the spelling table test (builds 1, 2, 12); after `pip install -e application/python` into the worktree's environment, `crystal-lattice --version` prints `0.2.7.post2`; `cli:release:plan` prints `0.2.7-2` |
| RBC-134 | `test_bump_version` (version bump resets the build; build bump leaves the version and the docs; both regenerate the field); the `plan` refusal test |
| RBC-135 | the released-pair test (`0.2.7`, 2 → `0.2.7-2`, the tag, the marker); `test_release_site.py` and `test_release_checks.py` unchanged and green |
| RBC-136 | the pages and the specification rows read after the change |

### Additional implementation verification

- `pytest application/python/tests -q` (the default suite) and the focused
  release suites; ruff; pyright on `release_base.py`, `bump_version.py`,
  `release_cli.py`; black only where HEAD is clean (`bump_version.py` stays
  as it is).
- The archive smoke `test:cli:archive` (builds the runtime archive and runs
  it) to see the generated metadata inside a real archive.

## Implementation notes: the stored version form (RBC-132 to RBC-136)

**2026-12-30.** Executed as planned, with three readers found on the way
that took `[project] version` as *the* version and would have spelled a
build as Python does: `distribution_support.read_project_version` (the
smoke tests' and the archive builders' names), the publisher's
`read_project_version` in `deploy/aws-cli-downloads/lib/common.sh` (the
release workflow's `release.sh`, `promote-github-release.sh` and
`publish-assets.sh` name the tag and the version with it), and
`scripts/build_crystal_lattice_binary.py`. All three now read the pair
through `release_base` (`file_version(stored_version(text))`); the
publisher imports the module from its own repository (`CLI_DOWNLOADS_DIR`),
not from `REPO_ROOT`, so the deployment scripts' tests — a temporary
repository with only a `pyproject.toml` — keep working, and the test
repository declares a pair.

`plan` and `publish` carry the new check "the Python spelling follows the
declared release" (second in the list, blocking): `[project] version` must
equal `python_version(stored_version(...))`; the message names both
spellings and the two commands. The archive smoke (`test:cli:archive`) was
not run: the editable install showed the generated metadata
(`crystal-lattice --version` → `0.2.7.post2`, as the released 0.2.7-2
reports), and the next release's builds read `[project] version` through
setuptools exactly as before.

## Completion notes: the stored version form (RBC-132 to RBC-136)

**Outcome.** The tool declares its release once, as `[tool.crystal-lattice]`
`version = "0.2.7"`, `build = 2` in `application/python/pyproject.toml`;
`[project] version = "0.2.7.post2"` is generated from the pair and guarded;
`release_base.py` spells each system's form (`file_version`,
`python_version`, `semver_version`), and every reader of the version — the
release driver, the bump script, the smoke tests, the publisher, the binary
builders — goes through it. Nothing published changes: 0.2.7-2's tag,
archives, installers, `latest.txt` and website document are what the pair
spells.

| Requirement | Evidence |
| --- | --- |
| RBC-132 | `test_the_release_is_stored_once_as_a_pair` (the working tree's file), `test_a_declaration_that_is_not_a_pair_is_refused`; `pyproject.toml` read |
| RBC-133 | `test_each_system_reads_its_own_spelling_of_the_declared_release` (builds 1, 2, 12); `crystal-lattice --version` → `0.2.7.post2` after `pip install -e application/python`; `read_project_version` → `0.2.7-2` in `distribution_support`, the binary script and `common.sh` |
| RBC-134 | `test_a_build_bump_raises_the_build_and_leaves_the_version_and_the_docs_alone` (writes `build = 3` and `[project] version = "9.8.7.post3"`), `test_a_version_bump_drops_the_build_and_names_the_documented_version` (`build = 1`, `9.8.8`); `test_a_python_spelling_edited_by_hand_stops_plan_and_release`, `test_the_python_spelling_is_checked_against_the_declared_release` |
| RBC-135 | `test_the_released_pair_keeps_its_published_names`; `test_release_site.py`, `test_release_checks.py` green unchanged |
| RBC-136 | `application/python/docs/development/releases.md` (the pair, the spellings table, the troubleshooting row), `application/python/README.md`, `docs/development/releases.md`, the tool's specification (CLIREL-037, -041, -046, -102; `index.md`), the portable specification (REL-037 reworded, REL-040 new; `index.md` sources), Manage's application (MANAGEREL-040: not applicable until it adopts a build) |

**Verification.** Focused suites: 93 passed (`test_release_versions`,
`test_release_checks`, `test_release_driver`, `test_release_site`,
`test_release_manage`), 72 passed (`test_cli_download_release_scripts`,
`test_release_versions`, `test_release_checks`, `test_release_site`), 52
passed (`test_cli_download_release_scripts`, `test_cli_distribution_runner`
— the release scripts against a temporary repository that declares a pair);
ruff clean on every changed file; pyright clean except the pre-existing
import-resolution findings of `release_cli.py`; black applied to the files
clean at HEAD (`bump_version.py` and `distribution_support.py` left as
they were). The application's default suite: see the implementation notes
of the commit.

**Deviations and findings.** The three additional readers (above) — a
defect the plan had not seen: with the pair stored, they would have named
the release `0.2.7.post2`. `Manage` and the desktop keep their version-only
declarations (Q-78-1 stays theirs).

**Open.** Q-78-1 (where Manage and the desktop store their pair when they
adopt a build); the first release built from the pair is the next one —
its `--version` will say `X.Y.Z` for a first build.

## Execution plan: Manage verifies the tool where it lives (RBC-137 to RBC-140)

Status: Approved (the user, 2026-12-30: "Please proceed with both" — the
proposal of the long-path investigation; item 4 included, item 1's sibling
"say when files would be out of reach" included as the note)

**Why.** On 2026-12-30 the user installed Manage 0.2.7 (with the tool) on the
Windows machine and the tool was not installed (the install root left
empty). Measured on the released 0.2.7 archive: the tool's deepest path is
169 characters inside the version directory; Manage verified a new version
in its staging place, `…\.v<version>-<target>.staging\v<version>-<target>\…`,
30 characters deeper than the place the tool lives in. On a default Windows
(long paths off) the final place fits the 260 limit for account names up to
29 characters, but the staging place is over it for every account name —
so Manage could not install the tool on a default Windows machine, by
construction, while the tool's own installers, which verify from the final
place, could. On the machine itself long paths were on (my setting of
2026-12-25), and from a place of exactly the staging depth the bundled
0.2.7 tool passed every check Manage applies (`version --json`,
`service list --json`, the layout; extraction wrote all 28,780 files; the
rename after extraction succeeded 3 of 3) — what stopped that day's install
there is not known (the message is shown in the application's window only;
asked of the user). Manage's test with a real archive had never run on
Windows (010's open checkbox).

### Design

- **Into place, then checked** (`setup::install_archive`): the archive is
  unpacked into the staging folder as before and given its short name there;
  then the version directory is given its place — removed first only when
  it is a remnant of the same version that does not answer (a working one
  returns early, a service may run from it) — and the check runs from the
  place. A tool that does not answer is removed again: what was there was
  nothing or a remnant, `current` has not moved, and nothing installed
  before has changed (the existing message stays true).
- **The limit said** (Windows): `beyond_limit_for` counts the archive's
  files whose whole path at the place reaches 260 characters when long paths
  are switched off (`reg query … LongPathsEnabled`); the result carries the
  count, `installed_message` appends the note with the remedy (as the tool's
  installer does), and a check that fails with files beyond the limit says
  so as a possible cause. Pure counting is `count_beyond_limit` (tested on
  every system); the Windows readers are `#[cfg(windows)]`.
- **The installer's folder** (`tauri.conf.json`, `bundle.windows.nsis.
  installerHooks` → `src-tauri/windows/installer-hooks.nsh`):
  `NSIS_HOOK_PREINSTALL` removes `$INSTDIR\cli` before the release's files
  are copied, so the folder holds the release's archive only (by 0.2.7 it
  held four, 450 MB). Tauri's `--config` merge adds `bundle.resources`
  beside `bundle.windows`, so `build.py` keeps the hook.
- **The real archive on Windows**: `cargo test --test real_cli
  a_released_archive_is_installed_behind_the_current_link -- --ignored` on
  the Windows ARM64 machine, with the released 0.2.7-2 archive of the build
  workspace, a short `TMP` (the test's own folders add 81 characters), and
  the application's sources sent to `C:\crystal-lattice-build\manage-test`
  (a workspace of mine). The test registers a real service through the tool
  with `CRYSTAL_SERVICES_DIR` in its temporary folder and uninstalls it.
- **Documentation**: Manage's `AGENTS.md` and its product specification say
  the rule (into place, then checked; the limit said); the Manage task's 010
  file records F-34's closure for the application.

### Requirements added 2026-12-30

- [x] RBC-137 Manage verifies a new version of the tool from the place it
  lives in, not from a deeper staging place; a tool that does not answer is
  removed again, `current` moves only after the check, and a working same
  version is kept.
- [x] RBC-138 On Windows with long paths switched off, the result of an
  installation says how many of the tool's files lie beyond the limit under
  the account name and names the remedy; a check that fails with files
  beyond the limit names the limit as a possible cause.
- [x] RBC-139 Manage's installer removes the previous release's bundled
  archive folder before it copies its own files.
- [x] RBC-140 The real-archive test passes on the Windows ARM64 machine with
  the released 0.2.7-2 (Manage task 010's open item), and Manage's guidance
  and specification state the rule.

### Implementation decisions and open questions

- D-79-1 The check runs after the move into place; the staging folder keeps
  its name (its depth no longer matters). A remnant is removed before the
  move, not after the check.
- D-79-2 The limit is said, not enforced: an installation proceeds when
  files would be beyond the limit, as the tool's own installers do (the
  tool answers; the files beyond the limit are data it may never read). The
  note names both remedies.
- D-79-3 The installer hook is verified by the next Windows build of Manage
  (`tauri build` runs the bundler; the hook file and the config key are
  validated by `cargo check` here, and Tauri documents the hook as running
  before files are copied).
- Q-79-1 (open, the user's): the message Manage showed on 2026-12-30 —
  whether it was the path limit at all on that machine (long paths were on).

### Documentation

- `desktop/crystal-lattice-manage/AGENTS.md` (the install bullets),
  `desktop/crystal-lattice-manage/docs/development/specifications/management-application/product-spec.md`
  (the stable location paragraph), the Manage task's 010 file (F-34).

### Task checklist

- [x] 1. `setup.rs`: the order (into place, then checked), `beyond_limit_for`,
  `count_beyond_limit`, the Windows readers; `commands.rs`: the note.
- [x] 2. Tests: `count_beyond_limit`; the message with and without the note;
  the existing flow tests (`an_archive_that_does_not_answer_changes_nothing`,
  `a_version_that_is_there_and_answers_is_kept_and_a_broken_one_is_replaced`)
  on the new order; `beyond_limit == 0` elsewhere.
- [x] 3. `installer-hooks.nsh` and `tauri.conf.json`; `cargo check`.
- [x] 4. The documentation above.
- [x] 5. The real-archive test on the Windows ARM64 machine; the Manage task
  file's items; commit; push.

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| RBC-137 | The flow tests on macOS (`an_archive_that_does_not_answer_changes_nothing`: the place is removed again and nothing else changed; the same-version test: a working one kept, a remnant replaced); the real-archive test on Windows installed the released 0.2.7-2 from its place (2026-12-30, 54 s) |
| RBC-138 | `an_installation_with_files_beyond_the_limit_says_how_many_and_the_remedy`, `an_installation_whose_files_all_fit_says_nothing_about_the_limit`, `files_at_or_beyond_the_limit_are_counted`; the Windows readers compiled and ran on the machine (`beyond_limit` 0 with long paths on) |
| RBC-139 | `cargo check` validates `bundle.windows.nsis.installerHooks`; the hook file read; exercised by the next Windows build of Manage (D-79-3) |
| RBC-140 | The test's output on the machine (`test result: ok. 1 passed`); Manage's `AGENTS.md` and product specification read; the Manage task's 010 file records F-35 and the closed item |

## Implementation notes: Manage verifies the tool where it lives (RBC-137 to RBC-140)

**2026-12-30.** The order change is small; its proof needed the machine. The
sources were sent to `C:\crystal-lattice-build\manage-test` (a workspace of
mine) and `cargo test --test real_cli … -- --ignored` run there inside the
Visual Studio developer environment (a plain SSH session has no C compiler
on its PATH; `build.py`'s `windows_script` shows the way), with a short
`TMP` and the released 0.2.7-2 archive of the build workspace. Two attempts
first: without the environment `cc-rs` found no compiler, and a tar made on
macOS carried AppleDouble files (`capabilities\._default.json`), which the
Tauri build script reads — packed with `COPYFILE_DISABLE=1` afterwards. The
test passed: "installed version 0.2.7-2 at …\current\Scripts\crystal-lattice.cmd;
3 steps reported", 54 s; the service it registers through the tool was
uninstalled by it (the tool's `service` command, with `CRYSTAL_SERVICES_DIR`
in the test's temporary folder). The scratch is removed after.

`cargo test --lib` 66 passed (10 of `setup`), `cargo fmt --check` clean (the
files were clean at HEAD), clippy's findings all pre-existing (dock, tray,
state, `real_cli`).

## Completion notes: Manage verifies the tool where it lives (RBC-137 to RBC-140)

**Outcome.** Manage moves a new version of the tool into its place before it
checks it, removes it again when it does not answer, says on a default
Windows how many of the tool's files lie beyond the limit and what to do,
and its installer no longer collects the previous releases' archives. The
real-archive test ran on the Windows ARM64 machine with the released
0.2.7-2 and passed — the Manage task's open item of 2026-12-23.

**Open.** Q-79-1: the message the application showed on 2026-12-30 on the
machine (long paths were on there, so not the limit at work — to be seen at
the user's next attempt, with the next Manage build). The installer hook is
exercised by the next Windows build of Manage (D-79-3). The user's test of
a fresh Windows install of the tool (0.2.7-2) stands.

## Execution plan: the reference instruction tree removed (RBC-141)

Status: Approved (the user, 2026-12-30: "We can simply delete old research
material. If there is a reconstruction information, it can be preserved the
plugin docs (yet make sure they do not contain references outside the repo
where github repo should be referred). Please proceed with this clean up.
Record everything in the completion notes of the relevant task (this way
anyone that need to restore the file can do so in from git).")

**Why.** The deepest paths of the tool's archive (169 characters) were all
one directory, `application/python/agent_terminal_app/default_config/system_messages/reference/instructions/`,
shipped three times (507 files, 4.3 MB). Measured file by file, it held two
different things: the Codex part (115 files), a hand-maintained copy of the
assets under `default_config/codex/` — 113 byte-identical, none unique, its
README older than the assets', `gpt-5/instructions_default.md` still with
the wording the asset had corrected on 2026-04-05, and no `gpt-5.5/` — and
the vendors' kits (54 files: Gemini, Qwen, Grok, Kimi), research material
the runtime templates were derived from in March 2026 (first commits
`4b7942225`, `075c83b96`), static since, read by no code, with references
into the vendors' repositories that named no repository and one path of
this machine.

### Design

- The directory is deleted whole; nothing replaces it in the package, so
  no packaging exclusion exists to maintain.
- What is needed to derive the four vendor templates again — the upstream
  repositories, the files and function anchors, what each upstream does,
  the fidelity gaps, the placeholders and their rules, Kimi's notes on what
  to copy, keep or omit — is kept on one page of the system message plugin,
  `plugins/feature-system-message/docs/development/vendor-system-messages.md`,
  with every repository named by its GitHub address and no path of a
  machine. The vendors' text (raw sections, compiled examples) is not kept:
  it is theirs, in the named repositories.
- The import workflow stops making a copy: `model-update.md`'s rule, the
  "with reference copies" sentence of `agent-creation.md`, the assets
  README's description of where things live, and the five
  `test_reference_copies_match_assets` tests go; the core test checks the
  assets' location, that no reference tree remains, and that the page names
  the four repositories and no machine path.

### Requirements added 2026-12-30

- [x] RBC-141 The reference instruction tree is gone from the application's
  default configuration and from what ships; the reconstruction information
  is kept in the system message plugin's development docs with every
  vendor's repository named and no reference to a path outside the
  repository; the import workflow and its tests no longer make or compare a
  copy; the completion notes say what was removed and how to restore it.

### Documentation

- New: `plugins/feature-system-message/docs/development/vendor-system-messages.md`;
  the plugin's README points at it.
- Updated: `plugins/openai_responses/docs/development/model-update.md`,
  `application/python/docs/development/agent-creation.md`,
  `application/python/agent_terminal_app/default_config/codex/README.md`,
  the old task's plan item that moved the material there
  (`tasks/20260614-aws-static-sites-docs-deployment/025-docs-content-cleanup.md`).

### Task checklist

- [x] 1. Delete the directory (169 files).
- [x] 2. Write the plugin page from the kits' notes; check it for outside
  references (the Kimi example held a path of this machine; the upstream
  paths named no repository).
- [x] 3. The three documents; the five application tests; the core test.
- [x] 4. Verify (below); the completion notes with the restoration
  instructions; commit; push.

### Requirement verification

| Requirement | Evidence |
| --- | --- |
| RBC-141 | `git grep` finds no path into the tree outside `tasks/`; the wheel built from a clean tree holds no `reference/` file (301 files, 179 under `default_config/`, was 470 and 348); `test_codex_assets_live_under_the_default_config_without_a_reference_copy`, `test_the_vendors_sources_are_named_in_the_system_message_plugin_docs`; the 84 tests of the touched files (`plugins/openai_responses`' own tests were not run: the plugin is not installed in this worktree's environment, and its guide change is read by no test) |

### Additional implementation verification

- A wheel built with a stale `application/python/build/` (ignored, left by
  earlier builds) still carried the 169 files: setuptools builds a wheel from
  `build/lib`, where removed files live on. The directory and the egg-info
  were removed before the wheel that counts; a release builds from a clean
  workspace and is not exposed to this.

## Completion notes: the reference instruction tree removed (RBC-141)

**Outcome (2026-12-30).** The directory
`application/python/agent_terminal_app/default_config/system_messages/reference/`
is deleted — 169 files: `instructions/codex/` (115: the Codex models'
instruction files, a copy of `default_config/codex/`), `instructions/gemini/`
(16), `instructions/qwen/` (13), `instructions/grok/` (10),
`instructions/kimi/` (14) and the index `instructions/README.md`. The
reconstruction information is kept in
`plugins/feature-system-message/docs/development/vendor-system-messages.md`.
In the tool's archive that is −507 files and −4.3 MB (three copies), the
deepest path 169 → 159 (then the plugin projects' `docs/` and
`investigation/` folders hold the deepest; the application's own deepest is
150), paths ≥ 150 characters 219 → 14; for a 16-character Windows account
the deepest path at the tool's place 245 → 235.

**What was in it, for whoever restores a file.** The Codex part: the
instruction assets as imported from `openai/codex` up to the `gpt-6.3-astra`
import (2026-12-12) minus `gpt-5.5`, byte-identical to
`default_config/codex/` except its `README.md` (older: one upstream commit,
the historical upstream path) and `gpt-5/instructions_default.md` (the
pre-2026-04-05 wording). The vendors' kits: per vendor a `README.md`, the
raw `template.md` with section placeholders, the raw sections
(`static-*.md`, `*-section.md`, `working-directory-line.md`,
`ultimate-reminders.md`, …), `dynamic-elements.md` (every placeholder with
examples), `compiled.md` (a worked example of the vendor's whole prompt),
`agent-notes.md` (sources and notes), and for Kimi `reconstruction-notes.md`.
Their content is the vendors' (Gemini CLI, Qwen Code, the community Grok
CLI, Kimi CLI's Python implementation), as read in March 2026.

**How to restore.** The files are in git up to commit `5c7718ae6`
(2026-12-30, the commit before the removal). One file:
`git show 5c7718ae6:application/python/agent_terminal_app/default_config/system_messages/reference/instructions/<vendor>/<name>`
— the whole tree: `git checkout 5c7718ae6 -- application/python/agent_terminal_app/default_config/system_messages/reference/`.
The kits first entered the repository in `4b7942225` (2026-03-16, "system
instructions") and `075c83b96` (2026-03-20, "kimi-system-messages-2"); the
Codex archive was last extended by `46e9a4009` (2026-12-12, the
`gpt-6.3-astra` import); the directory was last renamed by `11a781dd4`
(2026-12-23, `reference/default-system-instructions/` →
`reference/instructions/`). A restored tree must stay out of the package
data (`pyproject.toml`, `[tool.setuptools.package-data]`) and of the
packager's copies, or it ships again.

**What changed with it.** Tests: `test_reference_copies_match_assets` and
the `REFERENCE_CODEX_DIR` constant removed from five
`application/python/tests/test_default_config_codex_*_instruction_selection.py`;
`core/python/tests/test_default_system_instructions_docs.py` lost its
reference-root constant and its four vendor-artifact tests and the test
that fixed the archive's location under the reference material (the
decision of `tasks/20260614-aws-static-sites-docs-deployment/025`, whose
plan item now carries a pointer here), and gained the two tests named
above. Documents: `model-update.md` (the copy rule), `agent-creation.md`
(the "with reference copies" sentence, and a pointer to the page), the
assets README (where things live), the plugin README (a pointer).

**Verification.** The 84 tests of the touched files passed; ruff clean on
them; the wheel from a clean tree: 301 files, none under `reference/`;
`plugins/openai_responses`' tests not run (the plugin is not installed here; its guide changed by one rule removed);
`git grep` for the path finds only the two task files and the page's
description.

**Open.** The two further exclusions proposed with this one are not done:
the plugin projects' `docs/` and `investigation/` folders (796 files, 12.8
MB, the deepest paths left), and the application source copy's
`default_config` (353 files) — the user's to decide.

## Post-completion follow-up

- **2026-12-28, the night.** Q-74-1 answered (D-74-1, through the domain).
  Open: **Q-75-1 — Where do the tool's Windows installers belong?** They are
  a `cli` form of the Windows targets (the tool's archive wrapped by the
  tool's script installer), published by the Manage publisher with
  `--kind cli` next to the tool's archives; the release by commit builds
  the forms `app` and `app-with-cli` only, so no release has published
  them since 0.2.5 (by hand then). *Recommendation:* the tool's release
  builds them as a seventh form of its Windows targets (on the machine and
  on GitHub) and publishes them with its own archives, so that the
  website's tool document is whole at the tool's release. **Q-75-2 —**
  the desktop app's version and build number in one place with one script,
  and the application inside its image stapled, as Manage's build does.

- **2026-12-30.** 0.2.7-2 was released by the mechanism end to end (RBC-126
  and RBC-128 closed; D-78-1's `-` applied). Open after it, in the order
  they invite:
  1. **A fresh Windows install of 0.2.7-2 by the user** — the `setup.exe`
     (per-user; its uninstaller lies beside the versions under
     `.local\opt\crystal-lattice-cli`) and the one-line PowerShell
     installer. The machine has no installation, and NSIS for its builds.
     The user's own `~/.crystal` state of 2026-12-22 (a config, empty
     runtime and sessions) is still there — not an installation; theirs to
     keep or remove before the test.
  2. **Manage and the desktop on a build number** (their own tasks;
     Q-75-2): semver reads `0.2.7-2` as a pre-release, so an updater that
     follows semver would not offer it to users on `0.2.7` — the spelling
     for those products is to be decided before they adopt one. *(Later the
     same day: the user agreed that the version is stored as two fields and
     spelled per system — the plan "the stored version form and its
     spellings" above, D-78-5 to D-78-7; semver's `+N` and the updater rule
     are the specification's.)*
  3. **The desktop's release on the mechanism** (still two-stage; its build
     number is not declared by the commit).
  4. The user's develop checkout holds three local commits of their own
     ahead of `origin/develop`; untouched here, rebased at their next push.
