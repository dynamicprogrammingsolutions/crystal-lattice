# Agent Guidelines

Start with `README.md` for the purpose and status of the package. This page
is for changing the package.

## What is decided

- The application is built with Tauri 2: a Rust part in `src-tauri/` and a
  window in TypeScript with React and Vite in `src/`.
- The application never runs a server. It calls `crystal-lattice service`
  for every service operation.
- It calls the CLI through its launcher, as a user does
  (`crystal-lattice service <verb> --json`). The launcher sets the environment
  that a service records, so a bare interpreter call is not equivalent. On
  Windows a `.cmd` launcher is started through `cmd.exe` without a console
  window; an `.exe` launcher is started directly.
- The application keeps its own list of workspaces. `~/.crystal/projects.json`
  is written whenever the CLI runs anywhere and is not a list of the user's
  workspaces.
- The behavior is specified in
  `docs/development/specifications/management-application/`. Keep that
  specification and `docs/` accurate to what the package does. User
  documentation describes only behavior that exists.

## Security rules

The content of the window is not trusted. Keep these rules when changing the
package:

- The window makes no network request of its own. The application downloads
  one thing, the CLI archive, and only when the user asks for it in setup.
- The window reaches the system only through the application's commands. Add
  one command per need, and check in the Rust part what each command is
  given before acting on it.
- Only an address the server reports for the web application is handed to
  the browser. A workspace's bare address is not opened.
- Nothing asks for administrator rights.

## Related specifications

- The service command the application depends on:
  `application/python/docs/development/specifications/service-management/`.
- The owning task:
  `tasks/20261218-first-run-install-and-start/010-management-app-and-installers.md`.
