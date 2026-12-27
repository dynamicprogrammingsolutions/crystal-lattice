# Development

This area holds the specification and the page on building the packages.
Building and testing the application from a source checkout are described in
the package's `README.md` and `AGENTS.md`.

## Specifications

- [Management application](specifications/management-application/index.md):
  what the application does for the user, and which outcomes exist.
- [Building and checking the packages](releases.md): the one build command,
  the forms, the package checks on each system, and signing.
- [Release](specifications/release/index.md): how the application applies
  the [portable release requirements](../../../../docs/development/specifications/release/index.md),
  with its state.
- [Releasing by commit](releases.md#releasing-by-commit): the three commands,
  what each prints, the rehearsal, and the failures met.

## Related specifications elsewhere

- [Distribution and first run](../../../../docs/development/specifications/distribution-and-first-run/index.md):
  the forms, where the tool lives, upgrade and removal, the first run.

## Related material elsewhere

- The service command the application depends on:
  [Running the server as a service](../../../../application/python/docs/service.md)
  and its [specification](../../../../application/python/docs/development/specifications/service-management/index.md).
- The owning task:
  [Management application and installers](../../../../tasks/20261218-first-run-install-and-start/010-management-app-and-installers.md).
