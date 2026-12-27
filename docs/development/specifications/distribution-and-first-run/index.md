# Distribution and first run

Status: In progress; each requirement names its state

This specification defines how Crystal Lattice reaches a computer and what
happens the first time: the forms it ships in, where the command-line tool
and the management application are installed, how upgrades and removal
behave, which package channels carry it, what PyPI guarantees, what a new
user sees first, and how a start is shown while it lasts.

Specification documents:

- [Product behavior](product-spec.md)
- [Requirements and evidence](requirements.md)

## Scope

In scope: the three installer forms of Crystal Lattice Manage and what each
carries; the stable place of the command-line tool and its `current` link;
upgrade and removal; signing; the package-manager channels; the PyPI
contract; the first-run outcome of the application and of the command line;
and the visibility of a start.

Out of scope, owned elsewhere: how a server is run as a service
(`application/python/docs/development/specifications/service-management/`);
the application's surfaces and workflows
(`desktop/crystal-lattice-manage/docs/development/specifications/management-application/`);
the wording of the web site's installation section, which this refines
(`landing_page/docs/development/specifications/product-website-content/content-spec.md`,
"Installation Choices").

## Ownership

| Responsibility | Owner |
|---|---|
| The forms, the installers, signing, and the release workflow of the management application | `desktop/crystal-lattice-manage` |
| The released command-line archives and the script installers | `application/python/scripts` and `release-crystal-lattice-cli.yml` |
| The stable place of the command-line tool | The application installs it; the script installers use the same root |
| Package-manager channels and PyPI | `deploy/` and the release workflows (target) |
| The first run of the application | The management application |
| The visibility of a start | The service-management specification (the phase and the wait); the terminal shows it (target) |

## Where the truth is built

`desktop/crystal-lattice-manage/scripts/build.py` builds every target and
form with one command, on a developer's machine, on the machines of the
release preset, and on GitHub's runners (`build-crystal-lattice-manage.yml`);
`scripts/release.py` builds by commit, stores the forms under the commit, and
releases them (`release-crystal-lattice-manage.yml`); `build.py verify` reads
the artifacts; and `scripts/package-checks/` runs the real installers on each
system.
