# CLI release requirements

Each row that references an `REL-###` applies that portable requirement to
the command-line tool. The tool's own requirements follow in their own
sections. A state describes the complete requirement; partial evidence is
recorded in the evidence column without promoting an incompletely covered
requirement to verified. Where verification is automated, the evidence names
the test that proves it, by its name, or the run that showed it.

The portable requirements are at
`docs/development/specifications/release/requirements.md`; their meanings
are stated there and are not repeated here.

Shared references: the tool's 0.2.5 was released from commit `b289b181d` by
run [51859754820](https://github.com/dynamicprogrammingsolutions/crystal-lattice/actions/runs/51859754820)
([the release](https://github.com/dynamicprogrammingsolutions/crystal-lattice/releases/tag/crystal-lattice-cli-v0.2.5));
its forms were built in three environments and stored on 2026-12-25 and
2026-12-26.

## The steps

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| CLIREL-001 | Applies REL-001. The tool releases with `cli:release:plan`, `cli:release:build` and `cli:release:publish`, which run `plan`, `run` and `release` of its command. | Implemented | Automated | Documented | [`test_root_package_json_exposes_the_release_commands_of_both_products`](../../../../tests/test_cli_download_release_scripts.py); [Releasing the tool](../releases.md) |
| CLIREL-002 | Applies REL-002. `plan` says the version, each target's environment, what the store holds, and whether the commit can be released: the store, the tag on the origin, the version on the domain, and what this machine could still build. | Implemented | Automated | Documented | [`test_the_plan_says_whether_the_commit_can_be_released`](../../../../tests/test_release_driver.py); [`test_what_the_store_lacks_is_named_and_stops_the_release`](../../../../tests/test_release_checks.py) |
| CLIREL-003 | Applies REL-003. `run` builds the targets not stored yet where the preset says — the local ones here, the machine's on its machine — stores them, and has GitHub's built by the build workflow, which it starts and waits for. | Implemented | Automated | Documented | [`test_the_driver_builds_here_dispatches_the_rest_and_reports_the_store`](../../../../tests/test_release_driver.py); `cli:release:build` of `9354c35a4` on 2026-12-27: the two Mac targets built here and stored, GitHub's three by [run 52173919132](https://github.com/dynamicprogrammingsolutions/crystal-lattice/actions/runs/52173919132) |
| CLIREL-004 | Applies REL-004. `release` requires the six archives, the two Windows installers and the tests record in the store, pushes the tag, and the release workflow builds nothing. | Implemented | Automated | Documented | [`test_release_refuses_a_commit_that_is_not_completely_in_the_store`](../../../../tests/test_release_driver.py); [`test_the_builds_reach_the_release_through_the_store_not_artifacts`](../../../../tests/test_cli_download_release_scripts.py); [run 51859754820](https://github.com/dynamicprogrammingsolutions/crystal-lattice/actions/runs/51859754820) |
| CLIREL-005 | Applies REL-005. Every command prints one JSON line last, and exits 1 with `error: …` when it cannot finish. | Implemented | Automated | Documented | [`test_what_the_store_lacks_is_named_and_stops_the_release`](../../../../tests/test_release_checks.py); every driver test reads the last line as JSON |

## Builds by commit

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| CLIREL-006 | Applies REL-006. The six archives of a commit are stored under `crystal-lattice-cli/<commit>/<target>/`, each with `record.json`; a Windows target's installer is stored beside its archive and named in its record. | Implemented | Automated | Documented | [`test_what_counts_as_built_is_stored_with_its_record`](../../../../tests/test_build_store.py) |
| CLIREL-007 | Applies REL-007. A record holds the archive's digest and size, the builder, the time, and the scenarios that passed. | Implemented | Automated | Documented | [`test_a_build_records_the_archive_after_its_scenarios_passed`](../../../../tests/test_release_cli.py) |
| CLIREL-008 | Applies REL-008. An archive is stored after its scenarios passed where it was built; the build workflow writes `tests.json` only after its test job passed; a release requires both. | Implemented | Automated | Documented | [`test_status_is_complete_only_with_every_archive_and_the_tests`](../../../../tests/test_build_store.py); [`test_a_failing_scenario_leaves_no_record`](../../../../tests/test_release_cli.py) |
| CLIREL-009 | Applies REL-009. `release-presets/cli/` holds `default.json` and `github.json`; a file that leaves a target out, names an unknown environment, or names two is refused with its line. | Implemented | Automated | Documented | [`test_every_preset_of_the_tool_names_every_target_exactly_once`](../../../../tests/test_release_presets.py), [`test_a_preset_that_cannot_be_used_says_what_is_wrong`](../../../../tests/test_release_presets.py) |
| CLIREL-010 | Applies REL-010. The tool builds in `local`, `machine`, `github` and `container`. The image is `linux.Dockerfile` beside the command, built through `scripts/build_container.py`; what runs inside is this same command. The default preset keeps the Linux targets on GitHub; `container.json` builds them in the container. | Implemented | Automated | Documented | [`test_a_machine_is_named_by_an_option_or_by_the_environment`](../../../../tests/test_release_driver.py), [`test_what_a_machine_streams_lands_where_builds_are_kept_and_is_checked`](../../../../tests/test_release_driver.py), [`test_the_tool_builds_in_the_container_and_the_result_is_checked_here`](../../../../tests/test_build_container.py), [`test_a_build_that_fails_in_the_container_is_reported_and_the_container_gone`](../../../../tests/test_build_container.py), [`test_the_image_is_built_when_missing_or_older_than_its_files`](../../../../tests/test_build_container.py); the build of `acb2e01c75c4`'s `linux-arm64` in the container, 2026-12-28 |
| CLIREL-011 | Applies REL-011. The command is this repository's; a commit's sources are checked out into a scratch worktree for its build, and today's publishers are laid over the commit's checkout for its publication. | Implemented | Automated | Documented | [`test_only_a_runners_checkout_is_built_in_place`](../../../../tests/test_release_manage.py) (the rule both commands share); the current of an older tag on the testing domain, 2026-12-27 |
| CLIREL-012 | Applies REL-012. The build workflow starts by hand only; `cli:release:build` starts it for the commit. | Implemented | Automated | Documented | [`test_the_builds_reach_the_release_through_the_store_not_artifacts`](../../../../tests/test_cli_download_release_scripts.py); the pushes of `60ff8e2ac` and `96520011a` to `main` on 2026-12-27 started the CI only; the build of `9354c35a4` started through the command ([run 52173919132](https://github.com/dynamicprogrammingsolutions/crystal-lattice/actions/runs/52173919132)) |

## The release

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| CLIREL-013 | Applies REL-013. The tag's version equals `project.version` of the commit; the archives' version equals it too. | Implemented | Automated | Documented | [`test_release_refuses_when_an_archive_declares_another_version_than_the_commit`](../../../../tests/test_release_driver.py), [`test_publish_refuses_a_tag_whose_version_the_commit_does_not_declare`](../../../../tests/test_release_driver.py) |
| CLIREL-014 | Applies REL-014. The tag starts the workflow; a tag that exists is released by `release` starting the workflow for it. The `cli-release` environment has no required reviewers (D-71-13). | Implemented | Automated | Documented | [`test_release_of_a_tag_that_exists_starts_the_release_workflow`](../../../../tests/test_release_driver.py); [`test_release_oidc_configuration_restricts_environment_to_release_tags`](../../../../tests/test_cli_download_release_scripts.py); the environments' reviewers were removed on 2026-12-27 (D-71-13) |
| CLIREL-015 | Applies REL-015. `release` refuses on an incomplete store, a missing tests record, or a tag that names another commit, and says which. | Implemented | Automated | Documented | [`test_release_refuses_a_commit_that_is_not_completely_in_the_store`](../../../../tests/test_release_driver.py), [`test_release_refuses_a_local_tag_that_names_another_commit`](../../../../tests/test_release_driver.py); [`test_a_tag_that_names_another_commit_says_to_bump_the_version`](../../../../tests/test_release_checks.py) |
| CLIREL-016 | Applies REL-016. `publish-from-store` fetches the archives and verifies each against its record before the GitHub Release and the domain. | Implemented | Automated | Documented | [`test_what_is_fetched_is_verified_and_what_is_missing_is_named`](../../../../tests/test_build_store.py), [`test_a_copy_that_fails_once_is_tried_again_and_one_that_keeps_failing_names_its_reason`](../../../../tests/test_build_store.py) |
| CLIREL-017 | Applies REL-017. The tool's publisher compares an archive that is published under its name with the release's bytes: the same are left, others stop the publication; the GitHub Release's assets that are there with the same size are not sent again. | Implemented | Automated | Documented | [`test_the_publisher_repeats_a_publication_and_refuses_other_bytes`](../../../../tests/test_cli_download_release_scripts.py); the release of 0.2.5 repeated on production, [run 52177493415](https://github.com/dynamicprogrammingsolutions/crystal-lattice/actions/runs/52177493415): six archives left as they were, no asset sent again |
| CLIREL-018 | Applies REL-018. The release workflow waits for the cache and runs `deploy/aws-cli-downloads/smoke.sh` from outside: the files, and the installers. | Implemented | Automated | Documented | [`test_release_workflow_verifies_public_downloads_after_publication`](../../../../tests/test_cli_download_release_scripts.py); the smoke of [run 51859754820](https://github.com/dynamicprogrammingsolutions/crystal-lattice/actions/runs/51859754820) |
| CLIREL-019 | Applies REL-019. The GitHub Release holds the six archives and the two Windows installers; `--draft` leaves it as a draft. | Implemented | Automated | Documented | [`test_the_github_release_is_created_filled_checked_and_published`](../../../../tests/test_release_driver.py), [`test_a_draft_publish_stops_before_the_release_and_the_domain`](../../../../tests/test_release_driver.py); [the release of 0.2.5](https://github.com/dynamicprogrammingsolutions/crystal-lattice/releases/tag/crystal-lattice-cli-v0.2.5) |

## Current

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| CLIREL-020 | Applies REL-020. `publish` moves `latest.txt` unless `--no-current`; the workflow's `current` input says the same. | Implemented | Automated | Documented | [`test_publishing_without_making_current_and_making_current_later`](../../../../tests/test_release_driver.py); 0.2.5 published with `latest.txt` left at 0.1.1 on the testing domain, 2026-12-27 |
| CLIREL-021 | Applies REL-021. `cli:release:current -- --version <version>` uploads the marker only. | Implemented | Automated | Documented | [`test_making_a_published_version_current_uploads_no_archive`](../../../../tests/test_cli_download_release_scripts.py); the testing domain's `latest.txt` moved to 0.2.5, 2026-12-27 |

## A rehearsal

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| CLIREL-022 | Applies REL-022. `--profile test` addresses the testing domain; `--draft` stops after the draft release; the same tests record and archives are required. | Implemented | Automated | Documented | [`test_a_draft_publish_stops_before_the_release_and_the_domain`](../../../../tests/test_release_driver.py); the rehearsals on the testing domain, 2026-12-27 |

## Access for people and agents

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| CLIREL-023 | Applies REL-023. `cli:release:plan`, `:build`, `:publish`, `:current`, `:verify` and `:version` at the repository root; the tasks `Release: CLI: Plan`, `Build`, `Publish`, `Make Current`, `Smoke Test`, `Bump Patch Version`. | Implemented | Automated | Documented | [`test_root_package_json_exposes_the_release_commands_of_both_products`](../../../../tests/test_cli_download_release_scripts.py); [`test_vscode_tasks_reference_valid_scripts`](../../../../tests/test_repo_run_script.py) |
| CLIREL-024 | Applies REL-024. `--sha` names the commit (default: the checkout's head); `cli` is the name in the scripts, the tag (`crystal-lattice-cli-v`), the store prefix (`crystal-lattice-cli/`), the preset directory and both workflows. | Implemented | Automated | Documented | [`test_the_plan_says_where_each_target_is_built_and_what_is_stored`](../../../../tests/test_release_driver.py); the plans of 2026-12-27, below |
| CLIREL-025 | Applies REL-025. The command is `application/python/scripts/release_cli.py`; the checks, the store and the presets it shares with the application are in `release_base.py`, `build_store.py` and `scripts/release_presets.py`. | Implemented | Not applicable | Documented | The [ownership table](../../../../../../docs/development/specifications/release/index.md) of the generic specification |

## Verification and evidence

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| CLIREL-026 | Applies REL-026. A release's evidence is its workflow run, its GitHub Release, and the digests the store and the domain agree on. | Implemented | Automated | Documented | [run 51859754820](https://github.com/dynamicprogrammingsolutions/crystal-lattice/actions/runs/51859754820): the six public archives' digests equal to the store's records |
| CLIREL-027 | Applies REL-027. This page. | Implemented | Not applicable | Documented | — |

## Documentation and discovery

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| CLIREL-028 | Applies REL-028. The tool's README has `Making A CLI Release`. | Implemented | Not applicable | Documented | `application/python/README.md` |
| CLIREL-029 | Applies REL-029. [Releasing the tool](../releases.md) is the operator's page. | Implemented | Not applicable | Documented | `application/python/docs/development/releases.md` |
| CLIREL-030 | Applies REL-030. This specification. | Implemented | Not applicable | Documented | — |
| CLIREL-031 | Applies REL-031. `docs/development/releases.md` has the tool's row. | Implemented | Not applicable | Documented | [`test_release_quick_reference_lists_vscode_release_tasks`](../../../../tests/test_repo_run_script.py) |
| CLIREL-032 | Applies REL-032. Every page names `cli:release:…`. | Implemented | Automated | Documented | [`test_vscode_tasks_reference_valid_scripts`](../../../../tests/test_repo_run_script.py);  |

## Store channels

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| CLIREL-033 | Applies REL-033. Does not apply: the tool publishes to its own domain and to GitHub. A package repository is a target of the distribution specification, not of this release. | Deferred | Not applicable | Not applicable | [Package channels and PyPI](../../../../../../docs/development/specifications/distribution-and-first-run/product-spec.md), a target of the distribution specification |
| CLIREL-034 | Applies REL-034. Does not apply while the tool has no store channel. | Deferred | Not applicable | Not applicable | — |

## The website

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| CLIREL-035 | Applies REL-035. The release workflow writes the website's documents from what the domains serve — the tool's archives and its Windows installers — publishes them to the download domain as `website-release.yaml`, and starts the website's deployment when they changed; the website's build fetches them from the domain. Nothing is committed (Q-74-1). | In progress | Automated | Documented | [`test_the_website_s_release_document_is_published_to_the_domain`](../../../../tests/test_cli_download_release_scripts.py), [`test_the_site_metadata_comes_from_what_the_domain_serves`](../../../../tests/test_release_manage.py), [`test_a_release_started_by_a_tag_verifies_and_publishes_the_website_documents`](../../../../tests/test_release_manage.py), the landing page's `tests/fetch-releases.test.mjs`; the real runs: 52337859595 (the step skipped on a push), 52340134813 (the installers' index missing), 52341780277 (the push to `main` refused by the branch's rules), 52343394018 (GitHub Actions cannot open pull requests) — the first run of this form is named once it happened |
| CLIREL-036 | Does not apply to the tool: the site's and the documentation's deployment is their own. | Deferred | Not applicable | Not applicable | — |
| CLIREL-037 | Applies REL-037. The tool's version is `application/python/pyproject.toml`; `npm run cli:release:version` bumps its patch part and the documentation's references to it. | Implemented | Automated | Documented | [`test_bump_script_updates_pyproject_and_doc_references`](../../../../tests/test_cli_download_release_scripts.py), [`test_bump_script_supports_minor_and_major_segments`](../../../../tests/test_cli_download_release_scripts.py), [`test_root_package_json_exposes_the_release_commands_of_both_products`](../../../../tests/test_cli_download_release_scripts.py) |
| CLIREL-038 | Applies REL-038. On a Mac where the release's key is named, the code in the package that is not signed for distribution is signed with the keychain's Developer ID identity before the archive is made — libraries with a secure timestamp, executables also with the hardened runtime — so that an application that carries the archive can be notarized; the record names the identity. Code the runtime's publisher signed properly is left as it is. | Implemented | Automated | Documented | [`test_code_signing.py`](../../../../tests/test_code_signing.py) (what is signed and what is left, the hardened runtime and entitlements of an executable, the keychain named for a build that isolates its home), [`test_the_package_s_code_is_signed_before_it_is_archived_on_a_mac_with_the_key_named`](../../../../tests/test_release_cli.py); the real archive of 0.2.7 and the application notarized with it are named in the task's completion notes |
| CLIREL-039 | Applies REL-039. The default preset builds together; `run -- --sequential` builds one environment at a time. | Implemented | Automated | Documented | [`test_release_lanes.py`](../../../../tests/test_release_lanes.py), [`test_the_environments_build_together_when_the_preset_says_so`](../../../../tests/test_build_container.py), [`test_one_environment_at_a_time_when_asked`](../../../../tests/test_build_container.py), [`test_a_preset_says_whether_the_environments_build_together`](../../../../tests/test_release_presets.py) |
| CLIREL-040 | Applies REL-004 and REL-006. Both Windows ways to install are offered and both made when the tool is released: the build of each Windows target compiles its `setup.exe` (`crystal-lattice-cli-v<version>-windows-<x64|arm64>-setup.exe`) from the archive it just made, on the host that made it, with the commit's own installer sources; the record names it, the store keeps it with the archive, the release publishes it with the archives and lists it in the website's document; a Windows target without it is not releaseable. | In progress (built, stored and published by the mechanism, proven with the real compiler on a Mac; the first release that carries the installers from GitHub's runner and the machine is pending) | Automated | Documented | [`test_windows_installer.py`](../../../../tests/test_windows_installer.py), [`test_a_windows_target_s_build_makes_its_installer_beside_the_archive`](../../../../tests/test_release_cli.py), [`test_a_windows_target_is_stored_with_its_installer_and_checked_against_it`](../../../../tests/test_build_store.py), [`test_the_publication_names_the_archives_and_the_windows_installers`](../../../../tests/test_cli_download_release_scripts.py) |
| CLIREL-041 | A build number tells builds of one version apart (D-78-1). The version string is `X.Y.Z` or `X.Y.Z+N`, the `N`-th build of the version (a version without one is its first build); `cli:release:version` bumps the version and drops the build, `cli:release:build-number` raises the build and leaves the version and the documentation alone. The tag, the archive and installer names, `latest.txt`, the program's `--version` and the website's document (`buildNumber`) carry it; a later build is newer than an earlier one on the download domain; the separator is `+`, turned to `-` if it troubles a URL. | Implemented (not yet released: the first release with a build is the user's to run) | Automated | Documented | [`test_a_build_bump_raises_the_build_and_leaves_the_version_and_the_docs_alone`](../../../../tests/test_cli_download_release_scripts.py), [`test_a_version_bump_drops_the_build_and_names_the_documented_version`](../../../../tests/test_cli_download_release_scripts.py), [`test_a_later_build_of_a_version_is_newer`](../../../../tests/test_release_versions.py), [`test_the_document_lists_the_archives_then_the_installers_with_the_build`](../../../../tests/test_release_site.py) |
| CLIREL-042 | `--target NAME` (repeatable) on `plan` and `run` selects the targets every environment builds; the store keeps what was built before for the others; `--targets a,b` stays as the comma-separated form; a publication still requires every target (D-78-2). | Implemented | Automated | Documented | [`test_a_target_filter_names_what_every_environment_builds`](../../../../tests/test_release_driver.py) |
| CLIREL-043 | The release commands read `~/.config/crystal-lattice/cli-release.env` at start (D-78-3), overriding nothing the process has; the shared concerns are included from `apple-release.env` and `windows-build.env`. A run that needs a value nothing sets stops before building and names it, what it is for and the file; `plan` says the same and stops nothing; a dry run says what would happen without them. | Implemented | Automated | Documented | [`test_release_environment.py`](../../../../tests/test_release_environment.py), [`test_a_run_without_what_it_needs_complains_before_building`](../../../../tests/test_release_driver.py) |
| CLIREL-044 | The website's document for the tool is written by the tool's own release (`release_cli.py site`), from the released commit's records, and published by the tool's release workflow; the application's release writes its document only. | Implemented | Automated | Documented | [`test_release_site.py`](../../../../tests/test_release_site.py), [`test_the_site_metadata_comes_from_what_the_domain_serves`](../../../../tests/test_release_manage.py), the workflow test in [`test_cli_download_release_scripts.py`](../../../../tests/test_cli_download_release_scripts.py) |

## The tool's own

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| CLIREL-101 | The forms are six archives, `crystal-lattice-python-runtime-v<version>-<target>.tar.gz` or `.zip`, one per target, and, for each Windows target, its installer `crystal-lattice-cli-v<version>-windows-<x64|arm64>-setup.exe`, compiled from the archive beside it; each passes the extracted-archive smoke, the Bash installer's where there is a Bash installer, and the PowerShell installer's on Windows, where it was built. | Implemented | Automated | Documented | [`test_release_archive_list_contains_all_six_native_targets`](../../../../tests/test_cli_download_release_scripts.py); [`test_a_build_records_the_archive_after_its_scenarios_passed`](../../../../tests/test_release_cli.py) |
| CLIREL-102 | The version is `project.version` of `application/python/pyproject.toml`, with its build (CLIREL-041); `cli:release:version` bumps its patch part and the documentation's references. | Implemented | Automated | Documented | [`test_bump_script_updates_pyproject_and_doc_references`](../../../../tests/test_cli_download_release_scripts.py) |
| CLIREL-103 | The Intel Mac target is built on this Mac under Rosetta, by `via: rosetta` in the preset, until an EC2 Mac is set up (D-70-2). | Implemented | Automated | Documented | [`test_the_default_preset_of_the_tool_is_mac_first`](../../../../tests/test_release_presets.py); the build of `b289b181d` on 2026-12-25 (its record says `via: rosetta`) |
| CLIREL-104 | Windows ARM64 is built on the Windows machine named by `CRYSTAL_LATTICE_WINDOWS_BUILD_HOST` and `_USER` (from `windows-build.env`, CLIREL-043) or `--machine` (D-70-9); the address is never in the repository. | Implemented | Automated | Documented | [`test_a_machine_is_named_by_an_option_or_by_the_environment`](../../../../tests/test_release_driver.py); the build of `b289b181d` on the machine, 2026-12-26 |

## The on-demand build of 2026-12-27

After the push trigger was removed, commit `9354c35a4` was built through
`npm run cli:release:build`: the two Mac targets on this Mac by the driver,
which stored them, and GitHub's three targets by the build workflow
([run 52173919132](https://github.com/dynamicprogrammingsolutions/crystal-lattice/actions/runs/52173919132)), which also recorded that the
commit's tests passed. The Windows ARM64 target was not asked for: its
machine was not named in that shell. The first attempt found two defects
that are fixed: the driver handed its build a namespace that lacked an
option the build reads, and it did not store what it built here.
