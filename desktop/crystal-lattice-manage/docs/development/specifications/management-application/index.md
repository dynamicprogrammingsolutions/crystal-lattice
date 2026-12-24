# Management application specification

Status: Target documented; nothing implemented

This specification defines Crystal Lattice Manage: a small desktop
application that keeps each workspace's server running as a service of the
operating system, shows the state of every workspace, and leads a new user
from installation to a running workspace.

Specification documents:

- [Product behavior and target user experience](product-spec.md)
- [Requirements and evidence](requirements.md)

## Scope

The specification covers the application: the tray, the window and its
dialogs, the first run, how it finds and sets up the command-line tool, its
states and texts, its settings, and what is not in the first version.

It does not define how a server is run as a service. That is the
service-management specification in `application/python`, which this
application uses through `crystal-lattice service`. It also does not define
the installer forms, the place the command-line tool is installed, or the
release line; those belong to the cross-package specification "Distribution
and first run" and to the owning task.

## Ownership

| Responsibility | Owner |
| --- | --- |
| The application: tray, window, first run, finding and setting up the command-line tool, settings, states and their texts | This package, `desktop/crystal-lattice-manage` |
| Installing, starting, stopping, restarting, removing, and reporting a workspace's server as a service, including its startup phase | `application/python`, under the [service-management specification](../../../../../../application/python/docs/development/specifications/service-management/index.md) |
| Installer forms, the command-line tool's location, the release line, package channels | The cross-package specification "Distribution and first run" (not yet created) and [the owning task](../../../../../../tasks/20261218-first-run-install-and-start/000-main.md) |

## State vocabulary

Implementation, verification, and documentation states follow the Crystal
Lattice documentation conventions and are recorded in
[requirements.md](requirements.md). The requirement identifiers there are the
ones used in the owning task's checklist; the task owns execution.
