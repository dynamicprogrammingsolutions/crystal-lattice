# Release

Status: Portable requirements written from the tool's and the application's
releases by commit. This specification records no completion state.

The release specification states what releasing any Crystal Lattice product
means. It is portable because five products release: the command-line tool,
Crystal Lattice Manage, the desktop application, the mobile application, and
the website. Each product releases differently in its details — different
forms, different machines, different publication targets — and the same way
in its shape: a plan that checks, a build that is stored, and one deliberate
act that publishes.

Several products implement one requirement, so a requirement has no single
completion state here. Each product records how it applies the portable
requirements, its technical details, its own requirements, and its own
completion in its own specification:

- The tool: `application/python/docs/development/specifications/release/`
- Crystal Lattice Manage:
  `desktop/crystal-lattice-manage/docs/development/specifications/release/`

- [Requirements](requirements.md): the numbered portable requirements

A requirement states an expectation a person or an agent can check, not how
it is met. Which runner builds a target, which bucket holds the store, and
how a machine is reached are left to each product, unless the choice is the
expectation itself, as with the names of the commands.

## Sources

| Kind | Source |
| --- | --- |
| Primary reference | `application/python/scripts/release_cli.py` with `release_base.py` and `build_store.py`, `scripts/release_presets.py`, `.github/workflows/build-crystal-lattice-cli.yml` and `release-crystal-lattice-cli.yml` |
| Secondary reference | `desktop/crystal-lattice-manage/scripts/release.py` and its two workflows |
| Shared code | `application/python/scripts/release_base.py` (the checks before a release), `scripts/release_presets.py`, `application/python/scripts/build_store.py`, `deploy/aws-cli-downloads/lib/common.sh` (the publishers' rules) |
| Decisions | `tasks/20261224-release-builds-by-commit.md`: D-70-1 to D-70-12, D-71-13, D-71-14, D-72-1 to D-72-7, D-78-1 to D-78-7 |

The specification is written in step with the implementations. The tool and
the application implement it. The desktop application, the mobile
application and the website are covered by its requirements and apply them
in their own tasks; their facts and what the model lacks for them are
recorded in the task of 2026-12-27.

## Scope

In scope: what a release is; the three steps and the current switch; builds
by commit and the store; presets and build environments; the tag, the
publication and its verification; what starts a build and what starts a
release; how people and agents reach the commands; what is documented where;
store channels; and the website's part in a release.

Specified elsewhere and referenced, not repeated:

- [Distribution and first run](../distribution-and-first-run/index.md): the
  forms a product ships in, where it is installed, signing, the first run
- [CLI distribution](../../../../application/python/docs/development/specifications/cli-distribution/index.md):
  the tool's archives, its Windows installers, and scenarios
- [Management application](../../../../desktop/crystal-lattice-manage/docs/development/specifications/management-application/index.md):
  the application itself
- The publishers' pages: `deploy/aws-cli-downloads/README.md` and
  `deploy/aws-manage-downloads/README.md`, for the download domain

Not yet covered: the keys and identities a signed release needs; what
happens to a release that must be withdrawn (a published version cannot be;
only "current" can move back); a hotfix policy; where the notes of a release
come from for a product without a GitHub Release.

## Model

- **Product.** Something users get: the tool, the application, a client, the
  website.
- **Commit.** The state of the repository a release is made of. It is the
  identity of everything built.
- **Target.** A system and an architecture a product is built for.
- **Form.** What a target yields: an archive, an installer, a disk image, a
  package, or an application with or without the tool.
- **Environment.** Where a build runs: this machine (`local`), a machine
  reached over SSH (`machine`), a container (`container`), or a hosted
  runner (`github`). A machine in the cloud is a machine.
- **Preset.** A file in the repository that says, for each target, the one
  environment that builds it.
- **Store.** A private place that holds, for each commit, the forms built
  from it, each with a record, and the result of the commit's tests.
- **Record.** What a form is stored with: its digest, its size, where and
  when it was built, and which checks passed.
- **Tag.** The version tag of a product, pointing at the commit it releases.
- **Current.** What tells users which version to get: a domain's marker, an
  installer's default, a website's latest.
- **Store channel.** A publication target with a gate of its own: a package
  repository, an app store's testing track.
- **Rehearsal.** The same steps against a testing target, touching nothing
  users see.

## Design principles

These are not requirements. They are how the tool and the application are
built, and what a product adopting the pattern is advised to follow.

- **A build is of a commit, and is stored.** Nothing that a release
  publishes is built during the release.
- **A release tags the commit it was built from.** The released files are
  the files that were built and checked; a version is not stamped on
  afterwards.
- **A form counts once.** It counts for a release after its checks passed on
  the system it was built for, and it is not built again.
- **The command is today's tooling.** Whatever commit it releases, the
  command that builds and releases is the repository's current one; the
  forms are built by the commit's own sources.
- **One deliberate act.** Pushing the tag is the release; before it, every
  step can be repeated without consequence.
- **Tests are witnessed elsewhere.** The tests of a released commit ran on a
  machine that is not the developer's, and their result is in the store.
- **An immutable version, a repeatable publication.** What is published does
  not change; saying the same thing again changes nothing.
- **The command tells before it acts.** A plan is one command, changes
  nothing, and names everything that would stop the next step.

## Behavior

### The three steps

A commit declares the version it would be released as, in one place, and
one script bumps it (`REL-037`). A product releases with three commands
(`REL-001`). `plan` looks and checks
(`REL-002`): for a commit, the version it declares, every form its release
needs and where each is built, what the store holds, and whether the commit
can be released now — naming what is missing, a tag that is taken, a version
already published, a machine that does not answer, a commit that is not on
the origin when GitHub is to build part of it. `build` makes and stores
what the store lacks (`REL-003`), in the environments a preset names
(`REL-009`, `REL-010`), one after another or together as the preset says
(`REL-039`), with the repository's current command (`REL-011`).
`publish` is the deliberate act (`REL-004`): it requires the store to be
complete, tags the commit (`REL-013`), and the tag starts the release
(`REL-014`), which verifies every stored file (`REL-016`), publishes
(`REL-017`), checks the public downloads from outside (`REL-018`), and gives
the release its GitHub Release (`REL-019`).

Every command ends with one line of JSON (`REL-005`), so that an agent can
read what happened and a person can see it.

### What starts what

Nothing builds on a push (`REL-012`). A build starts through `build`, which
starts the hosted part for the commit and waits for it, or by a person for a
named commit. A push to the main branch runs the tests. A release starts by
the tag only (`REL-014`).

### Current

A release normally makes its version current. It can leave the current
version alone, and a published version can be made current later with one
command that uploads nothing (`REL-020`, `REL-021`). Moving current back to
an earlier version is the one withdrawal a published product allows.

### A rehearsal

The publication has a testing target: the same steps, the same checks,
nothing users see (`REL-022`). A rehearsal stops before the tag when asked.

### People and agents

The three steps and the switch are npm scripts at the repository root, one
family per product (`REL-023`), and they take the commit as an argument
(`REL-024`). A product's command lives in its package; what products share
lives at the repository level (`REL-025`).

### Store channels

A product that publishes to a store channel sends the stored form to the
channel and waits for the channel's processing (`REL-033`). Such a product
says which parts of the model apply to it (`REL-034`): a testing track has
no "current", and Apple refuses a second build of the same version and
build number, so both numbers are declared by the commit.

### The website

A product's release ends with the website naming the released version, by
the release itself (`REL-035`). The release publishes the website's release
documents to the download domain and starts the website's deployment when
they changed; the website's build fetches the documents from the domain, so
nothing in a release changes the repository (decided 2026-12-28, `Q-74-1`).
The site and the documentation deploy
automatically from the main branch, and can be published from any branch,
to production or to staging alone; no deployment waits for an approval
(`REL-036`, decided 2026-12-27).

## Platform facts

These are properties of the systems a release meets, not requirements or
completion state. They decide what a product must provide.

| Fact | Consequence for a product |
| --- | --- |
| Signing and notarizing for macOS, and building for iOS, need a Mac: its toolchain, and a keychain or secrets that hold the identities | These targets are built in `local` or `github` (a macOS runner), never in a container or on a non-Apple machine |
| GitHub's macOS runners were unavailable for the tool's macOS builds three times on 2026-12-23, and building macOS on GitHub is redundant while a release is driven from a Mac | A product's preset builds its macOS forms on a Mac |
| Windows installers are checked on Windows | Their check runs on the machine or runner that built them |
| Linux ARM64 runs natively on ARM hardware or in an emulation container | Its environment is `container` or an ARM machine |
| A container has no repository of its own, and its image changes for reasons of its own | The commit's tree is copied in as the build starts; the image is rebuilt when its Dockerfile changes, and holds only what the build command needs to run |
| Apple's App Store Connect refuses a second upload of the same version and build number | A store product declares both numbers in its commit, and its plan asks the channel before building |
| A push made with a workflow's own token starts no workflow | A workflow that commits to the repository starts what that commit should start by itself |
| The role the workflows assume trusts the main branch and the version tags only | A build workflow is started from the main branch, for any commit: `build` starts it so; a person who starts it by hand does so from `main` too |
| A copy from the store fails now and then for no reason the store gives | A fetch is tried again before a form counts as not there, and a form that cannot be fetched is named with the reason |
| A publication time written into a file makes two publications of one release differ | The time of a version's first publication stays with the version; a repetition writes the bytes it wrote before |
| A private bucket answers a missing key with "forbidden" to a caller that may not list its prefix | A role that asks whether something is there must be allowed to list it |
| The main branch takes changes through a pull request with an approval, which a workflow cannot give itself, and GitHub Actions cannot open pull requests in the repository | Nothing in a release changes the repository: what the website shows of a release is published to the download domain, and the website's build fetches it there |
| Tauri's bundler (2.13) notarizes the application bundle it signed but staples neither the bundle nor a disk image, and does not notarize the image | A product built with Tauri finishes the signing itself: the staple of the bundle, and the image's signature, notarization and staple |
| Apple's notarization service unpacks an archive a bundle carries and inspects the binaries in it | An archive a product carries inside a bundle for macOS holds only binaries signed with a secure timestamp, or none |
| A domain behind a cache serves an old file for a while after it changed | A publication waits for the cache before it checks from outside |

## Ownership

| Responsibility | Owner |
| --- | --- | --- |
| This specification | Cross-package; extended in step with each product |
| The mechanism the products share | `application/python/scripts/release_base.py`, `build_store.py`, `scripts/release_presets.py`, `deploy/aws-cli-downloads/lib/common.sh` |
| Reference implementations | `application/python/scripts/release_cli.py` (the tool), `desktop/crystal-lattice-manage/scripts/release.py` (the application) |
| The tool's application of this specification | `application/python/docs/development/specifications/release/` |
| The application's application of this specification | `desktop/crystal-lattice-manage/docs/development/specifications/release/` |
| The desktop application's, the mobile application's and the website's | Not yet; each in its own package when it adopts the pattern |
