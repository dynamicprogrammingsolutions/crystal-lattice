# Crystal Lattice — Landing Page

Static marketing site for Crystal Lattice. Built with Astro and deployed as a pre-rendered HTML + assets bundle served by nginx.

## Documentation

- [`docs/index.md`](docs/index.md) maps the package documentation.
- [`docs/visual-asset-framework.md`](docs/visual-asset-framework.md) explains
  how to define assets, pipelines, commands, lifecycle callbacks, and custom
  rules through the visual asset framework.
- [`docs/visual-assets.md`](docs/visual-assets.md) documents the available
  image, capture, fixture, derivative, and website-presentation processing
  pipelines.
- [`docs/development/index.md`](docs/development/index.md) routes current
  content-system documentation, product-website content targets, and research
  knowledge.
- [`docs/development/visual-content-and-screenshot-generation.md`](docs/development/visual-content-and-screenshot-generation.md)
  documents visual asset framework internals and extension boundaries.
- [`AGENTS.md`](AGENTS.md) defines website-specific content, claim, research,
  visual, and verification boundaries.

Current public copy is authored under `src/content/`. Target content belongs in
the package-owned specification, research findings belong under
`docs/development/research/`, retained normalized research evidence belongs
under `research/`, and disposable output belongs under the ignored
`artifacts/` directory.

The landing package now has explicit production and staging homepage sources:

- `sites/production/content/pages/home.yaml` — exact historical production
  baseline;
- `sites/production/content/sections/getting-started.yaml` — current
  production Getting Started addition without visual placeholders;
- `sites/production/content/home-adjustments.yaml` — approved production-only
  removal of the redundant hero installer and the hero action target;
- `sites/staging/content/pages/home.yaml` — in-progress homepage work.

Shared pages still fall back to `src/content/pages/`.

The accepted public desktop release metadata used by the shared header
download link is maintained in
`src/content/releases/desktop.yaml`. Update its version, build number,
supported macOS version, architectures, exact versioned DMG URL, and checksum
only after the release artifact is publicly available and independently
verified.

## Packages

| Package | Version | Purpose |
|---|---|---|
| `astro` | ^5.8 | Framework — renders each page to static HTML at build time |
| `tailwindcss` | ^4.3 | Utility CSS — available but most styling is done via CSS variables in `src/styles/global.css` |
| `@tailwindcss/vite` | ^4.3 | Vite plugin that wires Tailwind 4 into Astro's build pipeline |

## Folder structure

```
landing_page/
├── AGENTS.md
├── docs/                   # Package docs, development knowledge, specifications
├── research/               # Retained normalized website research evidence
├── artifacts/              # Ignored raw research, previews, and draft captures
├── visual_assets/          # Executable visual catalog and reviewed source masters
├── src/
│   ├── pages/              # One file = one route
│   │   ├── index.astro     # /
│   │   ├── mobile.astro    # /mobile
│   │   ├── privacy.astro   # /privacy
│   │   ├── support.astro   # /support
│   │   └── terms.astro     # /terms
│   │
│   ├── layouts/
│   │   └── Layout.astro    # HTML shell shared by all pages (head, theme init script)
│   │
│   ├── components/         # Sections used on the main page
│   │   ├── Nav.astro
│   │   ├── Hero.astro
│   │   ├── FeatureShowcase.astro
│   │   ├── GettingStarted.astro
│   │   ├── Providers.astro
│   │   ├── Features.astro
│   │   ├── Quickstart.astro
│   │   ├── CTA.astro
│   │   ├── Footer.astro
│   │   └── mobile/         # Sections used on /mobile
│   │       ├── Hero.astro
│   │       ├── Features.astro
│   │       ├── Connect.astro
│   │       └── Download.astro
│   │
│   └── styles/
│       └── global.css      # Theme tokens (CSS variables), reset, base styles
│
├── public/                 # Copied as-is to dist/
│   ├── icon.svg            # Favicon and nav logo (light theme)
│   └── icon_dark.svg       # Favicon and nav logo (dark theme)
│
├── Dockerfile              # Multi-stage build: Node (yarn build) → nginx:alpine
├── nginx.conf              # Serves dist/ with long-cache headers on /_astro/
├── astro.config.mjs
├── package.json
└── tsconfig.json
```

## Theme system

All colors are CSS variables defined in `src/styles/global.css`. Dark is the default (`:root`); light overrides via `[data-theme="light"]`. The palette matches the mobile and desktop app (`theme.ts`).

The active theme is stored in `localStorage` under `cl-theme` and applied by an inline script in `Layout.astro` before the page paints to prevent flash.

## Dev

```bash
yarn dev                    # production variant at localhost:4321
yarn dev:production
yarn dev:staging
yarn build                  # production variant
yarn build:production       # outputs to dist/production/
yarn build:staging          # outputs to dist/staging/
yarn preview:production
yarn preview:staging
yarn visual-assets:list
yarn visual-assets:check
yarn test:visual
```

`CRYSTAL_LATTICE_SITE_VARIANT` accepts `production` or `staging`. Production
is the default. Staging is visibly marked, omits production analytics, and
emits `noindex, nofollow` metadata plus a disallowing `robots.txt`.

`yarn visual-assets:update` regenerates approved public image derivatives from
the reviewed source masters and executable asset catalog.
`yarn visual-assets:capture` and `yarn visual-assets:promote-source` provide an
explicit candidate-to-reviewed-source lifecycle for generated captures.
`yarn test:visual:headed` runs the same visual contracts with visible browser
windows.

The current product-overview candidate is intentionally opt-in:

```bash
yarn review:product-overview
CRYSTAL_PRODUCT_OVERVIEW_PREVIEW=1 yarn build
CRYSTAL_PRODUCT_OVERVIEW_PREVIEW=1 yarn preview --host 0.0.0.0 --port 4184
```

It uses ignored native captures and composed candidates to render the revised
plain-language hero and static four-story product overview on the actual page.
The preview removes the unfinished six-highlight block and places the retained
Vibe story after Getting Started for comparison. It does not update public
assets or normal homepage content.

The staging homepage structural prototype keeps draft feature copy and missing
proof explicit through review-status metadata and placeholder panels. Those
states are staging-only. Production uses the maintained historical baseline,
the approved Getting Started addition, and the explicit hero cleanup.

## Public URL Configuration

The landing build reads these build-time environment variables:

- `PUBLIC_CRYSTAL_LATTICE_SITE_URL`: canonical website URL used by Astro.
- `PUBLIC_CRYSTAL_LATTICE_DOCS_URL`: docs URL used by website navigation and
  calls to action.

The visible desktop and mobile **Docs** navigation links use
`PUBLIC_CRYSTAL_LATTICE_DOCS_URL`, stay in the current tab, and do not link to
the repository README. The footer also provides a documentation route.

Both default to the future production domains:

```text
PUBLIC_CRYSTAL_LATTICE_SITE_URL=https://crystallattice.dev
PUBLIC_CRYSTAL_LATTICE_DOCS_URL=https://docs.crystallattice.dev
```

The optional `PUBLIC_CRYSTAL_LATTICE_WAITLIST_API_URL` enables the mobile
waitlist form, its privacy notice and the withdrawal page. Leave it unset on
production until staging review and publication approval are complete. An
unset value renders the disabled slot. Invalid
configured values fail the build. Production accepts only an HTTPS origin
without credentials, path, query or fragment.

The dual deployment workflow reads this variable independently from the
`staging-sites` and `production-sites` environments. Enable and review the
verified endpoint on staging first; production remains disabled until its
separate publication approval.

Wording is maintained in `src/content/waitlist.yaml`. The withdrawal page
contains no analytics and removes its token fragment before explicit
submission. Withdrawal preserves the original signup and records suppression
separately; permanent deletion is an authenticated operator action. The
Oregon backend is configured for staging. Production activation remains a
separate release step. See the
[waitlist deployment guide](../deploy/aws-waitlist/README.md) for backend,
private operations and hosted acceptance.

```bash
yarn test:waitlist
yarn test:waitlist:browser
CRYSTAL_LATTICE_SITE_VARIANT=staging yarn test:waitlist:browser
```

Browser tests need the repository `.venv` with waitlist development
dependencies and start isolated local servers. Only those tests/local preview
use `CRYSTAL_WAITLIST_LOCAL_PREVIEW=1` to permit localhost HTTP. They send no
live email and do not prove hosted AWS acceptance.

The browser suite builds/previews the explicitly selected variant and checks
the receipt's configured channel. Hosted withdrawal tests require the exact
received `withdrawalUrl` in protected configuration; a token alone cannot be
used to invent a working link on a different website. During staging review,
the backend receipt origin is staging. Production promotion changes new
receipt links only after approval and preserves any still-needed staging
withdrawal origin.

For the current AWS testing stack:

```bash
PUBLIC_CRYSTAL_LATTICE_SITE_URL=https://crystallattice.dev.dynamicprogrammingsolutions.com \
PUBLIC_CRYSTAL_LATTICE_DOCS_URL=https://docs.crystallattice.dev.dynamicprogrammingsolutions.com \
yarn build
```

For local development with local docs links:

```bash
PUBLIC_CRYSTAL_LATTICE_SITE_URL=http://localhost:4321 \
PUBLIC_CRYSTAL_LATTICE_DOCS_URL=http://localhost:8001 \
yarn dev
```

The reproducible two-site Playwright check is documented in
`../docs_site/README.md`. It builds and serves the landing and documentation
sites with matching local URLs, follows the visible Docs link, and verifies the
generated package catalog and package routes.

## Production (Docker + nginx)

```bash
docker build -t cl-landing .
docker run -p 8080:80 cl-landing
```

The build happens inside Docker so no local Node is required on the server.

## Privacy-Minimized Website Analytics

Production analytics is disabled unless both of these public build variables
are valid:

```text
PUBLIC_CRYSTAL_LATTICE_UMAMI_SCRIPT_URL=https://stats.dynamicprogrammingsolutions.com/insight.js
PUBLIC_CRYSTAL_LATTICE_UMAMI_LANDING_ID=<Umami website UUID for crystallattice.dev>
```

The integration accepts only the approved script URL and a valid UUID, restricts
collection to `crystallattice.dev`, respects Do Not Track and the browser
`umami.disabled` opt-out, strips URL/referrer query and fragment data, and
permits only page views and bounded Core Web Vitals. Missing or invalid values
produce a normal build with no tracker markup.

Run the focused checks with:

```bash
yarn test:analytics
yarn test:content
```
