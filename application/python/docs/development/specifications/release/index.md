# CLI release

Status: The command-line tool releases by commit through the three steps.
Every requirement is `Implemented` and verified by its tests, and the
releases of 0.2.5 — the first, and its repetition on 2026-12-27 — showed
the whole path, and the tool's `container` environment was built and
proven on 2026-12-28. The store channels and the documentation site's rule
are not the tool's.

This specification records how the portable release requirements apply to
the command-line tool (`crystal-lattice-cli`). The portable requirements are
at `docs/development/specifications/release/` and are referenced here by
their `REL-###` identifiers.

- [Requirements and evidence](requirements.md): each applied portable
  requirement and each requirement of the tool's own, with completion state
- [Releasing the tool](../releases.md): the procedure for a person

## Layers

This specification has three layers:

1. **Application of the portable requirements.** Each `CLIREL-###` row that
   references an `REL-###` states how that requirement applies to the tool.
2. **Technical details.** The names, the files and the commands, below.
3. **The tool's own requirements.** What the model does not state because it
   is the tool's alone: the forms, the version's source, the targets'
   environments.

## How the portable requirements apply

| Group | How it applies to the tool |
| --- | --- |
| The steps | `cli:release:plan`, `cli:release:build` and `cli:release:publish` run `plan`, `run` and `release` of `application/python/scripts/release_cli.py`; `cli:release:current` runs `current`. Each ends with one line of JSON. |
| Builds by commit | The six archives of a commit are stored under `crystal-lattice-cli/<commit>/<target>/` in the profile's store bucket, each with `record.json`, a Windows target's `setup.exe` beside its archive. (Until 2026-12-29 the build workflow also ran the repository's tests and wrote `tests.json`; a build runs none now, D-79-1: the push ran them.) `release-presets/cli/default.json` builds the two Mac targets on this Mac and Windows ARM64 on a machine, and gives the other three to GitHub. |
| The release | The tag `crystal-lattice-cli-v<version>` starts "Release crystal-lattice-cli": the six archives and the two Windows installers are taken from the store, verified, given the GitHub Release, and published by `deploy/aws-cli-downloads/publish-assets.sh` with the two one-line installers and `latest.txt`. |
| Current | `latest.txt` on the download domain. `publish` moves it unless `--no-current`; `cli:release:current -- --version <version>` moves it later and uploads nothing but the marker. |
| A rehearsal | `--profile test` addresses the testing domain; `--draft` stops after the draft GitHub Release. |
| Access for people and agents | The scripts at the repository root, the tasks `Release: CLI: …`, and one JSON line per command. The commit is `--sha` (default: the checkout's head). |
| Store channels | Does not apply: the tool publishes to its own domain and to GitHub. |
| The website | The release workflow writes the website's release documents from what the domains serve and publishes them to the download domain as `website-release.yaml` under each product's prefix; the website's build fetches them. Nothing is committed (`Q-74-1`). |

## Technical details

| What | Where it is |
| --- | --- |
| The command | `application/python/scripts/release_cli.py`; `release_base.py`, `build_store.py` beside it; `scripts/release_presets.py` at the root |
| The release | `application/python/pyproject.toml`, `[tool.crystal-lattice]`: the version and its build; `[project] version` is the Python spelling generated from the pair, and `release_base.py` spells each system's; `cli:release:version` bumps the patch and the documentation's references, `cli:release:build-number` the build |
| The tag | `crystal-lattice-cli-v<version>` |
| The forms | Six archives, `crystal-lattice-python-runtime-v<version>-<target>.tar.gz` or `.zip`, for `linux-amd64`, `linux-arm64`, `darwin-amd64`, `darwin-arm64`, `windows-amd64`, `windows-arm64`; and a `setup.exe` for each Windows target, `crystal-lattice-cli-v<version>-windows-<x64|arm64>-setup.exe`, compiled from its archive |
| The presets | `release-presets/cli/default.json` (Mac first) and `release-presets/cli/github.json` (everything on GitHub) |
| The store | The download stack's bucket (its `BuildStoreBucket` output; the variable `CLI_BUILD_STORE_BUCKET` in a workflow), prefix `crystal-lattice-cli/`; objects go after 30 days |
| The build workflow | `.github/workflows/build-crystal-lattice-cli.yml`: Test, Plan, Build (a matrix of the GitHub targets not stored yet), Record. Started by hand only. |
| The release workflow | `.github/workflows/release-crystal-lattice-cli.yml`: "Release from the build store" in the `cli-release` environment; `publish-from-store`, the smoke, the website's release documents |
| The domain | `https://download.crystallattice.dev/crystal-lattice-cli/`; the testing profile: `https://download.crystallattice.dev.dynamicprogrammingsolutions.com/crystal-lattice-cli/` |
| The scripts | `cli:release:version`, `:plan`, `:build`, `:publish`, `:current`, `:verify` at the repository root; tasks `Release: CLI: Bump Patch Version`, `Plan`, `Build`, `Publish`, `Make Current`, `Smoke Test` |

**The verbs people use, and the plumbing.** People use `plan`, `run`
(`build` in npm), `release` (`publish` in npm) and `current`. The rest is
what the workflows and the machines run, and is not in the procedure:
`build` (one archive), `store put|get|status|tests`, `targets`, `status`,
`publish-from-store` (what the release workflow runs for a tag) and `site`
(the website's document, from the released commit's records).

**What `plan` checks.** The store (the six archives and the two Windows installers),
the tag on the origin (free, naming this commit, or another), the version on
the download domain (published, current, a newer one current), and, for what
is left to build, whether this machine has `uv` and the release key for
the local Mac targets, and whether the machine of Windows ARM64 is named
(from `cli-release.env` or `--machine`) and answers over SSH. The
first three that block stop `release` too, with the same words.

**Scenarios a form must pass.** The extracted-archive smoke everywhere; the
Bash installer's where there is a Bash installer; the PowerShell installer's
on Windows. They run where the archive was built, through
`run_distribution_smoke.py`.

## Decisions kept here

- The Intel Mac target is built on this Mac under Rosetta (`via: rosetta`)
  until an EC2 Mac is set up (D-70-2).
- Windows ARM64 is built on the Windows machine, named by the environment
  (`machine`; D-70-9).
- The release is a version and a build, declared once as a pair (D-78-5;
  D-78-1's `X.Y.Z-N` is the file spelling of it, D-78-6 and D-78-7 Python's
  and semver's): a minor adjustment is the next build of the version, not a
  new version; `--target` selects what a build builds (D-78-2); the release
  environment is one file per program under `~/.config/crystal-lattice`
  (D-78-3).
- The tool's `container` environment is built (Q-70-3, 2026-12-28), as
  the template for the other products: the shared image helpers are
  `scripts/build_container.py`, and the application's build uses them too.
  The default preset keeps the Linux targets on GitHub; `container.json`
  builds them in the container (the user, 2026-12-28).
