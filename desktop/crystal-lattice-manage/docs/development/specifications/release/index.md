# Manage release

Status: Crystal Lattice Manage releases by commit through the three steps.
Every requirement is `Implemented` and verified by its tests, and the
release of 0.2.5 — the first, and its repetition on 2026-12-27 — showed
the whole path. The store channels and the documentation site's rule are
not the application's.

This specification records how the portable release requirements apply to
Crystal Lattice Manage, the desktop application that keeps a workspace's
server running (`desktop/crystal-lattice-manage`). The portable requirements
are at `docs/development/specifications/release/` and are referenced here by
their `REL-###` identifiers.

- [Requirements and evidence](requirements.md): each applied portable
  requirement and each requirement of the application's own, with
  completion state
- [Releasing by commit](../releases.md#releasing-by-commit): the procedure
  for a person

## Layers

This specification has three layers:

1. **Application of the portable requirements.** Each `MANAGEREL-###` row
   that references an `REL-###` states how that requirement applies to the
   application.
2. **Technical details.** The names, the files and the commands, below.
3. **The application's own requirements.** What the model does not state
   because it is the application's alone: its forms, its checks, its
   unsigned release.

## How the portable requirements apply

| Group | How it applies to the application |
| --- | --- |
| The steps | `manage:release:plan`, `manage:release:build` and `manage:release:publish` run `plan`, `run` and `release` of `desktop/crystal-lattice-manage/scripts/release.py`; `manage:release:current` runs `current`. Each ends with one line of JSON. |
| Builds by commit | The ten forms of a commit (five targets, the application alone and with the tool) are stored under `crystal-lattice-manage/<commit>/<target>/<form>/` with their files, `manifest.json` and `record.json`. (A build runs no tests of the repository since 2026-12-29, D-79-1: the push ran them.) `release-presets/manage/default.json` builds the Mac bundle on this Mac, Windows ARM64 on its machine, Linux ARM64 in the container, and gives the two x64 targets to GitHub. |
| The release | The tag `crystal-lattice-manage-v<version>` starts "Release crystal-lattice-manage": the forms are taken from the store, verified, given the GitHub Release, and published by `deploy/aws-manage-downloads/publish-assets.sh` with `latest.json`. |
| Current | `latest.json` on the download domain, the website's source. `publish` moves it unless `--no-current`; `manage:release:current -- --version <version>` moves it later. |
| A rehearsal | `--profile test` addresses the testing domain; `--draft` stops after the draft GitHub Release. |
| Access for people and agents | The scripts at the repository root, the tasks `Release: Manage: …`, and one JSON line per command. The commit is `--sha` (default: the checkout's head). |
| Store channels | Does not apply: the application publishes to its own domain and to GitHub. |
| The website | The release workflow writes `landing_page/src/content/releases/manage.yaml` (and the tool's `cli.yaml`) from what the domains serve and commits them when they changed. |

## Technical details

| What | Where it is |
| --- | --- |
| The command | `desktop/crystal-lattice-manage/scripts/release.py`, over the tool's command (`application/python/scripts/release_cli.py`) and what both share |
| The version | `desktop/crystal-lattice-manage/package.json`, `version`; `src-tauri/tauri.conf.json`, `Cargo.toml` and `Cargo.lock` carry the same number; bumped by `scripts/bump_version.py` (`npm run manage:release:version`) |
| The tag | `crystal-lattice-manage-v<version>` |
| The forms | Five targets (`macos`, `windows-arm64`, `windows-amd64`, `linux-arm64`, `linux-amd64`), each as `app` and `app-with-cli`: a disk image for macOS, an installer for Windows, a package and an AppImage for Linux |
| The presets | `release-presets/manage/default.json` |
| The store | The download stack's bucket (its `BuildStoreBucket` output; the variable `MANAGE_BUILD_STORE_BUCKET` in a workflow), prefix `crystal-lattice-manage/`; objects go after 30 days |
| The build workflow | `.github/workflows/build-crystal-lattice-manage.yml`: Test (the application's own tests and the tests of the release mechanism), Plan, Build (a matrix of the GitHub targets not stored yet), Record. Started by hand only. |
| The release workflow | `.github/workflows/release-crystal-lattice-manage.yml`: "Release from the build store" in the `manage-release` environment; `publish-from-store`, the smoke, the website's release documents |
| The domain | `https://download.crystallattice.dev/crystal-lattice-manage/`; the testing profile is on `download.crystallattice.dev.dynamicprogrammingsolutions.com` |
| The scripts | `manage:release:plan`, `:build`, `:publish`, `:current`, `:verify` at the repository root; tasks `Release: Manage: Plan`, `Build`, `Publish`, `Make Current`, `Smoke Test` |

**The verbs people use, and the plumbing.** People use `plan`, `run`
(`build` in npm), `release` (`publish` in npm) and `current`. The rest is
what the workflows and the machines run, and is not in the procedure:
`build` (one form), `store put|get|status|tests`, `targets`, `status`,
`publish-from-store` (what the release workflow runs for a tag), and `site`
(the website's metadata, for both products; the release workflow runs it).

**What `plan` checks.** The store (the ten forms), the
tag on the origin (free, naming this commit, or another), the version on the
download domain, and, for what is left to build, whether this machine has
`npm`, whether its Docker is running for the container, and whether the
machine of Windows ARM64 is named and answers over SSH.

**What makes a form count.** `build.py verify` passed, and the package check
of its system passed where the form was built: on this Mac for the bundle,
in the container for Linux ARM64, on the machine for Windows ARM64, and on
the runner with the check's own script for the two x64 targets. The record
carries the commit, the environment, the builder, every file's size and
digest, and, for the form with the tool, the tool's version and archives.

## Decisions kept here

- The release is unsigned: the publisher is told so with `--allow-unsigned`,
  and the website's metadata says it (the first-run task's D-60-2).
- Windows ARM64 is built on the Windows machine, named by the environment
  (D-70-9). Linux ARM64 is built in the Linux container on the Mac (Q-70-3).
- A release carries the released tool's version: the forms with the tool
  bundle the version that is current when they are built, and the record
  says which.
