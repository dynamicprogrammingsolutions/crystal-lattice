# Crystal Lattice Manage

Crystal Lattice Manage is a small desktop application for people who want to
run Crystal Lattice's server without working in a terminal. It sits in the
notification area on Windows, the menu bar on macOS, and the system tray on
Linux. For each workspace it keeps that workspace's server running as a
service of the operating system, shows what state the server is in, and it
leads a new user from installation to a running workspace.

It is not a chat client and it does not run servers itself. Every server
operation goes through `crystal-lattice service`.

## Status

Not implemented. The package currently holds the specification of the
application. Nothing in it can be installed or run.

## Where to go next

- [Product specification](docs/development/specifications/management-application/product-spec.md):
  what the application does for the user.
- [Requirements](docs/development/specifications/management-application/requirements.md):
  which outcomes exist, are verified, and are documented.
- [User documentation](docs/index.md): written ahead of the implementation
  and marked `Not implemented` wherever it describes what is coming.
- [Development](docs/development/index.md): where the specification and the
  developer material live.
