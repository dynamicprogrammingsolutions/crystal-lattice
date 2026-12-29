# Building and checking the packages

`scripts/build.py` builds every package of Crystal Lattice Manage with one
command, on a developer's machine, on the machines of the release preset,
and on GitHub's runners. `scripts/release.py` builds by commit wherever the
preset says, stores the forms under the commit, and releases them: see
[Releasing by commit](#releasing-by-commit).

```bash
python desktop/crystal-lattice-manage/scripts/build.py build --target macos --form app-with-cli
python desktop/crystal-lattice-manage/scripts/build.py build --target linux-arm64 --form app
python desktop/crystal-lattice-manage/scripts/build.py build --target windows-arm64 --form cli
python desktop/crystal-lattice-manage/scripts/build.py build --target linux-amd64 --form app \
    --machine <user>@<host>
python desktop/crystal-lattice-manage/scripts/build.py verify
```

The options of the two commands are tested without building anything:

```bash
python -m pytest desktop/crystal-lattice-manage/scripts/tests -q
```

From the repository root, the same three commands are `npm run manage:package -- …`,
`npm run manage:package:verify`, and `npm run manage:package:check -- …`.

## Targets and where their commands run

| Target | Runs on | Needs there |
|---|---|---|
| `macos` (one bundle for Apple silicon and Intel), `macos-arm64`, `macos-amd64` | This Mac | Node and Rust, with both Mac targets |
| `linux-arm64`, `linux-amd64` | Natively on Linux; on a Linux machine over SSH when one is named; otherwise in a Linux container (`scripts/linux.Dockerfile`), built when missing or older than its files | On a machine, what `scripts/setup-linux-build-machine.sh` installs; for the container, Docker |
| `windows-arm64`, `windows-amd64` | A Windows machine over SSH when one is named (it is the only way from another system); natively on Windows | The tools `scripts/setup-windows-build-vm.ps1` installs |

A machine is named by `--machine user@host[:port]`, with `--key`,
`--workspace`, and `--known-hosts` (a file with the machine's host keys: SSH
runs in batch mode and never accepts a key it was not told; a cloud machine
has new keys each time), or by the environment of its system:
`CRYSTAL_LATTICE_WINDOWS_BUILD_HOST` and `_USER`, or
`CRYSTAL_LATTICE_LINUX_BUILD_HOST` and `_USER` (each also takes `_PORT`,
`_KEY`, and `_WORKSPACE`). An option wins over the environment.
`CRYSTAL_LATTICE_BUILD_MACHINE` names a machine for any system when the
system's own variables name none. `--in-container` builds a Linux target in
the local container even when a Linux machine is named. The Windows options
`--windows-host` and `--windows-user` still work.

A machine is driven as the service tests drive the Windows machine: the tree
is sent as one stream, the same `build.py` runs there, and the result comes
back as one stream, to be verified here. The machine's tools are found by
their places, and its PATH is not changed. A machine builds its own
architecture: a package of another architecture is cross-compiled from
there, which is not verified.

## Cloud machines for the x64 targets

Windows x64 and Linux x64 have no machine here; `deploy/aws-build-lab`
creates one on EC2 for a run, with the tools installed from the same files,
reached through SSM with no port open, and terminating itself three hours
after it started. Its `run.sh` opens a forward and sets the variables the
two commands read:

```bash
ALLOW_AWS_DEPLOY=1 deploy/aws-build-lab/up.sh --system linux
deploy/aws-build-lab/run.sh --system linux -- \
  python3 desktop/crystal-lattice-manage/scripts/build.py build \
  --target linux-amd64 --form app
deploy/aws-build-lab/down.sh --system linux
```

See `deploy/aws-build-lab/README.md`, including what the Windows service
tests need (a signed-in desktop).

## One toolchain

Rust, Node.js, and the Linux packages are each named in one file of the
package, and every environment reads that file: the Linux image, the setup
scripts of the Windows and Linux machines, and the release workflow.

| What | File |
|---|---|
| The Rust channel | `src-tauri/rust-toolchain.toml` (cargo itself selects it in this package) |
| The Node.js version | `.node-version` |
| The Debian and Ubuntu packages of a Linux build | `scripts/linux-packages.txt` |

To change a version, change the file. `scripts/tests/` fails when an
environment keeps a version of its own.

## Forms

- `app`: the application alone.
- `app-with-cli`: the application with the released command-line archive as
  a resource. The archive is the current release for the target, from where
  the application downloads it on first run; `--cli-archive` names one, and
  `--cli-version` a released version.
- `cli`: the command-line tool alone. On Windows it is an NSIS installer
  (`scripts/cli-installer.nsi`) that carries the archive and runs
  `install.ps1` on it; it is compiled on any system with makensis. On macOS
  and Linux there is nothing to build.

## What comes out

`build/release/<version>/<target>/<form>/`: the artifacts and a
`manifest.json`. `verify` reads each artifact itself: its version,
architecture, and signature, and the digest of a carried archive. It says
what it could not read.

On macOS the disk image is made through Finder, which answers only a session
macOS lets control it. When Finder does not answer, the application bundle is
kept and the missing image is reported; `--skip-disk-image` skips the step.

## The package checks

`scripts/package-check.py` runs the real installers on each system and prints
one line per assertion:

```bash
python desktop/crystal-lattice-manage/scripts/package-check.py macos --directory <build/release/0.2.5/macos/app-with-cli>
python desktop/crystal-lattice-manage/scripts/package-check.py linux --directory <…/linux-arm64/app-with-cli>
python desktop/crystal-lattice-manage/scripts/package-check.py linux --directory <…/linux-amd64/app-with-cli> \
    --host <host> --user <user>
python desktop/crystal-lattice-manage/scripts/package-check.py windows --form app-with-cli \
    --directory <…/windows-arm64/app-with-cli> --cli-directory <…/windows-arm64/cli> --host <ip> --user "<Windows user>"
```

The Mac check mounts the image, copies the application into a home of its
own, starts it for ten seconds (a window shows), and never touches the
user's own settings. The Linux check runs in the build image under a virtual
display, or on a Linux machine named by `--host` and `--user` (or
`CRYSTAL_LATTICE_LINUX_BUILD_HOST` and `_USER`) as root, which is how a cloud
machine's packages are checked. The Windows check installs silently, starts the application,
installs the tool, runs a workspace service from it, and removes the
application: the service must still run. `--upgrade-directory` and
`--cli-upgrade-directory` add the upgrade steps.

## Releasing by commit

A release is of a commit, never of a version label. The forms of the commit
are built once, wherever `release-presets/manage/default.json` says, and
stored under the commit; the version tag then releases them without
building. `scripts/release.py` drives it; the forms of a target are built by
that commit's own `build.py`. Three commands, from any checkout:

```bash
npm run manage:release:plan      # looks: what the store holds, whether the commit can be released, what would stop it
npm run manage:release:build     # builds and stores what the store lacks, where the preset says
npm run manage:release:publish   # pushes the version tag; the release workflow publishes from the store
```

Each ends with one line of JSON; `-- --sha <commit>` names the commit (default:
the checkout's head). What a release must hold to is the
[release specification](specifications/release/index.md).

The version is the commit's `package.json`. The bundle's configuration and
the Rust crate's two files carry the same number, and one script moves them
together: `npm run manage:release:version` bumps the patch part (or
`-- --version X.Y.Z` sets a minor or a major one) and refuses when the files
that carry the number disagree. Set it before the commit is merged. A release tags the
commit it was built from, so a version that is already released cannot be
released again from another commit: `plan` says so.

| Where | Targets | Needs there |
| --- | --- | --- |
| The maintainer's Mac (`local`) | `macos` | Node and Rust, both Mac targets |
| The Windows ARM64 machine (`machine`) | `windows-arm64` | The machine named and answering (`--machine <user>@<host>`, or `CRYSTAL_LATTICE_WINDOWS_BUILD_HOST` and `_USER`); Python, `uv`, Git for Windows |
| The Linux container on the Mac (`container`) | `linux-arm64` | Docker running |
| GitHub's runners (`github`), started by `build` from `main` (`.github/workflows/build-crystal-lattice-manage.yml`) | `windows-amd64`, `linux-amd64` | Nothing here: the role the workflow assumes trusts `main` and the version tags only |

### What each step does

**`plan`** changes nothing. It says the version (`package.json` of the
commit), each target's environment and whether both of its forms are stored,
and `release`: `ready`, what blocks (an incomplete store, a missing tests
record, a tag that names another commit), what the domain holds, and whether
this machine could build what is missing (npm, Docker running, the machine
answering). A machine that does not answer is said and stops nothing.

**`build`** makes the forms the store lacks where the preset says, and
starts the build workflow for GitHub's two targets; the workflow builds them
(no tests of the repository: the push ran them; what a build checks is each
form's own verification and package check). Add `-- --targets windows-amd64`
for a subset, `-- --cli-version <version>` to bundle another released tool.

A form counts when `build.py verify` passed and the package check of its
system passed where the form was built: here for the Mac bundle, in the
container for Linux ARM64, on the machine for Windows ARM64, and on the
runner with `package-checks/windows.ps1` or `package-checks/linux.sh` for
the two x64 targets. The record of a form (`record.json`) carries the commit,
the environment, the builder, every file's size and digest, and, for the
form that includes the tool, the tool's version and archives.

**`publish`** tags `crystal-lattice-manage-v<version>` — the version the
commit's `package.json` declares — and the tag starts
`.github/workflows/release-crystal-lattice-manage.yml`: it takes the ten
forms from the store, verifies each against its record, lays them out under
their published names, creates the GitHub Release, publishes to the download
domain, checks the public downloads from outside, and publishes the
website's release document of the application to the download domain, where
the website's build fetches it; when it changed, the website's deployment
is started. Nothing is committed to the repository (Q-74-1). It runs on a
Linux runner, where nothing can read a Mac image's signature: the publisher
takes the statement the build wrote into each Mac form's manifest, on the
Mac that made it. It runs in the `manage-release` environment, whose branch
policies admit only `main` and the version tags. Nothing pauses for a review:
pushing the tag is the release's deliberate act. A run that failed can be
repeated: `npm run manage:release:publish` starts the workflow for the tag
that exists, and a file already published with the same bytes is left as it
is.

A release with a form that is not signed: the workflow tells the
publisher so (`--allow-unsigned`), and the website's metadata names what is
not signed.

### "Current", a rehearsal, and the plumbing

"Current" (`latest.json`, the website's source) is a switch of its own:
`release.py publish-from-store --no-current` leaves it, and
`npm run manage:release:current -- --version <version>` sets it for a
published version, uploading nothing but the marker. `--profile test`
addresses the testing domain, and a workflow started by hand with `draft` on
stops after the draft GitHub Release.

People use `plan`, `build` (`run` in the command) and `publish` (`release`
in the command). The rest is plumbing: `build` (one form), `store …`,
`targets`, `status`, `publish-from-store` (what the workflow runs), and
`site` (the website's release document of the application, from what the
domain serves and what was built; the release workflow writes and publishes
it, nobody needs to by hand. The tool's document is the tool's release's to
write, `release_cli.py site`).

**The release environment.** The application's release commands read
`~/.config/crystal-lattice/manage-release.env` at start, overriding
nothing the process has: it sets the AWS region and includes the shared
concerns, `apple-release.env` (the signing key) and `windows-build.env`
(the Windows build machine). A run that needs a value nothing sets — the
key for a form signed here, the machine's address for a form built on it —
stops before building and names it and the file; `plan` says the same and
stops nothing. The format is `scripts/release_environment.py`.

### Failures met, and what they mean

| What you see | Why | What to do |
| --- | --- | --- |
| `the tag … names another commit … bump it before building` | The commit's `package.json` declares a version that another commit already released | Bump the version, commit, build again |
| `the machine does not answer (…)` or `no machine is named for windows-arm64` | The Windows machine is off or not named | Start it and set its variables, or pass `--machine user@host` |
| `built together, these lanes failed: …` | More than one environment built at once (`parallel` in the preset) and one of them failed; the others ran to their end and stored what they built | The message names each failure; its output is under the lane's title above it. Build again: what was stored is not built again |
| `… is not on the origin, and GitHub builds … from there: push the commit before building` | GitHub fetches the commit from the origin, and it was built before it was pushed (run 52362856511 failed its checkout: "not our ref") | Push the commit, then build again; `plan` says it beforehand |
| `docker is installed here but not running` | The container form needs the Docker daemon | Start Docker; `plan` again |
| `Refusing to overwrite a published object` | A file of this version is published with other bytes: a version is immutable | Publish under another version |
| `… (could not be fetched: …)` | The store holds the form but its copy failed three times; the reason is the CLI's | Run the command again; if it stays, the reason says what to fix |
| `Published already with the same bytes: …` | Not a failure: a repeated publication leaves what it published before | Nothing |
| `Not signed, and publishing it was not allowed` | The publisher was not told that this release is unsigned | The workflow passes `--allow-unsigned`; by hand, pass it to the publisher |
| Two builds of one commit started together | They share one checkout, made whole under a lock; the second waits for it | Nothing; the second finds the checkout whole |
| A check on Windows took the wrong installer | Until 2026-12-27 the check took the first match in its folder | Fixed: the checks take the file the manifest names, into cleared folders |

## Signing

The macOS application is signed and notarized when it is built on a Mac
where the release's key is named — `CRYSTAL_APPLE_KEY_ID`,
`CRYSTAL_APPLE_ISSUER_ID` and `CRYSTAL_APPLE_KEY_PATH` (locally, `source
~/.config/crystal-lattice/apple-release.env`), the key both macOS
applications notarize with — and the keychain holds the "Developer ID
Application" certificate (`security find-identity -v -p codesigning`). A
runner whose keychain has no such certificate also needs
`APPLE_CERTIFICATE` and `APPLE_CERTIFICATE_PASSWORD`, as Tauri reads them.

Tauri signs the bundle with the hardened runtime and notarizes it. The
build then finishes what the bundler leaves out (it staples nothing and
does not notarize an image): it staples the application, makes the disk
image from the stapled application, and signs, notarizes and staples the
image. The record of the form says for each artifact whether it is signed
and whether Gatekeeper accepts it.

An application that carries the tool (`app-with-cli`) is notarized as a
whole, and Apple's service unpacks the tool's archive to look inside: the
archive must hold code signed for distribution, which the tool's own build
sees to on a Mac with the same key (the tool from 0.2.7). A refusal names
the files it is about, and stops the build. A submission that stalls — the
service lists nothing of it and the upload holds no connection (seen once,
2026-12-28) — is made again after fifteen minutes, up to three times; the
service's verdict is never asked for twice.

The Windows and Linux packages are not signed; Windows signing waits for
the Azure Artifact Signing account.
