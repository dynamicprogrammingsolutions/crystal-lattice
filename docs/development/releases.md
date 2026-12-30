# Releases

Every Crystal Lattice product releases the same way: a plan that looks and
checks, a build that is stored, and one deliberate act that publishes. This
page is the map: the pattern, one row per product, what starts what, what
the products share, and where everything is documented. Each product's own
page has the procedure, and the [release specification](specifications/release/index.md)
states what a release must hold to.

Run every command from the repository root.

## The three steps

| Step      | What it does                                                                                                                                                                                                                                                                                                                                                                                                                                                    | What can go wrong                                                                            |
| --------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------- |
| `plan`    | Looks, and changes nothing. For a commit: the version it declares, every form its release needs and where each is built, what the store holds, and whether the commit can be released now. It names what is missing and what would stop the release: a form or the tests not in the store, a tag that names another commit, a version already published, a machine that does not answer, a commit that is not on the origin when GitHub is to build part of it. | Nothing: it is safe to run at any time.                                                      |
| `build`   | Makes the forms the store lacks, where the release preset says: on this machine, on a machine over SSH, in a container, or on GitHub (which it starts and waits for) — one after another, or together when the preset says `parallel` (GitHub first and last). Each form is checked on the system it was built for and stored with its record.                                                                                                                  | A machine that is off, a tool this machine lacks. `plan` says so before.                     |
| `publish` | The deliberate act. It requires the store to be complete, pushes the version tag, and the tag starts the release: the stored files are verified, given the GitHub Release, published to the download domain, checked from outside, and the website's release documents are published to the download domain. Nothing is built.                                                                                                                                  | A failed run can be repeated: a file already published with the same bytes is left as it is. |

`current` is a switch of its own: a release normally makes its version the
current one; it can leave the current version alone, and a published
version can be made current later with one command.

## The products

| Product                           | Commands                                                                                                  | Releases to                                                      | Its page                                                                                                     | Its application of the specification                                                                    |
| --------------------------------- | --------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------- |
| The command-line tool (`cli`)     | `npm run cli:release:plan`, `cli:release:build`, `cli:release:publish`, `cli:release:current`             | GitHub Release and the download domain; `latest.txt` is current  | [Releasing the tool](../../application/python/docs/development/releases.md)                                  | [CLI release](../../application/python/docs/development/specifications/release/index.md)                |
| Crystal Lattice Manage (`manage`) | `npm run manage:release:plan`, `manage:release:build`, `manage:release:publish`, `manage:release:current` | GitHub Release and the download domain; `latest.json` is current | [Releasing by commit](../../desktop/crystal-lattice-manage/docs/development/releases.md#releasing-by-commit) | [Manage release](../../desktop/crystal-lattice-manage/docs/development/specifications/release/index.md) |
| Desktop for macOS                 | Its candidate path of today, [below](#desktop-for-macos-today)                                            | GitHub Release and the download domain                           | [The desktop's page](../../desktop/crystal-lattice-control-desktop-rn/README.md)                             | Not on the pattern yet                                                                                  |
| Mobile for iOS                    | Its TestFlight path of today, [below](#mobile-for-ios-today)                                              | TestFlight                                                       | [The mobile app's page](../../mobile/crystal-lattice-control-rn/README.md)                                   | Not on the pattern yet                                                                                  |
| The website                       | Deployed on a push that touches it, [below](#what-starts-what)                                            | Staging, then production                                         | [The website's content system](../../landing_page/docs/development/content-system.md)                        | Not on the pattern yet                                                                                  |

Each product's command takes the commit as `--sha` (default: the
checkout's head), so a release can be made from any checkout of the
repository:

```bash
npm run cli:release:plan -- --sha <commit>
npm run manage:release:plan -- --sha <commit>
```

Every command ends with one line of JSON that says what it did, so an agent
can read the result and a person can see it. `cli:release:verify` and
`manage:release:verify -- --version <version>` run the public smoke of each
product. Each product declares its version in one place and bumps it with
one script: `cli:release:version` for the tool, `manage:release:version` for
the application.

A release is declared as a version and a build — the model macOS and iOS
use — and each system reads its own spelling of the pair, derived by
`application/python/scripts/release_base.py`: files, URLs, the tag and the
download domain carry `0.2.7-2` (a first build is `0.2.7`); Python's
metadata, and so the program's `--version`, `0.2.7.post2`; semver
`0.2.7+2`, which semver's precedence ignores, so a product whose builds
must reach its users through an updater bumps the version instead. The
tool declares the pair in `[tool.crystal-lattice]` of its
`pyproject.toml`; `npm run cli:release:build-number` raises the build, and
the version bump starts the builds again. The file spelling uses `-`, not
semver's `+`: the download domain does not serve a `+` in a URL
(2026-12-29).

**The release environment.** Nothing of the machine a release runs on is in
the repository, and nothing has to be exported by hand: each program's
commands read `~/.config/crystal-lattice/<program>-release.env` at start
(`cli-release.env`, `manage-release.env`, `desktop-release.env`), which
include the shared concerns (`apple-release.env`, the signing key;
`windows-build.env`, the Windows build machine) and set the AWS region. A
command that misses a value it needs stops before doing anything and names
it and the file; what the process already has wins. The format and the
rule are `scripts/release_environment.py`; the desktop's npm scripts run
through `scripts/with_release_env.py`.

**Building some targets.** `npm run cli:release:build -- --target <name>`
(repeatable) builds only those targets, in every environment; what the
store holds for the others stays, and a publication still needs them all.

## What starts what

- **A push to `main` runs the tests.** Nothing is built on a push.
- **A build starts through `build`**, which starts the build workflow for
  the commit's GitHub targets and waits for it, or when a person starts the
  workflow for a named commit.
- **A release starts by its tag only**: pushing
  `crystal-lattice-cli-v<version>` or `crystal-lattice-manage-v<version>`,
  or `publish` starting the release workflow for a tag that exists. No
  release waits for an approval.
- **The website and the docs deploy on a push to `main`** that touches
  them (`.github/workflows/deploy-static-sites.yml`): staging and
  production, with no review. Publishing them from another branch, or to
  staging alone, is the website's next step (`REL-036` of the release
  specification).
- **A release updates the website by itself, through the download domain**:
  its workflow writes the website's two release documents from what the
  domains serve and publishes them as
  `<base-url>/crystal-lattice-cli/website-release.yaml` and
  `<base-url>/crystal-lattice-manage/website-release.yaml`
  (`deploy/aws-cli-downloads/publish-website-release.sh`). The website's
  build fetches both before Astro runs (`yarn fetch:releases`, strict in a
  build), so the website can only show what the domains serve; the two files
  in the repository are the fallback for a site built where the domain does
  not answer. When either document changed, the release starts the website's
  deployment. Nothing is committed: the rules of the `main` branch want a
  pull request with an approval, which a workflow cannot give itself
  (`Q-74-1`, decided 2026-12-28). Release the tool first: the application
  carries the tool's released archives. The tool's release makes both of its
  Windows installers — the one-line PowerShell installer and the
  `setup.exe` of each Windows target — beside the archives (decided
  2026-12-29); nothing of the tool waits for the application's release.

## What the products share

| What                                                 | Where                                                                                                                     |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| The release presets, one directory per product       | `release-presets/<product>/` — [their format](../../release-presets/README.md)                                            |
| The checks before a release, the targets, the errors | `application/python/scripts/release_base.py`                                                                              |
| The store (what a commit's forms are kept in)        | `application/python/scripts/build_store.py`; the download stack's bucket                                                  |
| The publishers' shared rules                         | `deploy/aws-cli-downloads/lib/common.sh`                                                                                  |
| The download domain's stacks and publishers          | `deploy/aws-cli-downloads/`, `deploy/aws-manage-downloads/`                                                               |
| The tool's command                                   | `application/python/scripts/release_cli.py`                                                                               |
| The application's command                            | `desktop/crystal-lattice-manage/scripts/release.py`                                                                       |
| Reaching a machine, reaching a container             | `scripts/build_machine.py`, `scripts/build_container.py`; each product brings its own Dockerfile beside its build command |

**The verbs people use, and the plumbing.** People use `plan`, `build`,
`publish` and `current`. In each product's command they are `plan`, `run`,
`release` and `current`. The rest is what the workflows and the machines
run, and is not part of the procedure: `build` (one form), `store …`,
`targets`, `status`, and `publish-from-store` (what the release workflow
runs for a tag).

## VS Code tasks

Open **Tasks: Run Task** and filter for `Release:`.

| Task                                  | Command                            |
| ------------------------------------- | ---------------------------------- |
| `Release: CLI: Bump Patch Version`    | `npm run cli:release:version`      |
| `Release: CLI: Bump Build Number`     | `npm run cli:release:build-number` |
| `Release: CLI: Plan`                  | `npm run cli:release:plan`         |
| `Release: CLI: Build`                 | `npm run cli:release:build`        |
| `Release: CLI: Publish`               | `npm run cli:release:publish`      |
| `Release: CLI: Make Current`          | `npm run cli:release:current`      |
| `Release: CLI: Smoke Test`            | `npm run cli:release:verify`       |
| `Release: Manage: Bump Patch Version` | `npm run manage:release:version`   |
| `Release: Manage: Plan`               | `npm run manage:release:plan`      |
| `Release: Manage: Build`              | `npm run manage:release:build`     |
| `Release: Manage: Publish`            | `npm run manage:release:publish`   |
| `Release: Manage: Make Current`       | `npm run manage:release:current`   |
| `Release: Manage: Smoke Test`         | `npm run manage:release:verify`    |

## Desktop for macOS today

The desktop application is not on the pattern yet: its workflow starts by
hand on `main`, a first run builds, signs and notarizes a candidate, and a
second run publishes that candidate by its run id. Its build number is not
declared by the commit. Its version is: in one place, the lane's
`DEFAULT_MARKETING_VERSION`, which the Xcode project follows, bumped by one
script like the other products (0.2.7 since 2026-12-29, the other products'
number). Its publication writes the website's release document to the
download domain, as the other releases do, and starts the website's
deployment when it changed. What the pattern lacks for it is recorded in
`tasks/20261224-release-builds-by-commit.md`.

These commands do not publish a download:

| Purpose                                                   | Command                                                   | VS Code task                                               |
| --------------------------------------------------------- | --------------------------------------------------------- | ---------------------------------------------------------- |
| Bump the version (`0.2.7` -> `0.2.8`, or a version given) | `npm run desktop:release:version`                         | `Release: Desktop: Bump Patch Version`                     |
| Run the desktop release verification lane                 | `npm run desktop:macos:release:verify`                    | `Release: Desktop: Verify Locally`                         |
| Build an unsigned universal archive                       | `npm run desktop:macos:release:build`                     | `Release: Desktop: Build Unsigned Universal Archive`       |
| Build a signed, notarized, and stapled DMG                | `MACOS_BUILD_NUMBER=<number> npm run desktop:macos:build` | `Release: Desktop: Build Signed and Notarized DMG Locally` |

The official path is two-stage: a candidate build, then its publication.

| Sequence                                                              | Command                                                                         | VS Code task                                     |
| --------------------------------------------------------------------- | ------------------------------------------------------------------------------- | ------------------------------------------------ |
| 1. Start the candidate build from `main`                              | `MACOS_BUILD_NUMBER=<number> npm run desktop:macos:release:candidate:start`     | `Release: Desktop: Start GitHub Candidate Build` |
| 2. Watch the candidate workflow                                       | `npm run desktop:macos:release:watch`                                           | `Release: Desktop: Watch Latest GitHub Run`      |
| 3. Review its commit, DMG checksum, metadata, and notarization result | Inspect the completed GitHub Actions run and record its run ID                  | —                                                |
| 4. Publish the reviewed candidate                                     | `DESKTOP_CANDIDATE_RUN_ID=<run-id> npm run desktop:macos:release:publish:start` | `Release: Desktop: Publish GitHub Candidate`     |
| 5. Watch publication and CDN verification                             | `npm run desktop:macos:release:watch`                                           | `Release: Desktop: Watch Latest GitHub Run`      |

## Mobile for iOS today

The mobile application is not on the pattern yet: its workflow starts by
hand on `main`, and a run builds the signed IPA and uploads it to TestFlight
in the same step. Its build number is chosen while building. What the
pattern lacks for it is recorded in the same task.

Local builds need the pinned Ruby/Bundler dependencies and an ignored
`mobile/crystal-lattice-control-rn/fastlane/.env` with the App Store Connect
and read-only `match` credentials.

| Purpose                                          | Command                                                               | VS Code task                                        |
| ------------------------------------------------ | --------------------------------------------------------------------- | --------------------------------------------------- |
| Run release verification                         | `npm run mobile:ios:release:verify`                                   | `Release: Mobile iOS: Verify Locally`               |
| Build a signed IPA without uploading it          | `npm run mobile:ios:release:build`                                    | `Release: Mobile iOS: Build Signed IPA Locally`     |
| Verify, build, and upload to internal TestFlight | `TESTFLIGHT_CHANGELOG="<text>" npm run mobile:ios:release:testflight` | `Release: Mobile iOS: Upload to TestFlight Locally` |

| Sequence                                                      | Command                                                             | VS Code task                                          |
| ------------------------------------------------------------- | ------------------------------------------------------------------- | ----------------------------------------------------- |
| 1. Run verification and create a signed IPA without uploading | `npm run mobile:ios:testflight:build:start`                         | `Release: Mobile iOS: Start GitHub Build Only`        |
| 2. Watch the build-only run                                   | `npm run mobile:ios:testflight:watch`                               | `Release: Mobile iOS: Watch Latest GitHub Run`        |
| 3. Start the internal TestFlight upload                       | `TESTFLIGHT_CHANGELOG="<text>" npm run mobile:ios:testflight:start` | `Release: Mobile iOS: Start GitHub TestFlight Upload` |
| 4. Watch the upload run                                       | `npm run mobile:ios:testflight:watch`                               | `Release: Mobile iOS: Watch Latest GitHub Run`        |

Android has development builds and no production release path.

## Where a release is documented

| Place                                        | What it holds                                                                                                                                                   |
| -------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| The repository's README                      | A paragraph that leads here                                                                                                                                     |
| This page                                    | The pattern, the products, what starts what, what is shared                                                                                                     |
| A product's README                           | Its commands and a link to its release page                                                                                                                     |
| A product's release page                     | What a person needs: prerequisites and credentials, the forms and where each is built, what each step prints, the rehearsal, the verification, the failures met |
| A product's application of the specification | How each requirement applies to it, and its state with evidence                                                                                                 |
| The publishers' and the presets' pages       | The domain's stack and its recovery; the preset format                                                                                                          |

## Documentation

- [Release specification](specifications/release/index.md): the portable requirements and their model
- [Releasing the tool](../../application/python/docs/development/releases.md)
- [Releasing the application](../../desktop/crystal-lattice-manage/docs/development/releases.md#releasing-by-commit)
- [The tool's download infrastructure and release recovery](../../deploy/aws-cli-downloads/README.md)
- [The application's publisher](../../deploy/aws-manage-downloads/README.md)
- [Release presets](../../release-presets/README.md)
- [VS Code task definitions](../../.vscode/tasks.json) and [root command definitions](../../package.json)
