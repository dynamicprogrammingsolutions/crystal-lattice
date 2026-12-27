# Development documentation

This section contains guidance for documentation, specifications, requirements,
testing, and Crystal Lattice repository conventions. Package-specific user and
developer documentation remains with its package.

## Documentation guidance

- [Documentation and specification guide](documentation.md): choose a useful
  structure and write documentation, specifications, requirements, testing
  strategies, and verification.
- [Crystal Lattice documentation conventions](crystal-lattice-documentation.md):
  apply the guide to package paths, plugins, tasks, publication, and migration
  in this repository.

## Repository operations

- [Releases](releases.md): how every product releases — plan, build,
  publish — each product's commands, what starts what, and where a release
  is documented.

## Cross-package specifications

- [Notifications](specifications/notifications/index.md)
- [Action displays](specifications/action-display/index.md)
- [Application runtime reload](specifications/application-runtime-reload/index.md)
- [Sessions actions](specifications/sessions-actions/index.md)
- [Chat transcript navigation](specifications/chat-transcript-navigation/index.md)
- [Bridge connectivity](specifications/bridge-connectivity/index.md) covers discovery, protocol authorization, pairing and transport.
- [Bridge account authentication](specifications/bridge-account-authentication/index.md) covers login, credential ownership and recovery.
- [Frontend connection lifecycle and offline continuity](specifications/frontend-connection-lifecycle/index.md)
- [Frontend UI](specifications/frontend-ui/index.md)
- [Portable provider implementation](specifications/portable-provider-implementation/index.md)
- [Release](specifications/release/index.md): what releasing any product must hold to; each product applies it in its own specification.

These specifications define cross-package targets. Their requirements track
implementation and verification, while package developer pages describe the
current implementations.

## Bridge service specifications

- [Deployment and operations](../../bridge-elixir/docs/development/specifications/bridge-deployment/index.md) covers infrastructure, upgrades, secrets and SMTP.
- [Hosted administration](../../bridge-admin/docs/development/specifications/administration/index.md) covers the planned portal, invitations, enrollment and approval.
