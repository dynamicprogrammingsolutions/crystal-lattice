# Releasing the tool

Three commands release the command-line tool, from any checkout of the
repository:

```bash
npm run cli:release:plan      # looks, and says whether the commit can be released
npm run cli:release:build     # builds and stores what the store lacks
npm run cli:release:publish   # the deliberate act: the tag, then the release
```

Each ends with one line of JSON. `-- --sha <commit>` names the commit
(default: the checkout's head); `-- --profile test` addresses the testing
domain for a rehearsal. What a release must hold to is the
[release specification](specifications/release/index.md); how the mechanism
is built — the subcommands, the store, the workflows — is
[Building and releasing by commit](cli-distribution.md#building-and-releasing-by-commit).

## Before you start

| For | You need |
| --- | --- |
| `plan` and `publish` | `gh` signed in to the repository; an AWS profile or variable that can read the store bucket (`aws configure` for the profile the download stack uses; `CLI_BUILD_STORE_BUCKET` in a workflow) |
| The Mac targets (built here) | `uv` (`python -m pip install uv`); `npm ci` at the root once |
| The environments building together (the default preset's `parallel`) | Nothing more: GitHub's run is started first and followed last, the machine and the container build while this Mac does; `-- --sequential` builds one at a time |
| The Mac targets, signed (so that an application that carries them can be notarized) | The release key named by `CRYSTAL_APPLE_KEY_ID`, `CRYSTAL_APPLE_ISSUER_ID` and `CRYSTAL_APPLE_KEY_PATH` (the release environment file includes them, see below), and the "Developer ID Application" certificate in the keychain. Without them the archives are unsigned, and an application that carries them cannot be notarized |
| Windows ARM64 (built on its machine) | The machine running, reachable over SSH, with Python, `uv` and Git for Windows; it is named by `CRYSTAL_LATTICE_WINDOWS_BUILD_HOST` and `_USER` (the release environment file includes them), or by `--machine user@host` |
| The GitHub targets | Nothing here: `build` starts the build workflow from `main` — the role it assumes trusts `main` and the version tags only — and waits for it |
| The Linux targets in the container (`-- --preset container`) | Docker running. The image is built from `application/python/scripts/linux.Dockerfile` when it is missing or older than that file; what runs inside is this same command, with the commit's tree copied to it |

**Signed archives for macOS.** Apple's notarization service unpacks an
archive an application carries and refuses the application for one unsigned
library in it (found on 2026-12-28: three Tcl libraries in the amd64
archive refused Crystal Lattice Manage's application with the tool). On a
Mac where the release's key is named, the code in the package that is not
signed for distribution is signed with the keychain's "Developer ID
Application" identity before the archive is made — libraries with a secure
timestamp, executables also with the hardened runtime (`scripts/code_signing.py`);
the record names the identity (`builder.runtime_signing_identity`). Code
that the runtime's publisher signed properly is left as it is. On GitHub
the Mac archives are not signed.

**The release environment file.** Every command of the tool's release
reads `~/.config/crystal-lattice/cli-release.env` at start, when the file
exists, and nothing the process already has is overridden (a workflow's
variables and an explicit export win). The file holds what is a fact of the
machine and not of the repository:

```sh
AWS_REGION=us-east-1
. "$HOME/.config/crystal-lattice/windows-build.env"   # the machine's address
. "$HOME/.config/crystal-lattice/apple-release.env"   # the signing key
```

`windows-build.env` names the Windows build machine
(`CRYSTAL_LATTICE_WINDOWS_BUILD_HOST`, `_USER`); it is shared with the
application's release, whose file is `manage-release.env` (the desktop's is
`desktop-release.env`). A command that needs a value the file and the
process both lack stops before doing anything and names it, what it is for
and where it goes — `build` for a Mac target signed here without the key,
or for a target built on the machine without its address. `plan` says the
same under `checks` and stops nothing. The format is a list of assignments
as a shell would read them (`scripts/release_environment.py`).

The release is declared once, in the commit's
`application/python/pyproject.toml`, as two fields under
`[tool.crystal-lattice]`: a version (`X.Y.Z`) and a build (1 for the first
build of the version) — the model macOS and iOS use. Nothing else is
stored; each system reads a spelling derived from the pair
(`application/python/scripts/release_base.py`):

| system | spelling | where |
| --- | --- | --- |
| files | `0.2.7-2` | the tag, archive and installer names, store keys, `latest.txt`, the website's document, these pages |
| Python | `0.2.7.post2` | `[project] version` (generated from the pair) and so the program's `--version` |
| semver | `0.2.7+2` | provided for the products that need it; the tool uses none of it |

A first build carries no number anywhere (`0.2.7`). The file spelling uses
`-` because the download domain answered 403 for a `+` in a URL
(2026-12-29); Python's is a post-release, which setuptools keeps verbatim;
semver's is build metadata, which semver's precedence ignores — an updater
that follows semver does not offer build 2 to a user on `0.2.7`, so a
product whose builds must reach its users bumps the version instead.

Set the pair before the commit is merged: `npm run cli:release:version`
bumps the patch part, starts the builds again at 1 and updates the
documentation's references to the version (edit the pair yourself for a
minor or a major bump), and `npm run cli:release:build-number` raises the
build and leaves the version and the documentation alone — for a minor
adjustment that does not deserve a new version. Both write `[project]
version` as the pair spells it; `plan` refuses a commit whose field was
edited by hand (see Troubleshooting). A release tags the commit it was
built from, so a version and build that are already released cannot be
released again from another commit: `plan` says so.

## The steps

**1. `npm run cli:release:plan`** — for the commit: its version, each of the
six targets and where the preset builds it, whether the store holds it, and
`release`: `ready`, what blocks, and whether this machine could build what
is missing. On a commit that was never built (abridged):

```json
"release": {
  "ready": false,
  "blocking": ["missing: linux-amd64 (missing), …"],
  "buildable_now": false,
  "checks": [{"name": "the store holds every form of the commit", "ok": false, "blocking": true, "detail": "missing: …"}, …]
}
```

A machine that does not answer is said under `checks` and stops nothing; a
tag that names another commit or an incomplete store is under `blocking`.

**2. `npm run cli:release:build`** — builds the targets the store lacks: the
two Mac targets here, Windows ARM64 on its machine, and the three GitHub
targets through `build-crystal-lattice-cli.yml`, which builds them (and
runs no tests of the repository: the push ran them; what a build checks is
each target's own scenarios). The result names what was built
where (`built_here`, `built_in_containers`, `built_on_machines`,
`workflow`, `store`). Add `-- --target windows-amd64 --target windows-arm64`
to build only those targets, in every environment (`-- --targets
linux-amd64,linux-arm64` is the comma-separated form; what the store holds
for the other targets stays), `-- --preset container` to build the Linux
targets in the Linux container on this Mac instead of on GitHub. `-- --dry-run`
prints what would happen.

**3. `npm run cli:release:plan`** again: `ready` is `true` when the store is
complete and the tag is free or names this commit.

**4. `npm run cli:release:publish`** — pushes `crystal-lattice-cli-v<version>`
and follows the release workflow: the six archives and the two Windows
installers are taken from the store and verified, the GitHub Release is
created with them, the archives, the `setup.exe` installers, the two
one-line installers and `latest.txt` are published, the public downloads are
checked from outside, and the website's release documents are published to
the download domain, which the website's build reads. When they changed,
the website's deployment is started. The
result names the tag and the run. Add `-- --no-wait` to return as soon as
the run started.

**5. `npm run cli:release:verify`** — the public smoke against the download
domain, any time.

## The Windows installers

Both Windows ways to install are offered, and both are made when the tool is
released: the one-line PowerShell installer (`install.ps1`, published by the
release workflow) and a `setup.exe` per Windows target,
`crystal-lattice-cli-v<version>-windows-<x64|arm64>-setup.exe`, for a
double-click install with an entry among the installed programs and an
uninstaller. The build of each Windows target compiles the `setup.exe` right
after its archive, on the host that made the archive (GitHub's runner for
`windows-amd64`, the machine for `windows-arm64`), with NSIS
(`makensis`): the archive and `install.ps1` as one program, so one code path
installs the tool either way. The installer is named in the target's record,
stored with the archive, verified by its digest, published with the archives
on the domain and in the GitHub Release, and listed in the website's tool
document. A Windows target without its installer is not releaseable (a
commit built before 0.2.8 names none). A Windows machine that builds the
tool needs NSIS: `scripts/setup-windows-build-vm.ps1` (in the management
application's package) installs it, and `windows_installer.py` also finds the
copy Tauri keeps.

`windows_installer.py <archive.zip> --target <target> --output <folder>`
compiles one by hand, wherever NSIS runs.

## "Current"

The domain's `latest.txt` is what the one-line installers install. A release
moves it; to publish without moving it, dispatch the release workflow with
`current` off (or run `release_cli.py publish-from-store --no-current`), and
move it later:

```bash
npm run cli:release:current -- --version <version>
```

Nothing is built or uploaded; only the marker moves. Moving it back to an
earlier version is the one withdrawal a published version allows.

## A rehearsal

`-- --profile test` on `plan` and `publish` addresses the testing domain
(`download.crystallattice.dev.dynamicprogrammingsolutions.com`): the same
store, the same checks, nothing users see. A release workflow started by
hand with `draft` on stops after the draft GitHub Release and touches no
domain.

## Failures met, and what they mean

| What you see | Why | What to do |
| --- | --- | --- |
| `the tag … names another commit … bump it before building, or release that commit again with --sha …` | The commit declares a version that another commit already released | For a new build, `npm run cli:release:version`, commit, build again. To repeat the release of the tagged commit (a run that failed after the tag was pushed), `npm run cli:release:publish -- --sha <that commit>` |
| `the Python spelling is stale: [project] version says '…', the declared release … spells it …` | `[project] version` in `pyproject.toml` was edited by hand, or the pair in `[tool.crystal-lattice]` was, and the generated field no longer follows it; a release would ship a program whose `--version` lies | Run `npm run cli:release:version` or `npm run cli:release:build-number`, or write the field as the message says; commit; `plan` again |
| `the origin of … could not be asked for the tag` | `git ls-remote` failed: no network, or no right to read the origin | Fix the connection or the credential; `plan` again |
| `CRYSTAL_LATTICE_WINDOWS_BUILD_HOST, CRYSTAL_LATTICE_WINDOWS_BUILD_USER are not set` | Neither the process nor `cli-release.env` names the machine | Put them in `~/.config/crystal-lattice/windows-build.env`, or give `--machine user@host` |
| `no machine is named for windows-arm64` | The environment names no build machine | Start the machine and set `CRYSTAL_LATTICE_WINDOWS_BUILD_HOST` and `_USER`, or pass `--machine user@host` |
| `the machine does not answer (…)` | The machine is off, or SSH cannot reach it | Start it; `plan` again |
| `machine:…: … did not answer for 120 s: ssh: connect to host … No route to host` | The machine could not be reached for two minutes while the other lanes started. The lane waits that long on purpose: on 2026-12-29 a machine was "No route to host" for a moment when a build started, and answered a few minutes later with nothing wrong on it | Look at the machine and its network on the host; build again: what was stored is not built again |
| `machine:…: the workspace could not be prepared on …: …` | A session that failed itself was tried three times, or the machine refused the command; the words after the colon are the machine's | The words say what to fix; build again |
| `machine:…: The commit's tree could not be sent to the machine: …` | The stream to the machine ended before the tree arrived; the words are the machine's, or the archiver's | Build again; if it stays, the words say what to fix |
| `Usage: publish-website-release.sh …` in a release run | A step named a shell variable that nothing sets: both release workflows passed the website's publisher `$cli_BASE_URL`/`$manage_BASE_URL` (run 52691481960). A test reads the workflows for such a name now | Start the release again for the tagged commit (`npm run cli:release:publish -- --sha <it>`): what was published stays |
| `the download domain at … names no current version: it could not be read (…)` | The workflow gives the command the tool's base in `CLI_DOWNLOADS_BASE_URL`, and the command looked for `latest.txt` under the tool's path a second time (runs 52633018945 and 52634324844); the base is the tool's everywhere now, and the read is tried three times. The words in the parentheses are the last read's error | Start the release again for the tagged commit (`npm run cli:release:publish -- --sha <it>`): what was published stays, the website's document is written and the website deployed |
| `built together, these lanes failed: …` | More than one environment built at once (`parallel` in the preset) and one of them failed; the others ran to their end and stored what they built | The message names each failure; its output is under the lane's title above it. Build again: what was stored is not built again |
| `… is not on the origin, and GitHub builds … from there: push the commit before building` | GitHub fetches the commit from the origin, and it was built before it was pushed (run 52362856511 failed its checkout: "not our ref") | Push the commit, then build again; `plan` says it beforehand |
| `Refusing to overwrite a published object` | A file of this version is published with other bytes: a version is immutable | Publish under another version |
| `… (could not be fetched: …)` | The store holds the form but its copy failed three times; the reason is the CLI's | Run the command again; if it stays, the reason says what to fix |
| `Published already with the same bytes: …` | Not a failure: a repeated publication leaves what it published before | Nothing |
| `the AWS CLI failed (HeadObject … Forbidden)` | The role may not list the prefix, so a missing key answers "forbidden" (D-71-14) | Update the role from `deploy/aws-cli-downloads/github-oidc-role.yaml` |
| A release run failed after the tag was pushed | The tag is there; the release may be repeated | Fix the cause; `npm run cli:release:publish -- --sha <the tagged commit>` starts the workflow for the existing tag (the head is not the tagged commit once the cause was fixed in a new commit) |

## Where things are

| What | Where |
| --- | --- |
| The command | `application/python/scripts/release_cli.py` |
| The presets | `release-presets/cli/default.json` (`container.json` builds the Linux targets in the Linux container; `github.json` builds everything on GitHub) |
| The container's image, and the helpers that build it | `application/python/scripts/linux.Dockerfile`; `scripts/build_container.py` |
| The workflows | `.github/workflows/build-crystal-lattice-cli.yml`, `release-crystal-lattice-cli.yml` |
| The publisher | `deploy/aws-cli-downloads/publish-assets.sh`; [its page](../../../../deploy/aws-cli-downloads/README.md) for the domain's stack and its recovery |
| The release's evidence | The workflow run and the GitHub Release the result names |
