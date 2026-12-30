# Release requirements

These are the portable requirements of releasing a Crystal Lattice product:
what a person or an agent can expect of it, whichever product they release.
They carry no completion state, because several products implement them.
Each product records how it applies them, and its own completion, in its own
specification.

A requirement states an expectation a person or an agent can check, not how
it is met. The bucket, the runner, the machine and the credentials are left
to each product, except where the choice is itself the expectation, as with
the names of the commands and the places of the documentation.

## The steps

| ID      | Requirement                                                                                                                                                                                                                                                                         |
| ------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| REL-001 | A product releases in three steps — plan, build, publish — and each step is one command of the product that a person or an agent starts.                                                                                                                                            |
| REL-002 | `plan` changes nothing. For a commit it says the version the commit declares, every form its release needs and where each is built, what the store holds, and whether the commit can be released now, naming everything that is missing and everything that would stop the release. |
| REL-003 | `build` makes the forms of the commit that the store lacks, where a preset says, and stores them. A form the store holds is not built again.                                                                                                                                        |
| REL-004 | `publish` is the deliberate act. It requires the commit's forms in the store, gives the commit its version tag, and from there nothing is built: what is released is what the store holds.                                                                                          |
| REL-005 | Every command ends with one line of JSON that says what it did. A command that could not finish exits with a nonzero code and a message that names the cause.                                                                                                                       |

## Builds by commit

| ID      | Requirement                                                                                                                                                                                                                                                                                                                  |
| ------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| REL-006 | A build is of a commit, never of a version label, and is stored under the commit's identifier.                                                                                                                                                                                                                               |
| REL-007 | A form is stored with a record: its digest, its size, where and when it was built, and which checks passed on the system it was built for.                                                                                                                                                                                   |
| REL-008 | A form counts for a release only after its checks passed where it was built. A commit is releasable only with every form its release needs. A build runs no tests of the repository (D-79-1): the push that brought the commit ran them, and a release is decided on what was pushed; what a build checks is what it builds. |
| REL-009 | Where each target is built is said by a release preset kept in the repository. A preset names exactly one environment for each target, and one that names an unknown environment, none, or two is refused with a message that says which line.                                                                               |
| REL-010 | An environment is where a build runs: this machine, a machine reached over SSH, a container, or a hosted runner. The same command runs in each. A machine is named outside the repository; no address is kept in the repository.                                                                                             |
| REL-011 | The command that builds and releases is the repository's current one, whatever commit it builds; the forms are built by the commit's own sources.                                                                                                                                                                            |
| REL-012 | Nothing builds on a push. A build starts through `build`, or when a person starts it for a named commit. A push runs tests.                                                                                                                                                                                                  |

## The release

| ID      | Requirement                                                                                                                                                                                                                    |
| ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| REL-013 | A release tags the commit it was built from. The tag's version equals the version the commit declares; a version is not stamped at release time.                                                                               |
| REL-014 | The tag is the release's only trigger: pushing it, or starting the release for a tag that exists. A release does not wait for an approval.                                                                                     |
| REL-015 | Before anything is tagged, the release checks what it will require and refuses otherwise, naming the cause: a form missing from the store, a tag that names another commit, a version already published with other content.    |
| REL-016 | The publication verifies every stored file against its record before anything is sent.                                                                                                                                         |
| REL-017 | A published version is immutable: a file is never replaced under its name. A repeated publication leaves what is already published with the same bytes and sends the rest; a file that is published with other bytes stops it. |
| REL-018 | After the publication the public downloads are checked from outside the publisher: the files, their digests, and what a user runs to install.                                                                                  |
| REL-019 | A release has a GitHub Release that holds the released files.                                                                                                                                                                  |

## Current

| ID      | Requirement                                                                                                                                         |
| ------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| REL-020 | "Current" is a switch of its own. A release can be published without moving it, and a published version can be made current later with one command. |
| REL-021 | Making a version current moves only what tells users which version to get; nothing is built and no form is uploaded.                                |

## A rehearsal

| ID      | Requirement                                                                                                                                                  |
| ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| REL-022 | A release can be rehearsed end to end against a testing target that users do not see: the same steps, the same checks, and a stop before the tag when asked. |

## Access for people and agents

| ID      | Requirement                                                                                                                                                                                                                      |
| ------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| REL-023 | A product's steps are npm scripts at the repository root, named `<product>:release:plan`, `<product>:release:build` and `<product>:release:publish`, with `<product>:release:current` for the switch. A VS Code task wraps each. |
| REL-024 | The commands run from any checkout of the repository and take the commit as an argument, the checkout's head by default. The product's name is the same in its scripts, its tag, its store prefix, its preset and its workflows. |
| REL-025 | A product's release command lives in the product's package. What several products share lives at the repository level.                                                                                                           |

## Verification and evidence

| ID      | Requirement                                                                                                                                                                                                                                          |
| ------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| REL-026 | A release is evidenced by what the release itself records: the run of its workflow, the digests the store and the download domain agree on, and the check from outside. The evidence stays with the release; the repository keeps a reference to it. |
| REL-027 | A product's application of this specification names, for each requirement, the test that proves it or the run that showed it.                                                                                                                        |

## Documentation and discovery

| ID      | Requirement                                                                                                                                                                                                                                                            |
| ------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| REL-028 | A product's README has a Release section with its commands and a link to its release page.                                                                                                                                                                             |
| REL-029 | A product's development docs have one release page: what a person needs to run the steps — the prerequisites and the credentials, the forms and where each is built, what each step prints, the rehearsal, the verification, and the failures met with their remedies. |
| REL-030 | A product's application of this specification is in the product's own specification, under its `docs/development/specifications/`, and says of each requirement here how it applies or why it does not.                                                                |
| REL-031 | The repository's development docs have one release page for all products: the pattern, a row per product with its commands and its links, and what the products share. The repository's README links to it.                                                            |
| REL-032 | Every page that describes a release names the commands as they are named at the repository root.                                                                                                                                                                       |

## Store channels

| ID      | Requirement                                                                                                                                                                                                                                                                                        |
| ------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| REL-033 | A product that publishes to a store channel — a package repository, an app store's testing track — names the channel as its publication target. `publish` sends the stored form to the channel and waits for the channel's own processing, which is the check of the destination for that product. |
| REL-034 | Such a product says which parts of this model apply to it: whether it has a "current", and where its version and its build number are declared.                                                                                                                                                    |

## The website

| ID      | Requirement                                                                                                                                                                                                                                                                                                                                                                                                                                                                           |
| ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| REL-035 | A product's release ends with the website naming the released version, without a step by hand.                                                                                                                                                                                                                                                                                                                                                                                        |
| REL-036 | The site and the documentation deploy automatically from the main branch, to staging and to production, without an approval. They can also be published from any branch, to production or to staging alone.                                                                                                                                                                                                                                                                           |
| REL-037 | A product declares its release — its version, and its build number when it has builds — in one place in its commit and bumps it with one script; whatever else carries the number follows that place (the spellings: REL-040). | Implemented (the tool: CLIREL-037; Manage and the desktop: version only) |
| REL-038 | Code a product ships inside a bundle or an archive for macOS is signed for distribution where it is built — a Developer ID identity, a secure timestamp, the hardened runtime for executables — so that what carries it can be notarized; what is not signed, the release says.                                                                                                                                                                                                       |
| REL-039 | A product's build runs the environments that share nothing — GitHub, each machine, each container — at the same time as the local targets and as each other when its preset says `parallel`, and one after another otherwise; GitHub's run is started first and followed last. The local targets always build one after another. What an environment builds is stored when it is done; a failure in one environment does not stop the others, and the failures are reported together. |
| REL-040 | A release is a version and a build, declared once as two fields in the product's one place (the model macOS and iOS use); each system reads a spelling derived from the pair and stores none of them: files, URLs, keys, the tag and the current marker carry `X.Y.Z-N` (no `N` for the first build); a Python package's metadata carries `X.Y.Z.postN`, generated from the pair; semver's `X.Y.Z+N` is build metadata, which semver's precedence ignores, so a product whose updater follows semver bumps the version for a build that must reach its users. | Implemented (the tool: CLIREL-041; the other products when they adopt a build) |
