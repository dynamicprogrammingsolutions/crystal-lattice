# Publish and release: the tool's next release, then the application's first

Parent Task: tasks/20261218-first-run-install-and-start/000-main.md

## Description

Two releases on the download domain: the command-line tool's next release
first (it carries the Windows unpack fix and what the application needs),
then Crystal Lattice Manage's first release bundling it. Both go through
the mechanism of `tasks/20261224-release-builds-by-commit.md`: built by
commit and stored, released by the tag without rebuilding. The application
does so by the user's decision of 2026-12-26 (D-60-7); until then it was
to be published by a local publisher from this machine.

## Requirements checklist

- [ ] **PBL-101 — A place for the application on the download domain.** The
      prefix `crystal-lattice-manage/` on the bucket and distribution the
      CLI and the desktop use: cache behaviors and content types for its
      files, and the release role allowed to write there.
- [ ] **PBL-102 — A local publisher.** `deploy/aws-manage-downloads/`:
      one command publishes a verified release directory. It checks every
      file against its manifest, refuses a version that is already there,
      refuses unsigned files unless told otherwise, and does nothing but
      print with `--dry-run`; it names the files as agreed, writes a
      checksum for each and one release metadata file (version, source
      commit, the bundled tool's release, which machine built each file),
      updates `latest.txt` and `latest.json`, invalidates the cache, and a
      smoke script checks the public files.
- [x] **PBL-103 — A release through GitHub, from the store.** *(Amended
      2026-12-26, D-60-7; before: a script attaching a verified release
      directory to a GitHub Release from this machine, and a publication
      of `manage-release.yml`, prepared but not used for the first
      release. Amended 2026-12-27, the mechanism task's D-71-13: without
      a review.)* The application's tag releases from the build store
      through a release workflow, as the tool's tag does: the commit's
      forms taken from the store and verified, the GitHub Release created,
      the domain published, without a pause. The attaching script and the
      publication dispatch are superseded by it. *(Done 2026-12-27:
      `release-crystal-lattice-manage.yml`, run 52124394049, for the tag
      `crystal-lattice-manage-v0.2.5`.)*
- [x] **PBL-104 — The command-line tool's next release first.** (done 2026-12-26; N and N0b below) Version
      0.2.5 of `application/python`, tag `crystal-lattice-cli-v0.2.5`,
      built and published by commit through
      `tasks/20261224-release-builds-by-commit.md` (amended 2026-12-24 at
      the user's decision: the tag no longer builds, and the old workflow
      could not get a macOS ARM64 runner); the domain's
      `install.sh` and `install.ps1` replaced by this branch's (the Windows
      unpack fix); the tool's Windows installers published beside the
      archives; the public one-line installers verified on the three
      systems, into folders of their own.
- [ ] **PBL-105 — The application's first release.** *(Amended 2026-12-26,
      D-60-7: through the new mechanism; COMPLETED VIA
      `tasks/20261224-release-builds-by-commit.md`, its RBC-110.)* Version
      0.2.5, the tool's version; tag `crystal-lattice-manage-v0.2.5` naming
      the bundled tool's release; every form built by commit where the
      release preset says, counting once its checks passed, and checked on
      its system; stored under the commit; released by the tag from the
      store without rebuilding, unsigned for this release; the download
      links in the README, on the website and in the installation pages.
      *(2026-12-27: released by run 52124394049; the GitHub Release has
      29 assets; the production domain's `latest.json` names 0.2.5, the
      commit `cd814ed6e` and the tool 0.2.5. The links are live: in the
      README and the installation pages of the documentation site, on the
      website's Download page and in the first step of its Getting started
      (the production deployment of 2026-12-27). Left for the user's
      verification: the published
      installers on their own systems. The package checks ran on files of
      equal digest, before they were stored; they were not run again on
      the downloaded files.)*

## Open requirement questions

- **Q-60-1 — Versions and tags.** *Answered 2026-12-22:* the tool 0.2.5,
  tag `crystal-lattice-cli-v0.2.5`; the application takes the tool's
  version, 0.2.5, tag `crystal-lattice-manage-v0.2.5` (the user asked for
  the same minor version; taken as the same version, since they are
  released together).
- **Q-60-2 — Where the release is cut from.** *Answered 2026-12-22:* merge
  this branch into `develop` and push; merge into `main`, push, and tag
  there. Done through temporary worktrees, so that no working tree of the
  user's is touched. The branch is 10 commits ahead of `origin/develop`
  and 0 behind; `origin/main` has 7 commits of its own.
- **Q-60-3 — The machines of this first release (Q-22 of 010, for the
  first time).** *Answered 2026-12-22, agreed:* this Mac for the universal
  Mac bundle; the Windows machine in UTM for Windows ARM64; the two cloud
  machines for Windows x64 and Linux x64; the container for Linux ARM64.
  The GitHub workflow runs once afterwards as a cross-check, and x64 moves
  there for later releases if its run agrees.
- **Q-60-4 — Testing domain first?** *Open.* The testing stack
  (`crystal-lattice-cli-downloads-test`, at
  `download.crystallattice.dev.dynamicprogrammingsolutions.com`) exists and
  was last updated in June. The recommendation: rehearse on it what is new
  (the update of the stack, and the publisher's first real publications:
  the tool's Windows installers and the application), then production in
  the same sitting; the tool's archives go to production through the
  existing workflow, as 0.2.4 did. Production refuses to overwrite a
  published version, so a mistake in the publisher's first run would cost
  the version number there.

## Open questions of 2026-12-23

- **Q-60-5 — The tool on a default Windows machine (010, F-34).** *Answered
  2026-12-23, all three agreed.* The shorter folder name is one rule on
  every system (the agent's choice, told to the user): the archive's name
  without its product prefix. The proposal was:
  (1) the installed folder is named by version and target, about 21
  characters, instead of the archive's 52 (a change of the documented
  stable location, D-3 and D-17 of 010); (2) our deepest paths in the tool
  (`default_config/system_messages/reference/…`) get shorter names, 184 to
  under 175 characters; (3) the installer computes whether files would be
  out of reach for the account's name and says how to switch long paths on,
  without stopping; (4) the documentation names the limit. With (1) and (2)
  no file is out of reach for account names up to 20 characters on a
  default Windows; measured 2026-12-23. For the first release, (1) changes
  the version directory's name on every system or on Windows only: the
  user's choice.
- **Q-60-6 — Who updates the production download stack.** *Answered
  2026-12-23:* the agent may, with the testing stack first as the rehearsal.
- **Q-60-4 — Testing domain first?** *Answered 2026-12-23:* yes, as
  recommended.

## Open questions of 2026-12-26

With D-60-7 (the application through the new mechanism):

- **Q-60-7 — Where the application's x64 forms are built under its
  preset.** Q-60-3 said the two cloud machines, with the GitHub workflow
  once as a cross-check. *Recommendation:* on GitHub from the start, for
  Windows x64 and Linux x64, as the tool's x64 archives are; a cloud
  machine stays what the preset names if GitHub's run cannot build a form
  (the Linux AppImage refused an emulated container before). It saves two
  cloud machines per release. *Answered 2026-12-26 by the user's "record
  and proceed with all": the recommendation stands.*
- **Q-60-8 — Stages M and P.** *Recommendation:* M (the attaching script
  and the publication dispatch, prepared) is superseded by the release
  from the store; P (the workflow as a cross-check) is GitHub's own build
  of the x64 forms if Q-60-7 says so, and stays otherwise. *Answered
  2026-12-26 by the user's "record and proceed with all": M is superseded
  and not executed; P is dropped, since GitHub's build is the path itself
  (the build workflow of RBC-110).*
- **Q-60-9 — The website and the pages.** The user asked, before
  proceeding, that the website offer the installers at the right place and
  that the documentation linked from it be updated. The default download
  on macOS and Linux is 050's Q-50-1; the findings and the suggestions
  are in the note of 2026-12-26 below. *Answered 2026-12-26 (the user,
  D-70-11 of the release-by-commit task): the application's download is
  the primary on every system, one primary install path per OS, the tool
  alone on the download page.*

## Implementation notes

- **2026-12-23, N0.** The folder's short name, the renamed instructions
  folder, the installer's note, the application's staging and message: done
  and recorded in 010 (F-34). The tool's version is 0.2.5 in its `pyproject`
  and documentation (`scripts/bump_version.py`). Local checks: the
  application suite 1004 passed, 2 skipped; the library's 63 unit tests; the
  scripts' 22; the installers' 15. The core suite has one failure that is
  there on the committed state too and is not this work's:
  `test_logging_outputs.py::test_an_exception_reaches_both_with_its_traceback`
  (the log shows the boxed error without the "Traceback" header the test
  looks for, on this machine).
- **2026-12-23, K.** The testing stack took the update with the new
  parameter and outputs (exit 0). The testing profile's role, the production
  stack, its role and the repository variables are not updated yet. The
  repository variables are set for `prod` only: `configure-github-actions-
  vars.sh` rewrites every variable with the profile it is given.
- **2026-12-23, L.** `deploy/aws-manage-downloads/`: `plan_release.py`,
  `publish-assets.sh`, `smoke.sh`, `tests/offline.sh` (23 checks), README.
  Not yet run against a real stack.
- **A slip, undone.** A scratch run of the installer on the UTM machine with
  a relative profile variable installed a copy under the account's real
  profile in a doubled folder and added entries to the user's `PATH` (with
  two from 2026-12-22). Removed the same day: the folder, `C:\cl-repro`,
  and exactly those entries; the user's own five entries are as they were.

- **2026-12-23, the first tag, and what it taught.** `develop` (fast-forward)
  and `main` (merge, which bypasses `main`'s protection rules with the
  user's account) were pushed and `crystal-lattice-cli-v0.2.5` tagged at
  16:45 UTC. The release workflow failed in its test job: four core tests
  (`test_plugin_progress`, `test_plugin_manager_localpath`,
  `test_plugin_cache_cleanup`) failed on the runner and passed here. Nothing
  was built or published. **Cause, in two parts.** (1) This session's shell
  inherits `LOG_LEVEL=WARNING` from the application that runs the agent, so
  every local test run hid the INFO log lines a clean machine prints: the
  local green runs were not representative. (2) The task's own commit of
  2026-12-20 ("Add startup phase and logging contract") made the plugin
  manager emit INFO events; under the core's default console (INFO on
  standard output) they polluted the standard output of any program that
  resolves plugins without the application's logging setup. **Fix**
  (commits "Keep progress events off the console" and "Let the console
  follow the standard output"): a log call may mark an event
  `log_only=True`, which the console chain keeps for debug level while the
  application log keeps the event; the plugin manager marks its events so
  except failures; the console chain writes to the standard output of the
  moment, not to the object it was at configuration time (that binding made
  tests print into a capture object that a test before them had closed).
  Tests: `core/python/tests/test_log_only_events.py` (5), and the progress
  test file leaves logging unconfigured after each of its tests. On a clean
  environment (`LOG_LEVEL` unset): core 726 passed, 1 failed (the old
  `test_logging_outputs` failure of this machine only); application 1004
  passed, 2 skipped. The tag was moved to the corrected merge
  (`b503481d2`) at 17:15 UTC; nothing had been published under it.
- **2026-12-23, the third tag (17:23 UTC).** The second run had failed at
  once in the test job: structlog 26.1.0 (the runner installs the current
  packages; this machine had 25.5.0) keeps one write lock per file in a
  weak-keyed dictionary, and the console object was not weakly
  referenceable. Fixed ("Make the console object weakly referenceable").
  A throwaway environment with the workflow's exact install
  (`tmp/venv-ci`, `tmp/ci-like.sh`) then ran the test job's three commands
  on a clean environment: core 728 passed, application 1005 passed, 1
  skipped, the three local login tests passed. With that the run's test job
  passed. **The Linux builds failed after that, for two reasons.**
  (1) "Smoke-test real agent CLI and SDK access": OpenRouter answered `402
  Payment Required`, "You requested up to 64000 tokens, but can only afford
  52067": the account's credits no longer cover what the release's hosted
  smoke test asks. That is the user's account: the release cannot be built
  by the workflow until it has credits (or the user decides otherwise about
  that smoke test). (2) "Smoke-test default installer": the two installer
  smokes planted their stale directories under the archive's long name; they
  now use `installed_bundle_folder()` ("Name the installed folder in the
  installer smokes"). The other builds' results were not read before the
  run ended in failure. The tag was not moved again after that fix.
- **2026-12-23, the third run's end.** Test job passed; every target built
  its 0.2.5 archive and passed "Smoke-test extracted archive" (the renamed
  folder is right in them); every target then failed "Smoke-test real agent
  CLI and SDK access" (the credits), and the installer smokes (fixed
  afterwards in "Name the installed folder in the installer smokes", which
  is on `develop` and `main`, not under the tag). `main` is `8e5908375`,
  `develop` `933bec5da`, the tag `crystal-lattice-cli-v0.2.5` `4b9d7a8b3`.
- **What remains, in order, once the OpenRouter account has credits:**
  1. Move the tag to `main` (`git push origin :refs/tags/crystal-lattice-cli-v0.2.5`,
     tag `main`, push the tag; nothing is published under it) and watch
     `gh run watch` for "Release crystal-lattice-cli": tests, six builds,
     the GitHub Release, the publication. The public `latest.txt` must then
     name `crystal-lattice-cli-v0.2.5`.
  2. On the UTM machine: the public one-liner installs 0.2.5 into
     `v0.2.5-windows-arm64` and prints no note (no file out of reach for a
     16-character account name); the deepest file opens through the tool's
     Python.
  3. The tool's Windows installers: `python desktop/crystal-lattice-manage/scripts/build.py
     download`, then `build --target windows-arm64 --form cli --machine
     "Zoltan L Ferenci@192.168.64.2"` and `windows-amd64` on the x64 cloud
     machine (`deploy/aws-build-lab/up.sh --system windows`, `run.sh`,
     `down.sh`); gather `build/release/0.2.5/`; publish with
     `deploy/aws-manage-downloads/publish-assets.sh --kind cli` to `test`
     (smoke), then `prod`.
  4. The application 0.2.5: `build --target macos --form app` and
     `app-with-cli` here; `linux-arm64` in the container; `windows-arm64` on
     the UTM machine; `windows-amd64` and `linux-amd64` on the cloud
     machines; gather; `verify`; the package checks; publish `--kind manage`
     to `test` (smoke, an installation from the testing domain), then
     `prod`; tag `crystal-lattice-manage-v0.2.5` on `main`.
  A throwaway environment with the workflow's packages is made by
  `python3 -m venv tmp/venv-ci && tmp/venv-ci/bin/python -m pip install -e
  "core/python[dev]" -e "application/python[dev]"`; `tmp/ci-like.sh` runs
  the test job's three commands in it.
- **The installer smokes, checked without a real 0.2.5 archive (2026-12-23).**
  The 0.2.4 archives repackaged under a 0.2.5 name: the Bash smoke on this
  Mac got past the installer and its stale-directory checks and failed
  only where the 0.2.4 tool lacks the `inspect` command of 0.2.5; the
  PowerShell installer on the UTM machine, with a stale target and staging
  directory planted under the short name, installed into
  `v0.2.5-windows-arm64`, replaced the stale target, left no staging
  directory, printed no note, and verified its command (96 s). Under the
  long name it leaves such directories alone, as it should: they are
  remnants of another name.
- **2026-12-23, the fourth tag (20:42 UTC, with D-60-6).** Test job and
  five builds passed completely (linux-arm64, linux-amd64, windows-arm64,
  darwin-amd64; darwin-arm64 was cancelled by the first failure).
  `windows-amd64` failed in "Smoke-test default installer": under Git Bash the
  Bash installer unpacks with `unzip`, which needed more than the smoke's
  300 s for the runtime's files (in the third run too: 17:30:27 to the
  limit). The Bash installer now unpacks with Windows' own tar, by its
  place (`System32`), before `unzip`: 33 s for every file on the UTM machine
  this morning; a `tar.exe` found in PATH would be Git's GNU tar, which
  reads no zip. With a test that drives it through a made-up `System32`
  ("Unpack with Windows' tar in the Bash installer").
- **2026-12-23, the fifth tag (21:03 UTC, `b289b181d`, run 51437551585).**
  With D-60-6 and the Bash installer's unpack: the test job and every build
  that got a runner passed completely (linux-arm64, linux-amd64,
  windows-arm64, windows-amd64, darwin-amd64): archives built, the
  extracted-archive smoke and both installer smokes green. `darwin-arm64`
  was dropped by GitHub three times after about fifteen minutes in the
  queue ("The job was not acquired by Runner of type hosted even after
  multiple attempts … capacity constraints", `macos-15`). Nothing was
  released or published. **Next:** when GitHub has a macOS ARM64 runner,
  `gh run rerun 51437551585 --failed` reruns that one job and then the
  publication, with the five builds kept (the run's artifacts last 90
  days). A different runner label for the target would be a change of the
  workflow and of its test (`macos-15` is pinned there): the user's call.
- **2026-12-24, the release changes method (the user).** GitHub still had
  no macOS ARM64 runner to give, and building macOS on GitHub is redundant
  while the release is driven from a Mac. The user decided to switch now to
  builds by commit with release presets: a preset says where each target is
  built (this Mac for both Mac targets, Rosetta for the Intel one; GitHub
  for the rest), builds are stored by commit, and the tag only releases.
  The work, its plan and its questions (which commit becomes 0.2.5) are in
  `tasks/20261224-release-builds-by-commit.md`. PBL-104 is amended
  accordingly; run 51437551585 stays as it ended.
- **Rule for every test run from now on:** `unset LOG_LEVEL LOG_FILE_LEVEL`
  (and give `HOME` a fresh directory for the suites), as `tmp/suites-clean.sh`
  does.

- **2026-12-26, after the release: the rest of N and N0b.**
  - **The tool's Windows installers.** `build.py build --target <windows
    target> --form cli --cli-version 0.2.5`: ARM64 on the UTM machine, x64 on
    a cloud machine from the lab (created from the baked image, used for
    the installer, the installer's check and the application's real test,
    deleted; about an hour and a half at 0.224 USD an hour). `build.py
    verify` clean for both (not signed). Each was run silently for real on
    its system: ARM64 in 161 s, x64 in 234 s; the bundle in its own short
    folder, the command under `AppData\Local\Programs\Crystal Lattice\bin`
    answers 0.2.5, the deepest file (251 and 244 characters) opens through
    the tool's Python, and the tool's own uninstaller removes bundle and
    command. Published with `deploy/aws-manage-downloads/publish-assets.sh
    --kind cli --allow-unsigned`: the testing domain first, its smoke green
    (sizes and digests), then production, its smoke green:
    `crystal-lattice-cli-v0.2.5-windows-x64-setup.exe` (93,922,952 bytes) and
    `…-windows-arm64-setup.exe` (91,280,917 bytes), with `.sha256` files and
    `crystal-lattice-cli-v0.2.5-windows-installers.json`.
  - **The package check had not followed the installer's fix:** it looked
    for the bundle under the archive's long name; it now strips the package's
    prefix, as the installer does (`package-checks/windows.ps1`). The
    installer's check beside an `app-with-cli` package is stage O's.
  - **A misuse of mine, and what it touched.** I gave the package check the
    `cli` directory as `--directory`, which is for a package of the
    application; it ran the tool's installer as if it were the application's
    and then the application's remnant uninstaller on the UTM machine.
    Nothing of the user's was affected: the remnant was my own of December
    22 (empty afterwards, as it was), the user's PATH was unchanged by it.
    Going through what that showed, I found my leftovers of December 22 in
    the machine's profile and removed them: a staging folder, two logs, an
    orphaned uninstaller under `.local\opt\crystal-lattice-cli`, and one of
    the "five PATH entries" I had been calling the user's, which the
    installer of December 22 had added. The user's PATH there is four
    entries (Python's three and WindowsApps).
  - **N0b.** The application's real test with the released archive passed on
    the x64 cloud machine after two things that were not the product's: the
    machine needed a signed-in desktop for Task Scheduler (`console.sh`, as
    the lab's README says), and the test compared paths as text while the
    install root is written with a forward slash in its constant and the
    tool records Windows' separators; it compares them as paths now
    (`real_cli.rs`). On the ARM64 machine the first run took December's
    0.2.4 archive from the old workspace (rejected by design: no `version`
    command); with the 0.2.5 archive named, it passed. Both machines were
    left with nothing of mine running or installed.
- **2026-12-26 — The application goes through the new mechanism
  (D-60-7).** Asked whether the application's first release should use the
  path built for the tool or the local publisher as this plan said, the
  user chose the new mechanism. Recorded: PBL-103 and PBL-105 amended,
  stage O rewritten as Draft, M and P put to Q-60-8. The builds, the store
  and the release are planned with RBC-110 of that task; this file keeps
  what is the release's own.
- **2026-12-26 — The website and the documentation, checked at the user's
  request (Q-60-9).**
  - *Fact.* The website offers the tool's two one-line installers in the
    hero and in "Getting started" (both variants); they follow
    `latest.txt`, so they deliver 0.2.5 already. A "Manual" tab goes to
    GitHub's latest release. The tool's Windows installers and the
    application are absent, and the website has release metadata for the
    desktop application only (`landing_page/src/content/releases/`).
  - *Fact.* GitHub's "latest release" becomes the application's once its
    tag is pushed after the tool's; a link to "latest downloads" on GitHub
    would then lead a user of the tool to the wrong release.
  - *Fact.* The tool's installation pages do not offer the Windows
    installer and send a manual installation to GitHub's latest release.
    Two current pages still describe the tag building the release:
    `docs/development/releases.md` and the release section of
    `application/python/README.md`.
  - *Fact.* The application's documentation is not registered in
    `docs_site/packages.toml`, so it is not published; its install
    section is marked "Not implemented". The website's content rule
    forbids offering an installer before it passed its checks on its
    system and is available from the public endpoint.
  - *Suggestion.* Links name the product on the download domain, never
    GitHub's latest. One release-metadata file per product in the website
    (as `desktop.yaml`), written by the release and checked by the
    content tests; the application as the primary download per platform;
    the one-line installers kept for the terminal; a download list with
    digests in place of the GitHub link; the application's pages
    registered and linked; the two stale pages corrected now.

## Decisions recorded

- **D-60-1 (2026-12-22, the user)** The first release is published by the
  local publisher (option C); the GitHub path is prepared as well (option
  B).
- **D-60-2 (2026-12-22, the user)** Unsigned for the first release, and
  released as normal.
- **D-60-3 (2026-12-22, the user)** The tag and the file names as proposed
  in "Decisions and open questions".
- **D-60-4 (2026-12-22, the user)** The website gets its links from
  whichever index is simpler: `latest.json`.
- **D-60-6 (2026-12-23, the user)** No check of a release makes a real
  model call. The one that did ("Smoke-test real agent CLI and SDK access",
  12 model-mediated runs per release through OpenRouter, a required step
  since 2026-09-15) runs only when a workflow dispatch selects
  `run_agent_access`, for example on the tag right after a release. The
  repository's own rule said so already: the default run is offline and free
  of credentials. Changed with it: the workflow, its test, the CLI
  distribution developer page, and the two specifications (CLIDIST-118).
- **D-60-5 (2026-12-22, the user)** The application's version follows the
  tool's: 0.2.5 for both.
- **D-60-7 (2026-12-26, the user)** The application's first release goes
  through the new mechanism, as the tool's 0.2.5 did: built by commit and
  stored, released by the tag without rebuilding, "current" a switch of
  its own. The local publisher's checks remain the publication's. The
  adoption is planned with RBC-110 of
  `tasks/20261224-release-builds-by-commit.md`; stage O below is rewritten
  for it (Draft).

## Supporting details

- **Fact — The download domain (2026-12-22).** One private S3 bucket behind
  CloudFront at `download.crystallattice.dev`, with the certificate and the
  Route 53 records (`deploy/aws-cli-downloads`). A path prefix per product:
  `crystal-lattice-cli/`, `crystal-lattice-desktop/`. Versioned files are
  cached as immutable for a year, `latest.txt` and the install scripts for
  a minute; the default is one to five minutes. The release role is assumed
  in GitHub through OIDC (no stored AWS key) and may put objects under the
  two existing prefixes only (`github-oidc-role.yaml`).
- **Fact — The CLI's flow.** Pushing a tag `crystal-lattice-cli-v…` runs
  tests, builds six targets on GitHub-hosted runners (including
  `windows-11-arm`), makes a GitHub Release with the archives, then a job
  assumes the role, downloads the release's archives from GitHub, uploads
  them with `deploy/aws-cli-downloads/publish-assets.sh`, rewrites
  `latest.txt`, invalidates, and verifies the public files. The domain's
  `install.sh` and `install.ps1` are generated and uploaded from this
  machine by `upload-installer.sh --profile prod`; they are the October
  versions today.
- **Fact — The desktop's flow.** Two dispatches on `main`: build, sign,
  notarize, keep the candidate seven days; then a publication quoting that
  run's ID uploads exactly that artifact (no rebuild) with
  `deploy/aws-desktop-downloads/publish-assets.sh`, which verifies the
  candidate, refuses to overwrite, and writes `.sha256`, a release metadata
  file, a notarization record, and `latest.txt`. Its rule: public
  publication is irreversible and follows approval of the exact commit,
  version, and checksum.
- **Fact — Versions today.** `application/python` 0.2.4 (the tool;
  `core/python` is 0.3.0 on its own line); the application 0.0.0 in
  `package.json`, `tauri.conf.json`, and `Cargo.toml`.
- **Fact — The user's two reports on Windows (010, F-32).** The "file size
  exceeds the limit" message is the WebDAV client's 50 MB limit on UTM's
  shared folder, not the packages. The domain's Windows installer fails
  after the download with `PathTooLongException` under the real temp
  folder; this branch's installer installs the same archive in 88 s. The
  fix has to be published: PBL-104.
- **Fact — What the tool's archive holds.** 92 MB compressed, 295 MB
  uncompressed, 29,220 files, 86% the embedded Python's libraries. Any
  channel with a size limit will refuse it; making it smaller is a separate
  piece of work.

## Execution plan

Status: Draft since 2026-12-26: stage O is rewritten for the new mechanism
(D-60-7) and waits for the user's approval. Stages K, L and N were executed
under the approval of 2026-12-22 (Q-60-1 to Q-60-3; Q-60-4 answered
2026-12-23).

### Design

**The domain.** A third prefix in `deploy/aws-cli-downloads/downloads.yaml`
(`ManageDownloadPrefix`, default `crystal-lattice-manage`), cache behaviors
for its files (immutable: `.dmg`, `.exe`, `.deb`, `.AppImage`, `.sha256`,
`-metadata.json`; a minute: `latest.txt`, `latest.json`), the content types
and cache rules of the new extensions in `lib/common.sh`, and the prefix in
`github-oidc-role.yaml`. One update of the production stack by the user.

**Names.** One scheme, close to the desktop's:

```text
crystal-lattice-manage-v0.2.5-macos-universal.dmg
crystal-lattice-manage-v0.2.5-windows-arm64-setup.exe        (the application alone)
crystal-lattice-manage-v0.2.5-windows-arm64-with-cli-setup.exe
crystal-lattice-manage-v0.2.5-linux-arm64.deb, …-linux-arm64.AppImage   (and -x64-)
crystal-lattice-manage-v0.2.5-metadata.json, one .sha256 per file
latest.txt: crystal-lattice-manage-v0.2.5
latest.json: version, the tool's release, each file with its target, form, bytes, sha256
```

The tool's Windows installers keep the tool's name and go under
`crystal-lattice-cli/`: `crystal-lattice-cli-v0.2.5-windows-arm64-setup.exe`.

**The local publisher** (`deploy/aws-manage-downloads/publish-assets.sh`)
takes a release directory: the output of `build.py` for one version, from
one or more machines (each target and form in its folder with its
`manifest.json`). It reads the manifests, checks every file's digest, checks
each application and installer for a signature unless `--allow-unsigned`,
copies and renames into a staging folder, writes the checksums and the
metadata file, then uploads as the desktop's publisher does, refusing to
overwrite versioned objects, and updates the two index files last.
`--dry-run` prints every command. `smoke.sh` downloads each public file,
checks its digest against `latest.json`, and reports.

**The prepared GitHub path.** `attach-release.sh` uploads a verified
release directory to a GitHub Release (`gh release create`/`upload` with the
checksums); a `publish` dispatch in `manage-release.yml` downloads a tag's
assets and runs the same publisher in GitHub, with the OIDC role.

**The order of the releases.** The tool first, because the application
bundles it: bump `application/python` to 0.2.5; the user merges and pushes
the tag; the CLI workflow builds and publishes; `upload-installer.sh`
replaces the public install scripts; the tool's Windows installers are
built here with `build.py --form cli --cli-version 0.2.5` and published.
Then the application: bump to 0.2.5; build every form with
`--cli-version 0.2.5` on the machines of Q-60-3; `verify`; the package
checks; publish. *(The application's part of this paragraph is superseded
on 2026-12-26 by D-60-7 and the rewritten stage O in the checklist.)*

### Implementation decisions and open questions

- The application's download for a platform is offered in the form with the
  tool by default; the application alone is the smaller alternative
  (recommended; the website's wording).
- `latest.json` rather than "latest" addresses that change: no copies, no
  edge code, and links go to immutable files.
- The unsigned first release means Windows shows SmartScreen warnings until
  signing exists (Q-13 of 010); macOS users are told to open the
  application with the context menu once. The installation pages say so,
  for this release only.
- The public one-line installers are verified on the three systems after
  the tool's release, into folders of their own, with the real temp folder
  (the condition of the failure).

### Documentation

| What | Where | For |
|---|---|---|
| The publisher, its checks, the smoke, the recovery from a partial publication | `deploy/aws-manage-downloads/README.md` | Whoever publishes |
| The release procedure of the application, command by command, with the presets | `desktop/crystal-lattice-manage/docs/development/releases.md` | Whoever releases |
| Download links and the unsigned note | `README.md`, the three installation pages | Users |
| The new requirements in the table | `docs/development/specifications/distribution-and-first-run/requirements.md` | Maintainers |

### Task checklist

- [x] K (code and the testing stack, 2026-12-23; production, the roles and
      the variables pending). The domain: the prefix, its cache behaviors and types, the role;
      the production stack updated by the user.
- [x] L (written, 23 offline checks, 2026-12-23; the first real run
      pending). The local publisher and its smoke, with `--dry-run` exercised on a
      release directory and the refusal cases tested.
- [ ] M. The prepared GitHub path: `attach-release.sh` and the publication
      dispatch, exercised offline and in a dry run. *(Superseded on
      2026-12-26 by D-60-7; Q-60-8: not executed. The release from the
      store is the path through GitHub.)*
- [x] N0a (2026-12-23). The tool on a default Windows machine, before the
      release (010, F-34): the folder's shorter name, our shorter deepest
      paths, the installer's note, every file written on a machine with long
      paths off, the application's first-run fixes.
- [x] N0b. With the released 0.2.5 (2026-12-26): the application's real
      test `a_released_archive_is_installed_behind_the_current_link` passes
      on the Windows ARM64 machine (53 s; the library's 56 tests too) and
      on the x64 cloud machine (82 s; 56 too). A real installation by the
      public one-liner under the 16-character account name reaches every
      file, the deepest opened through the tool's own Python, no note.
- [x] N. The tool's release: **0.2.5 is released (2026-12-26)** through
      `tasks/20261224-release-builds-by-commit.md`: the tag
      `crystal-lattice-cli-v0.2.5` on `b289b181d`, six archives built by
      commit (GitHub, this Mac under Rosetta for the Intel one, the UTM
      machine for Windows ARM64), the GitHub Release published, the public
      `latest.txt` names 0.2.5, the six public digests equal the records,
      the domain's `install.sh` and `install.ps1` are this branch's. The
      public one-line installers verified on the three systems into folders
      of their own (macOS here; Windows ARM64 under a 16-character account
      name with the path limit on, no note, the deepest file of 251
      characters opened through the tool's Python; Linux in a container).
      The tool's Windows installers (the `cli` form): built for 0.2.5 on the
      UTM machine (ARM64, 91,280,917 bytes) and on the x64 cloud machine
      (93,922,952 bytes), `verify` clean, each run silently for real on its
      system (installs into its folder, `version` answers, its uninstaller
      removes it), published unsigned to the testing and the production
      domain with both smokes green (digests match). The package check of
      the installer beside `app-with-cli` comes with stage O.
- [ ] O. The application's release, through the new mechanism. *(Rewritten
      2026-12-26, Draft until approved; the builds, the store and the
      release are planned with RBC-110 of
      `tasks/20261224-release-builds-by-commit.md`.)* Version 0.2.5
      bundling the tool's 0.2.5; every form built by commit where the
      preset of `release-presets/manage/` says, its checks green before it
      counts, and the package checks on each system; stored under the
      commit; released by the tag `crystal-lattice-manage-v0.2.5` from the
      store (the testing domain first, then production, Q-60-4); smoke;
      the website offering the installers, and the download links in the
      README and the installation pages; the tag by the user.
- [ ] P. The GitHub workflow run once as a cross-check (when the branch is
      pushed), and what it shows fixed. *(Dropped 2026-12-26, Q-60-8:
      GitHub builds the x64 forms in the build workflow of RBC-110.)*

### Requirement verification

| Requirement | Evidence |
|---|---|
| PBL-101 | The updated stack in the account; `aws cloudfront list-distributions` and a `curl -I` of a published file showing the cache rule and the type |
| PBL-102 | A dry run on the release directory (printed commands); the refusal of an unsigned file, of a changed digest, and of a version that exists; the real publication on the testing domain and its smoke |
| PBL-103 | 2026-12-27: the release workflow's run 52124394049 — "Release from the build store" and "Verify published downloads" both passed for the tag `crystal-lattice-manage-v0.2.5`; the forms came from the store (the run builds nothing). The superseded `attach-release.sh` checks are history |
| PBL-104 | The GitHub Release of `crystal-lattice-cli-v0.2.5` with six archives; `latest.txt` on the domain; the one-line installers succeeding on macOS, Windows, and Linux into folders of their own |
| PBL-105 | 2026-12-27: `latest.json` on the production domain (version 0.2.5, `source_commit` `cd814ed6e`, `cli_version` 0.2.5, fourteen files); the workflow's smoke downloaded every file and found its digest equal, and one was downloaded again independently; the package check of each system passed on files of the same digests when they were built. **Not done:** installing the published installers from the downloaded files on each system through `package-check.py`; the user checks the downloads |

### Additional implementation verification

- The application's own first-run install on real Windows, both sources (a
  bundled archive and a download), which no run has covered yet: the test
  `a_released_archive_is_installed_behind_the_current_link` on the ARM64
  machine and on the x64 cloud machine (running at the time of this plan).
