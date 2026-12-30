# Manage release requirements

Each row that references an `REL-###` applies that portable requirement to
Crystal Lattice Manage. The application's own requirements follow in their
own section. A state describes the complete requirement; partial evidence is
recorded in the evidence column without promoting an incompletely covered
requirement to verified. Where verification is automated, the evidence names
the test that proves it, by its name, or the run that showed it.

The portable requirements are at
`docs/development/specifications/release/requirements.md`; their meanings
are stated there and are not repeated here.

Shared references: the application's 0.2.5 was built from commit
`cd814ed6e` in four environments, stored, and released by run
[52124394049](https://github.com/dynamicprogrammingsolutions/crystal-lattice/actions/runs/52124394049)
([the release](https://github.com/dynamicprogrammingsolutions/crystal-lattice/releases/tag/crystal-lattice-manage-v0.2.5))
on 2026-12-27.

Paths in the evidence: `application/python/tests/` is written `tests/` and
`desktop/crystal-lattice-manage/scripts/tests/` is written `scripts/tests/`
where the table is wide.

## The steps

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| MANAGEREL-001 | Applies REL-001. The application releases with `manage:release:plan`, `manage:release:build` and `manage:release:publish`, which run `plan`, `run` and `release` of its command. | Implemented | Automated | Documented | [`test_root_package_json_exposes_the_release_commands_of_both_products`](../../../../../../application/python/tests/test_cli_download_release_scripts.py); [Releasing by commit](../releases.md#releasing-by-commit) |
| MANAGEREL-002 | Applies REL-002. `plan` says the version, each target's environment and forms, what the store holds, and whether the commit can be released. | Implemented | Automated | Documented | [`test_the_plan_says_where_each_target_is_built_and_what_github_builds`](../../../../../../application/python/tests/test_release_manage.py), [`test_the_plan_says_whether_the_application_can_be_released`](../../../../../../application/python/tests/test_release_manage.py) |
| MANAGEREL-003 | Applies REL-003. `run` builds the forms not stored yet where the preset says — here, in the container, on the machine — and starts the build workflow for GitHub's targets. | Implemented | Automated | Documented | [`test_run_builds_here_and_on_the_preset_s_places_then_lets_github_build`](../../../../../../application/python/tests/test_release_manage.py); the build of `cd814ed6e`, 2026-12-27 |
| MANAGEREL-004 | Applies REL-004. `release` requires the ten forms in the store, pushes the tag, and the release workflow builds nothing. | Implemented | Automated | Documented | [`test_release_tags_only_a_complete_commit`](../../../../../../application/python/tests/test_release_manage.py), [`test_publish_takes_the_forms_from_the_store_and_makes_the_release`](../../../../../../application/python/tests/test_release_manage.py); run 52124394049 |
| MANAGEREL-005 | Applies REL-005. Every command prints one JSON line last, and exits 1 with `error: …` when it cannot finish. | Implemented | Automated | Documented | `last_json` of every test of the command |

## Builds by commit

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| MANAGEREL-006 | Applies REL-006. The forms of a commit are stored under `crystal-lattice-manage/<commit>/<target>/<form>/` with their files, `manifest.json` and `record.json`. | Implemented | Automated | Documented | [`test_the_store_holds_the_forms_and_says_what_is_there`](../../../../../../application/python/tests/test_release_manage.py) |
| MANAGEREL-007 | Applies REL-007. A record holds the commit, the environment, the builder, every file's size and digest, and the tool's version for the form with the tool. | Implemented | Automated | Documented | [`test_a_build_runs_the_three_steps_and_records_what_passed`](../../../../../../application/python/tests/test_release_manage.py) |
| MANAGEREL-008 | Applies REL-008. A form is stored after `build.py verify` and the package check of its system passed where it was built. A build runs no tests of the repository (D-79-1): the push ran them. | Implemented | Automated | Documented | [`test_nothing_is_recorded_when_a_check_fails`](../../../../../../application/python/tests/test_release_manage.py), [`test_the_container_and_the_runners_run_the_check_of_their_system`](../../../../../../application/python/tests/test_release_manage.py), [`test_recorded_tests_make_the_status_say_what_a_release_needs`](../../../../../../application/python/tests/test_release_manage.py) |
| MANAGEREL-009 | Applies REL-009. `release-presets/manage/default.json` names each of the five targets once. | Implemented | Automated | Documented | [`test_the_default_preset_of_the_application_names_its_five_targets`](../../../../../../application/python/tests/test_release_presets.py) |
| MANAGEREL-010 | Applies REL-010. The application builds in `local` (the Mac bundle), `machine` (Windows ARM64), `container` (Linux ARM64) and `github` (the two x64 targets). | Implemented | Automated | Documented | [`test_a_build_on_a_machine_names_it_and_checks_through_the_wrapper`](../../../../../../application/python/tests/test_release_manage.py); [`test_a_linux_target_is_built_in_the_container_unless_a_machine_is_named`](../../../../scripts/tests/test_scripts.py); the build of `cd814ed6e` in the four environments |
| MANAGEREL-011 | Applies REL-011. The command is this repository's; a commit's sources are checked out for its build — a runner's checkout in place, elsewhere a scratch worktree made whole under a lock — and its forms are built by the commit's own `build.py`. | Implemented | Automated | Documented | [`test_only_a_runners_checkout_is_built_in_place`](../../../../../../application/python/tests/test_release_manage.py), [`test_builds_of_one_commit_starting_together_find_the_checkout_whole`](../../../../../../application/python/tests/test_release_manage.py) |
| MANAGEREL-012 | Applies REL-012. The build workflow starts by hand only; `manage:release:build` starts it for the commit. | Implemented | Automated | Documented | [`test_the_workflows_build_on_demand_and_release_from_the_store`](../../../../../../application/python/tests/test_release_manage.py); the pushes of `60ff8e2ac` and `96520011a` to `main` on 2026-12-27 started the CI only; the build of `60ff8e2ac` started through the command ([run 52170516769](https://github.com/dynamicprogrammingsolutions/crystal-lattice/actions/runs/52170516769)) |

## The release

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| MANAGEREL-013 | Applies REL-013. The tag's version equals the `version` of the commit's `package.json`, and the forms' version equals it. | Implemented | Automated | Documented | [`test_release_tags_only_a_complete_commit`](../../../../../../application/python/tests/test_release_manage.py), [`test_publish_refuses_what_the_store_does_not_hold`](../../../../../../application/python/tests/test_release_manage.py) |
| MANAGEREL-014 | Applies REL-014. The tag starts the workflow; a tag that exists is released by `release` starting the workflow for it. The `manage-release` environment has no required reviewers (D-71-13). | Implemented | Automated | Documented | [`test_release_tags_only_a_complete_commit`](../../../../../../application/python/tests/test_release_manage.py); the environments' reviewers were removed on 2026-12-27; run 52124394049 published with no pause |
| MANAGEREL-015 | Applies REL-015. `release` refuses on an incomplete store or a tag that names another commit, and says which. | Implemented | Automated | Documented | [`test_release_tags_only_a_complete_commit`](../../../../../../application/python/tests/test_release_manage.py); the plan of 2026-12-27 on a commit whose version is taken |
| MANAGEREL-016 | Applies REL-016. `publish-from-store` fetches the forms and verifies each against its record before the GitHub Release and the domain. | Implemented | Automated | Documented | [`test_publish_takes_the_forms_from_the_store_and_makes_the_release`](../../../../../../application/python/tests/test_release_manage.py), [`test_a_form_that_cannot_be_fetched_is_named_with_its_reason`](../../../../../../application/python/tests/test_release_manage.py) |
| MANAGEREL-017 | Applies REL-017. The application's publisher compares a file that is published under its name with the release's bytes: the same are left, others stop the publication; the time of the version's first publication stays, and the GitHub Release's assets that are there with the same size are not sent again. | Implemented | Automated | Documented | [`offline.sh`](../../../../../../deploy/aws-manage-downloads/tests/offline.sh): a file published with the same bytes does not stop a repeated publication; a file published with other bytes is refused; the publication of 0.2.5 repeated on the testing domain (29 files recognized, none sent again, the first publication's time kept) and its release repeated on production, [run 52177153111](https://github.com/dynamicprogrammingsolutions/crystal-lattice/actions/runs/52177153111): 29 files left, no asset sent again |
| MANAGEREL-018 | Applies REL-018. The release workflow waits for the cache and runs `deploy/aws-manage-downloads/smoke.sh` from outside. | Implemented | Automated | Documented | [`test_the_workflows_build_on_demand_and_release_from_the_store`](../../../../../../application/python/tests/test_release_manage.py); the smoke of run 52124394049 |
| MANAGEREL-019 | Applies REL-019. The GitHub Release holds the released files; `--draft` leaves it as a draft. | Implemented | Automated | Documented | [`test_publish_takes_the_forms_from_the_store_and_makes_the_release`](../../../../../../application/python/tests/test_release_manage.py); [the release of 0.2.5](https://github.com/dynamicprogrammingsolutions/crystal-lattice/releases/tag/crystal-lattice-manage-v0.2.5) |

## Current

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| MANAGEREL-020 | Applies REL-020. `publish` moves `latest.json` unless `--no-current`; the workflow's `current` input says the same. | Implemented | Automated | Documented | [`test_current_is_the_publishers_own_switch`](../../../../../../application/python/tests/test_release_manage.py); 0.2.5 published on the testing domain with `latest.json` left alone, 2026-12-27 |
| MANAGEREL-021 | Applies REL-021. `manage:release:current -- --version <version>` moves the marker only. | Implemented | Automated | Documented | [`test_current_is_the_publishers_own_switch`](../../../../../../application/python/tests/test_release_manage.py) |

## A rehearsal

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| MANAGEREL-022 | Applies REL-022. `--profile test` addresses the testing domain; `--draft` stops after the draft release. | Implemented | Automated | Documented | [`test_the_publisher_is_told_what_the_release_was_allowed`](../../../../../../application/python/tests/test_release_manage.py); the rehearsal of 0.2.5 on the testing domain, 2026-12-27 |

## Access for people and agents

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| MANAGEREL-023 | Applies REL-023. `manage:release:plan`, `:build`, `:publish`, `:current`, `:verify` at the repository root; the tasks `Release: Manage: Plan`, `Build`, `Publish`, `Make Current`, `Smoke Test`. | Implemented | Automated | Documented | [`test_root_package_json_exposes_the_release_commands_of_both_products`](../../../../../../application/python/tests/test_cli_download_release_scripts.py); [`test_vscode_tasks_reference_valid_scripts`](../../../../../../application/python/tests/test_repo_run_script.py) |
| MANAGEREL-024 | Applies REL-024. `--sha` names the commit; `manage` is the name in the scripts, the tag (`crystal-lattice-manage-v`), the store prefix, the preset directory and both workflows. | Implemented | Automated | Documented | [`test_the_plan_says_where_each_target_is_built_and_what_github_builds`](../../../../../../application/python/tests/test_release_manage.py); the plans of 2026-12-27 |
| MANAGEREL-025 | Applies REL-025. The command is `desktop/crystal-lattice-manage/scripts/release.py`, over the tool's command and what both share. The website's metadata (`site`) lives here because its documents are mostly the application's; both release workflows run it. | Implemented | Not applicable | Documented | The [ownership table](../../../../../../docs/development/specifications/release/index.md) of the generic specification |

## Verification and evidence

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| MANAGEREL-026 | Applies REL-026. A release's evidence is its workflow run, its GitHub Release, and the digests the store and the domain agree on. | Implemented | Automated | Documented | Run 52124394049: 29 assets; the production domain's `latest.json` names 0.2.5 and `cd814ed6e`; an independent download matched the digests |
| MANAGEREL-027 | Applies REL-027. This page. | Implemented | Not applicable | Documented | — |

## Documentation and discovery

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| MANAGEREL-028 | Applies REL-028. The application's README has a Release section. | Implemented | Not applicable | Documented | `desktop/crystal-lattice-manage/README.md` |
| MANAGEREL-029 | Applies REL-029. The "Releasing by commit" section of the application's development page is the operator's page. | Implemented | Not applicable | Documented | `desktop/crystal-lattice-manage/docs/development/releases.md` |
| MANAGEREL-030 | Applies REL-030. This specification. | Implemented | Not applicable | Documented | — |
| MANAGEREL-031 | Applies REL-031. `docs/development/releases.md` has the application's row. | Implemented | Not applicable | Documented | [`test_release_quick_reference_lists_vscode_release_tasks`](../../../../../../application/python/tests/test_repo_run_script.py) |
| MANAGEREL-032 | Applies REL-032. Every page names `manage:release:…`. | Implemented | Automated | Documented | [`test_vscode_tasks_reference_valid_scripts`](../../../../../../application/python/tests/test_repo_run_script.py) |

## Store channels

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| MANAGEREL-033 | Applies REL-033. Does not apply: the application publishes to its own domain and to GitHub, not to the Mac App Store. | Deferred | Not applicable | Not applicable | — |
| MANAGEREL-034 | Applies REL-034. Does not apply while the application has no store channel. | Deferred | Not applicable | Not applicable | — |

## The website

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| MANAGEREL-035 | Applies REL-035. The release workflow writes the website's two release documents from what the domains serve, publishes them to the download domain as `website-release.yaml` under each product's prefix, and starts the website's deployment when they changed; the website's build fetches them. Nothing is committed (Q-74-1). | In progress | Automated | Documented | [`test_the_site_metadata_comes_from_what_the_domain_serves`](../../../../../../application/python/tests/test_release_manage.py), [`test_the_workflows_build_on_demand_and_release_from_the_store`](../../../../../../application/python/tests/test_release_manage.py), [`test_the_website_s_release_document_is_published_to_the_domain`](../../../../../../application/python/tests/test_cli_download_release_scripts.py); the application's first release through it is named once it happened |
| MANAGEREL-036 | Does not apply to the application: the site's and the documentation's deployment is their own. | Deferred | Not applicable | Not applicable | — |
| MANAGEREL-037 | Applies REL-037. The application's version is its `package.json`; `src-tauri/tauri.conf.json`, `Cargo.toml` and `Cargo.lock` carry the same number, and `npm run manage:release:version` bumps them together, refusing when they disagree. | Implemented | Automated | Documented | [`test_a_bump_moves_the_place_the_carriers_and_the_examples`](../../../../../../desktop/crystal-lattice-manage/scripts/tests/test_scripts.py), [`test_carriers_that_disagree_stop_the_bump_before_anything_changes`](../../../../../../desktop/crystal-lattice-manage/scripts/tests/test_scripts.py), [`test_root_package_json_exposes_the_release_commands_of_both_products`](../../../../../../application/python/tests/test_cli_download_release_scripts.py) |
| MANAGEREL-038 | Applies REL-038. Built on a Mac where the release's key is named and the keychain holds the Developer ID identity, the macOS application is signed with the hardened runtime, notarized and stapled, and the disk image made from the stapled application is signed, notarized and stapled (`scripts/code_signing.py`, shared with the tool); Gatekeeper accepts both, and the record of the form says so. An application that carries the tool needs the tool's archive to hold signed code (`CLIREL-038`). Without the key the bundle is unsigned, and the release says so. | Implemented | Automated | Documented | [`test_the_release_key_is_mapped_to_what_tauri_reads`](../scripts/tests/test_scripts.py), [`test_the_macos_release_is_finished_after_the_bundler`](../scripts/tests/test_scripts.py), [`test_a_refusal_by_apple_stops_the_macos_build_naming_the_issues`](../scripts/tests/test_scripts.py); the real signed and notarized 0.2.6 is named in the task's completion notes |
| MANAGEREL-039 | Applies REL-039. The default preset builds together; `run -- --sequential` builds one environment at a time. | Implemented | Automated | Documented | [`test_the_environments_build_together_unless_asked_for_one_at_a_time`](../../../../../../application/python/tests/test_release_manage.py), [`test_release_lanes.py`](../../../../../../application/python/tests/test_release_lanes.py) |
| MANAGEREL-040 | Does not apply yet: the application declares a version and no build number (Q-75-2). When it adopts a build, it stores the pair in its one place and spells each system's form through the tool's `application/python/scripts/release_base.py` (`file_version`, `python_version`, `semver_version`), never a second implementation; Tauri's updater follows semver, whose precedence ignores a build, so a build that must reach users bumps the version. | Not applicable (version only) | — | — | — |

## The application's own

| ID | Requirement | Implementation | Verification | Documentation | Evidence |
| --- | --- | --- | --- | --- | --- |
| MANAGEREL-101 | The forms are five targets, each as the application alone and with the tool; each passes `build.py verify` and the package check of its system, which takes the file the manifest names. | Implemented | Automated | Documented | [`test_the_checks_run_the_files_the_manifest_names`](../../../../scripts/tests/test_scripts.py), [`test_the_verification_names_the_checks_a_system_cannot_make`](../../../../scripts/tests/test_scripts.py) |
| MANAGEREL-102 | The release is unsigned: the publisher is told so, and the website's metadata says it. | Implemented | Automated | Documented | [`test_the_publisher_is_told_what_the_release_was_allowed`](../../../../../../application/python/tests/test_release_manage.py); [the release of 0.2.5](https://github.com/dynamicprogrammingsolutions/crystal-lattice/releases/tag/crystal-lattice-manage-v0.2.5) |
| MANAGEREL-103 | The forms with the tool carry the released tool's version, and their record says which. | Implemented | Automated | Documented | [`test_the_form_decides_what_the_bundler_is_told`](../../../../scripts/tests/test_scripts.py) |
| MANAGEREL-104 | The toolchain and the Linux packages come from the package's files in every environment: `src-tauri/rust-toolchain.toml`, `.node-version`, `scripts/linux-packages.txt`. | Implemented | Automated | Documented | [`test_the_toolchain_is_read_from_the_same_files_by_every_environment`](../../../../scripts/tests/test_scripts.py), [`test_the_linux_packages_are_one_list`](../../../../scripts/tests/test_scripts.py) |

## The on-demand build of 2026-12-27

After the push trigger was removed, commit `60ff8e2ac` was built through
`npm run manage:release:build -- --targets windows-amd64`:
[run 52170516769](https://github.com/dynamicprogrammingsolutions/crystal-lattice/actions/runs/52170516769) tested the commit, built both forms
of the target, and recorded the tests; the plan afterwards names what is
left and that the commit's version is taken.
