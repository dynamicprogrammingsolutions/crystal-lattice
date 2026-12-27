# Home page and online documentation

Parent Task: tasks/20261218-first-run-install-and-start/000-main.md

Depends On:
- tasks/20261218-first-run-install-and-start/010-management-app-and-installers.md
- tasks/20261218-first-run-install-and-start/030-package-managers.md
- tasks/20261218-first-run-install-and-start/040-pypi-publication.md

Put the first-user path on the home page, make sure its documentation is easy
to reach online, and correct the other current documentation that describes or
refers to that path. The dependencies are for claims: the home page may only
describe what exists and is verified.

## Requirements checklist

- [x] **WEB-101 — Home page installation routes.** *(Done 2026-12-27 with
      the application's release, the mechanism task's RBC-110: on
      https://crystallattice.dev the first step of Getting started offers
      the released installer with the tool for macOS, Windows x64, Windows
      ARM64, Linux x64 and Linux ARM64, each with its platform labels and a
      link to the application's installation guide; the Download page has
      the primary path per system and the tool alone; read from the live
      page: five links to released installers, none of the tool's
      one-liners.)* *(Its part for the
      released installers, the Download page and the links, is delivered
      with the application's release: RBC-110 of
      `tasks/20261224-release-builds-by-commit.md`, D-70-11.)* The home page offers the
      installation routes that exist, with the installer that contains the
      management application and the CLI as the default download on Windows,
      accurate platform and architecture labels, and links to the matching
      documentation.
- [ ] **WEB-102 — Home page first-use steps.** The getting-started content
      on the home page describes the first-user path as delivered.
- [x] **WEB-103 — Online documentation.** *(Done 2026-12-27: the
      application's pages — the guide with its Install section, the
      development pages and the release procedure — are published at
      https://docs.crystallattice.dev/packages/crystal-lattice-manage/
      and listed in the site's navigation under Applications; the home
      page's installation methods link to the guide.)* *(The application's pages are
      registered and published with its release: RBC-110.)* Every page of the first-user path
      is published on the documentation site and can be reached from the home
      page and from the site's navigation.
- [ ] **WEB-104 — First-user path across documentation.** Other current
      documentation that describes or refers to the first-user path is
      corrected where it disagrees with the delivered product.

## Open requirement questions

- **Q-7 — "Easily accessible online".** Is it enough that every first-user
  page is published and linked from the home page, or is there a specific gap
  to close? WEB-103 is written as the minimum.
- **Q-50-1 — Default download elsewhere.** The default Windows download is
  decided. What is the default on macOS and Linux: the combined installer,
  the application only, or a package manager? *Answered 2026-12-26 (the
  user, D-70-11 of `tasks/20261224-release-builds-by-commit.md`): the
  application's download is the primary on every system, with one primary
  install path per OS; the tool alone is on the download page.*
- **Q-3** (parent task) What the first successful use is, which the home page
  getting-started content must show.
- **Q-6** (parent task) Product name used on the home page.

## Supporting details

### Facts: where the first-user path is discussed today

None of these mentions the service command; it is documented only in
`application/python/docs/service.md`, linked from
`application/python/docs/index.md:18`.

| Place | What is there | Why it is touched |
|---|---|---|
| `README.md:30` | Install step: the Bash and PowerShell installers | Add installer forms and package managers when they exist |
| `README.md:54` | Start step: manual start in a terminal | Add keeping the server running as a service |
| `README.md:132`, `README.md:158` | Bonjour and bridge connection commands | Same flags work with `service install` |
| `application/python/docs/quickstart.md` | "Stop the server with Ctrl-C" | Add the service form |
| `application/python/docs/installation.md` and the three platform pages | Install, update, remove; nothing on start at sign-in | Add installers, package managers, and start at sign-in |
| `application/python/docs/service.md:260` | "Upgrades": says a restart runs the upgraded code | Inaccurate for the public installers; corrected by 010 or here |
| `application/python/README.md:203`, `:242`, `:440`, `:908`, `:1161` | Quick start, server only, mobile connectivity, release and distribution, public installers | Add the service form and new distribution routes |
| `mobile/crystal-lattice-control-rn/README.md:495` | Bridge usage with a manual server start | Service form; pairing codes then appear in `service logs` |
| `bridge-elixir/README.md:39` | Manual server start | Same |
| `docs/development/releases.md` | Release quick reference | New release paths |
| `AGENTS.md` "Where to Change What", `application/python/AGENTS.md` | No mention of `service/` | Add guidance for agents |

Whether the service page renders on the public documentation site was not
checked.

### Facts: how the website is built

- **F-1 — Installation chooser.** Content is modeled by
  `InstallationChooserContent` in `landing_page/src/content/pageTypes.ts`: a
  `defaultMethod` and a list of command or manual methods, each with
  platforms, a download, and a documentation link.
- **F-2 — Release metadata.** `landing_page/src/content/releases/` holds one
  file today, `desktop.yaml`, for the React Native desktop application
  (0.9.0). New installers need their own metadata with URLs and SHA256.
- **F-3 — Content rule.** "Installation Choices" in
  `landing_page/docs/development/specifications/product-website-content/content-spec.md`
  says the website does not advertise package-manager channels until their
  release process and verification exist, and does not publish a new platform
  or installer before it passes its native checks and is available from the
  public endpoint.
- **F-4 — Documentation site.** Publication is driven by the registry
  `docs_site/packages.toml`; the generated catalog lists packages in registry
  order. `docs_site/prepared/` and `docs_site/dist/` are never edited.
  Generated pages are changed through their source or generator.

### Documentation owned by this subtask

The home page content, its content specification, the documentation site
registry and navigation, and the pages in the table above that no other
subtask owns.
