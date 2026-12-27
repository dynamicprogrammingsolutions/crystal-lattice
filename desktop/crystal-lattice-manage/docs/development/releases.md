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
that commit's own `build.py`.

| Where | Targets |
| --- | --- |
| The maintainer's Mac | `macos` |
| The Windows ARM64 machine (`--machine <user>@<host>`) | `windows-arm64` |
| The Linux container on the Mac (`--environment container`) | `linux-arm64` |
| GitHub's runners, on a push to `main` (`.github/workflows/build-crystal-lattice-manage.yml`) | `windows-amd64`, `linux-amd64` |

From the repository root, with `main` at the commit:

```bash
python desktop/crystal-lattice-manage/scripts/release.py run      # the preset's local, machine and container targets; starts the workflow for GitHub's
python desktop/crystal-lattice-manage/scripts/release.py status   # the ten forms and the tests record
python desktop/crystal-lattice-manage/scripts/release.py release  # tags the commit; its push starts the publication
python desktop/crystal-lattice-manage/scripts/release.py site     # the website's release metadata, after the publication
```

A form counts when `build.py verify` passed and the package check of its
system passed: here for the Mac bundle, in the container for Linux ARM64,
on the machine for Windows ARM64, and on the runner with
`package-checks/windows.ps1` or `package-checks/linux.sh` for the two x64
targets. The record of a form (`record.json`) carries the commit, the
environment, the builder, every file's size and digest, and, for the form
that includes the tool, the tool's version and archives.

`release` tags `crystal-lattice-manage-v<version>`, where the version is the
commit's `package.json`. The tag starts
`.github/workflows/release-crystal-lattice-manage.yml`: it takes the ten
forms from the store, verifies each against its record, lays them out under
their published names, and publishes the GitHub Release and the download
domain, in the `manage-release` environment, whose branch policies admit only `main` and the version tags. Nothing pauses for a review: pushing the tag is the release's deliberate act.

"Current" (`latest.json`) is a switch of its own: `release.py publish
--no-current` leaves it, and `release.py current --version <version>` sets
it for a published version. `--profile test` addresses the testing domain.

## Signing

No package is signed yet. With the signing variables in the environment of
the release workflow, Tauri signs and notarizes the Mac packages; Windows
signing waits for the Azure Artifact Signing account.
