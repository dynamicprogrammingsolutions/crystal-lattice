# Crystal Lattice Web

This file is the starting point for changes to `web/crystal-lattice-web`,
the Web shell. Read the [README](README.md) first.

## Scope

The shell contains no UI of its own. It mounts `CrystalLatticeApp` from
`@crystal-lattice/frontend-web-ui` with the browser platform adapters.

- A change to a view, a layout, the theme, or behavior belongs in
  `packages/frontend-web-ui`, together with its tests and its specification
  row.
- The shell owns only what is specific to running in a browser page: the entry
  point, the stylesheet import, the development proxy, and the build base.

## Keep true

- **Relative base.** The build must stay servable from any origin or path.
  Do not add absolute asset paths.
- **Development proxy.** `vite.config.ts` proxies the SDK's API path prefixes
  to `CRYSTAL_LATTICE_DEV_API`, because the server sends no CORS headers.
  When the server starts sending them, or serves the bundle itself, revisit
  the proxy.
- **Checks.** `npm run web:tsc` and `npm run web:lint` from the repository
  root, and `npm run ui:test` for the UI.

Markdown is not formatted by Prettier in this package. Keep tables compact.
