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
      by these two.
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
- [ ] 11. The `container` environment (Q-70-3): the driver's way, tests
      with fakes, one real `linux-arm64` build in the container.
- [~] 12. Documentation and specification (2026-12-25): the developer
      page, the domain's README, the presets' README, the scripts' README,
      the technical specification, rows CLIDIST-120 to 125 and the reworded
      114, 116, 118. Their evidence cells for the release fill in when the
      release has run.
- [ ] 13. The application on the mechanism (RBC-110). *Draft of
      2026-12-26, to be planned after the discussion of the website and
      the documentation:* its preset, its builds by commit on this Mac,
      the UTM machine, GitHub and the container, the store beside the
      tool's, its tag's release from the store, the website's and the
      pages' part of the release; proven by the application's 0.2.5.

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
