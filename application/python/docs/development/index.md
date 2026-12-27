# Application runtime development

- [Releasing the tool](releases.md): the three commands, what each prints, the
  rehearsal on the testing domain, and the failures met.
- [Release specification](specifications/release/index.md): how the tool
  applies the [portable release requirements](../../../../docs/development/specifications/release/index.md).
- [Releases of every product](../../../../docs/development/releases.md): the
  pattern, each product's commands, and what starts what.
- [CLI distribution implementation and verification](cli-distribution.md)
- [CLI distribution verification specification](specifications/cli-distribution/index.md)
- [Local headless agent runs specification](specifications/headless-agent-runs/index.md)
- [Session and message data query specification](specifications/session-data-query/index.md)
- [Agent creation and model updates](agent-creation.md)
- [Application request execution](request-execution.md)
- [Request cancellation specification](specifications/request-cancellation/index.md)
- [Service management specification](specifications/service-management/index.md)
- [Service verification routes](service-verification.md): run the launchd, systemd, and
  Task Scheduler lifecycle tests natively, in Docker, and in a Windows VM.
- [Application operations](operations.md)
- [Embedded iOS configuration](embedded-ios-configuration.md)
- [Bridge registered-server adapter](bridge-server-adapter.md)
- [Runtime owner integration](runtime-owner-integration.md)
- [Terminal and HTTP feature development](terminal-and-http-features.md)
- [Terminal rendering, progress, and UI testing](terminal-ui.md)

Portable bridge-connectivity, reload, and notification behavior is specified
in root development specifications. These package pages document terminal,
HTTP, bridge, and shutdown integration only.