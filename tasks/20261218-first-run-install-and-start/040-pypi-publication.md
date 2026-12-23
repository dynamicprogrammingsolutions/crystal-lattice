# PyPI publication

Parent Task: tasks/20261218-first-run-install-and-start/000-main.md

Publish Crystal Lattice to PyPI so that `pipx install` and `uv tool install`
give a working `crystal-lattice` command, and so that a project can use
Crystal Lattice as a dependency.

This is a separate subtask because it has its own users (Python developers
who depend on the packages), its own compatibility promise (package names,
contents, and version ranges become a public contract), and its own
acceptance.

## Requirements checklist

- [ ] **PYP-101 — Published packages.** The packages needed to use Crystal
      Lattice from PyPI are published there with complete metadata, and every
      CLI release publishes them.
- [ ] **PYP-102 — CLI from PyPI.** Installing from PyPI, through pipx, uv, or
      pip, gives a `crystal-lattice` command that starts with the default
      configuration, without a source checkout.
- [ ] **PYP-103 — Dependency use.** A project that declares Crystal Lattice
      as a dependency can install it from PyPI and run it.

## Open requirement questions

- **Q-2 — Scope.** Which packages are published: `agent-core`,
  `crystal-lattice-cli`, first-party plugins? Which plugins must the default
  configuration find after a plain install? What does "used as a dependency"
  cover: importing `agent_core` and `agent_app`, running the application
  layer, or running the CLI? PYP-101 to PYP-103 cannot be made more precise
  until this is answered.
- **Q-40-1 — Publishing rights.** Who owns the PyPI project names, and which
  trusted publisher or token is used? Not known from the repository.

## Decisions recorded

- **D-7** PyPI is in scope: Crystal Lattice is sometimes used as a dependency.

## Supporting details

### Facts

- **F-1 — Not published.** The root README states that the Python packages
  are not published to PyPI.
- **F-2 — Package metadata today.** `agent-core` 0.3.0 (`core/python/
  pyproject.toml`) ships `agent_core*`, `agent_app*`, and `plugins*` and
  requires Python 3.10 or later. `crystal-lattice-cli` 0.2.4
  (`application/python/pyproject.toml`) depends on `agent-core>=0.3.0` and
  declares the `crystal-lattice` entry point.
- **F-3 — Built-in plugins.** The default configuration references built-in
  plugins as `path:${env:BUILTIN_PLUGINS}/<name>`. In a source layout that
  variable points to the repository's `plugins/` directory; in a bundled
  runtime it points to the archive's `plugins/` directory, and a
  `preinstalled-plugins.json` manifest lets the default plugins import
  without installation. A plain pip install has neither.
- **F-4 — Repo-relative dependency.** Eight plugin `setup.py` files under
  `plugins/` declare `tool-compat-shared @ file:///<path>` with a
  repo-relative sibling path. PyPI cannot resolve that.
- **F-5 — Existing wheel building.** The cloud runtime builds Linux wheels
  for selected plugins inside Docker;
  `scripts/build_cloud_runtime_plugin_bundle.py` writes a requirements file
  for that. It is a possible starting point and was not evaluated for PyPI.
- **F-6 — Dynamic plugin installation.** A Python install keeps normal pip
  behavior for further plugins; only frozen builds restrict it.

### Constraints to preserve

- C-5 of the parent task: user state stays outside the installed packages.
- C-6 of the parent task: the website lists PyPI only after its release
  process and verification exist.

### Documentation owned by this subtask

The Python package availability section of `application/python/README.md`,
`application/python/docs/installation.md`, and the release sections that
describe publication.
