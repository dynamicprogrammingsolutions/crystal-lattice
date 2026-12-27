# Mobile connection documentation

One page in the mobile application's documentation that tells a person how to
connect a phone to a workspace: on this computer, on the same network by
address, on the same network by automatic discovery (experimental), and from
anywhere through a bridge.

Parent Task: tasks/20261218-first-run-install-and-start/000-main.md

Depends On: tasks/20261218-first-run-install-and-start/027-connecting-from-other-devices.md
(for the final words of the application's panel and the address it shows; the
page can be drafted alongside it)

## Requirements checklist

- [ ] **MCD-101 — One page, "Connect to your own computer".** It is part of
      the mobile application's documentation and lists the ways in the order
      and with the words of the management application. For each way it says
      what has to be true on the computer and what to choose on the phone.
- [ ] **MCD-102 — It says where the address comes from.** For this network:
      the address shown by Crystal Lattice Manage under **Connect…**, or the
      one the command-line tool prints when the server starts. It never gives
      `127.0.0.1` as an address for a phone.
- [ ] **MCD-103 — Automatic discovery is marked experimental**, on this page
      and wherever the mobile documentation describes it.
- [ ] **MCD-104 — The bridge part agrees with the bridge page.** It points to
      the account sign-in and says that the demonstration bridge is
      invitation-based. It does not repeat the sign-in steps.
- [ ] **MCD-105 — The application opens this page.** The links in the
      "Connect…" panel, the settings, and the first run open it.
- [ ] **MCD-106 — The existing pages agree.** Where `index.md`, `home.md`,
      and `bridge-account-login.md` describe connecting in other words, they
      are changed to agree or to point to the new page. The new page is
      linked from `index.md`.
- [ ] **MCD-107 — The page is published with the package.** It is under the
      package's `docs/`, which the docs site already includes.

## Open requirement questions

- **Q-28-1 — Screenshots.** The page can be written without them.
  *Recommendation:* no screenshots in this subtask; they go stale and need a
  phone for each system.
- **Q-28-2 — What "on this computer" means for the phone.** A phone is never
  on this computer, so the page mentions that way only to say it is for
  Crystal Lattice Control Desktop. *Recommendation:* keep it to one sentence.

## Decisions recorded

Approved by the user on 2026-12-21.

- **D-28-1** The mobile documentation is its own subtask (D-27-7 in 027).

## Supporting details

### Facts

- **F-28-1 — Where the pages live.**
  `mobile/crystal-lattice-control-rn/docs/`: `index.md`, `home.md`,
  `bridge-account-login.md`, `agent-instructions.md`, `development/`. The
  docs site publishes the package as
  `https://docs.crystallattice.dev/packages/crystal-lattice-control-mobile/`
  (`docs_site/packages.toml`).
- **F-28-2 — What exists today.** `bridge-account-login.md` covers the
  account and the bridge. `home.md` says that **New connection** opens setup
  and mentions bridges; it does not describe the three ways in one place.
- **F-28-3 — The application's link today.** It opens the package's first
  page (`src-tauri/src/commands.rs`, `MOBILE_INSTRUCTIONS_URL`).
- **F-28-4 — Publication.** `docs_site/prepared/` and `docs_site/dist/` are
  never edited; the site is generated from the packages.

## Execution plan

Status: Draft

### Design

One new page, `connect-to-your-computer.md`, written from the application's
words once 027's panel is final. The existing pages are changed only where
they disagree. The application's constant is changed in 027 to open the new
page; this subtask checks that the link lands.

### Implementation decisions and open questions

- The page has one heading per way, in the order of the application's panel.
- Q-28-1 and Q-28-2 stay open until the plan is approved.

### Documentation

- `mobile/crystal-lattice-control-rn/docs/connect-to-your-computer.md` (new).
- `mobile/crystal-lattice-control-rn/docs/index.md`: the link.
- `home.md` and `bridge-account-login.md`: where they disagree.
- The mobile package's `AGENTS.md` is read before the change; it is changed
  only if it lists the pages.

### Task checklist

- [ ] Write `connect-to-your-computer.md` from the panel's words and the
      address it shows.
- [ ] Link it from `index.md`; align `home.md` and `bridge-account-login.md`.
- [ ] Mark automatic discovery experimental wherever the package's
      documentation describes it.
- [ ] Check that the application's link opens the page (027 changes the
      constant).
- [ ] Check the relative links of the package's pages.

### Requirement verification

| Requirement | Evidence |
|---|---|
| MCD-101, MCD-102, MCD-103, MCD-104 | The user reads the page against the application's panel |
| MCD-105 | The application's constant names the page; a link check of the package's pages |
| MCD-106 | The pages are read against each other by the user |
| MCD-107 | The page is under the package's `docs/`, which `docs_site/packages.toml` includes; the user sees it published |

### Additional implementation verification

- None beyond the package's link check.
