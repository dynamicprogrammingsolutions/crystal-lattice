# Connecting: follow-ups for the web application and the desktop installer

Adjust "Connect…" and the actions on a workspace once the server serves the
web application and the new desktop application installer exists.

Parent Task: tasks/20261218-first-run-install-and-start/000-main.md

Depends On: tasks/20261218-first-run-install-and-start/027-connecting-from-other-devices.md
("Connect…" and the bridge), and the release of the web application and of
the desktop application's installer.

Status: deferred until both exist. Its execution plan is written when its work
starts.

## Requirements checklist

- [ ] **CFU-101 — Open the web application.** When a running workspace's
      server offers the web application at an address, **Connect…** offers
      **Open Crystal Lattice**, which opens that address in the default
      browser. The row and the tray offer **Open** for that workspace
      (APP-101 in 010; Q-3: a workspace's bare address is never opened).
- [ ] **CFU-102 — The desktop application on this computer.** The way "on
      this computer" offers to open the workspace in Crystal Lattice Control
      Desktop when it is installed, and to install it when it is not.
- [ ] **CFU-103 — The documentation agrees.** The application's user page and
      specification, the mobile page of 028, and the home page where it names
      the ways to connect, describe what exists then.
- [ ] **CFU-104 — The ways are read again against the phone application.**
      If it can then be opened from a link or a code, "Connect…" offers it.

## Open requirement questions

- **Q-29-1 — How the server says where the web application is.** The
  management application's specification leaves this to the moment the server
  serves it. It decides what `service status` reports and how the application
  learns the address.
- **Q-29-2 — How the desktop application is found.** Whether its presence is
  read from the system (an installed application, a registered URL scheme)
  or from its settings, and where the installer is downloaded from.
- **Q-29-3 — A link or a code for the phone.** Whether the phone application
  will accept a link or a code that opens it on a workspace. Until it does,
  this stays open and nothing is built.

## Decisions recorded

Approved by the user on 2026-12-21.

- **D-29-1** These adjustments are their own subtask and wait for the web
  application and the new desktop installer (D-27-8 in 027).

## Supporting details

### Facts

- **F-29-1 — What exists today.** The application has no **Open** action and
  no "on this computer" way that opens anything; its specification says how
  the address of the web application is learned is defined when the server
  serves it (`desktop/crystal-lattice-manage/docs/development/specifications/management-application/product-spec.md`,
  "The tray").
- **F-29-2 — The desktop application's release.** It is an earlier, still
  pending task (`tasks/20260820-macos-desktop-distribution/`,
  `tasks/20260820-windows-desktop-target/`); its signing pipeline exists
  (`docs/development/releases.md`). The web application is
  `tasks/20261211-crystal-lattice-web-ui/`.
- **F-29-3 — The desktop application signs in to the bridge today** from its
  Sessions header, through the running server (`plugins/bridge-auth-app/README.md`).
