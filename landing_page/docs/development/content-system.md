# Website Content System

This page describes the current `landing_page` implementation. It does not
define the intended product message; that target belongs to the
[product website content specification](specifications/product-website-content/index.md).

## Authored Sources

Current page content is authored under:

```text
src/content/pages/
```

Accepted public release metadata used by shared website controls is authored
under:

```text
src/content/releases/
```

The desktop release document owns the exact versioned DMG URL, version/build,
minimum macOS version, universal architectures, and SHA-256 checksum used by
the shared header download link. Update it only from independently verified
public release evidence.

Long-form Markdown used by pages is authored under:

```text
src/content/markdown/
```

Current top-level routes are implemented by Astro page files under
`src/pages/`. The main product, mobile, privacy, support, and terms routes load
their corresponding content documents instead of embedding full page copy in
the route component.

## Rendering Flow

The current page flow is:

```text
src/content/pages/<page>.yaml
        ↓
src/content/loadPage.ts
        ↓
src/section-system/preparePage.ts
        ↓
src/section-system/SectionRenderer.astro
        ↓
src/section-system/registry.ts
        ↓
src/sections/<section>.ts
        ↓
src/components/<Section>.astro
        ↓
pre-rendered HTML
```

`src/content/pageTypes.ts` defines the TypeScript shapes consumed by section
components. Section definitions may prepare source content before rendering,
including loading and transforming referenced Markdown.

The product-page hero may optionally render installation content, but the
current homepage owns its canonical installation choices in Getting Started
step 1. That `install` object defines the default method, tab labels, exact
commands, platform support text, manual-download action, and documentation
routes. `InstallationChooser.astro` renders the accessible selector; installer
commands are not duplicated elsewhere on the page.

The `gettingStarted` section is a semantic ordered workflow with bounded step
kinds for the current onboarding path: installation chooser, command,
release-backed Desktop download, Desktop connection, mobile availability, and
mobile connection. The Desktop download reads maintained release metadata
rather than embedding a second artifact URL.

The mobile waitlist slot renders `WaitlistForm.astro`. Its labels, consent
version and accessible status text come from `src/content/waitlist.yaml`.
The default build remains disabled without a verified
`PUBLIC_CRYSTAL_LATTICE_WAITLIST_API_URL`; invalid configured origins fail
the build. The endpoint is public configuration, never an AWS credential.

The production browser adapter posts only the agreed email/consent/honeypot
fields, omits cookies/referrer, bounds errors, prevents duplicate submission,
and clears accepted input without browser storage or analytics. The standalone
withdrawal route has no analytics/client router, strips its fragment before
explicit action, and keeps the token only in memory. Endpoint activation and
privacy publication remain gated by deployed acceptance.

Local browser integration starts isolated HTTP and Astro servers using the
production handlers/adapters with simulated AWS and an external private
fixture inbox. Hosted acceptance uses the real API, controlled receipt and
private state inspection; local checks do not substitute for it.

Feature-showcase sections may opt into card or editorial presentation and
attach review status to the section or individual items. The homepage
uses prominent, unframed feature titles attached directly to the hero.
Each image owns its card, using the provider-example treatment. Missing proof
can render as a clearly labeled placeholder
only in an explicitly approved local structural prototype. Draft labels and
placeholder panels are not publication-ready product evidence.

The homepage keeps all six features in one `featureShowcase.items` list.
Their list order is their reading order. An optional item
`layout: full-width` spans the desktop columns and uses a 16:9 image frame;
omitting it (or using `compact`) uses the normal column and a 3:4 frame.
All items use 3:4 frames on phones, below the existing 760px breakpoint.
The selected layout starts with four end-user features, followed by the
plugin and transparency features for deeper inspection.

To restore option A, reorder the same items to model families, plugins,
transparency, work from anywhere, vibe-anything, and session workspaces, then
remove the two `layout: full-width` settings. No component change or duplicate
feature content is needed. The six-feature group still precedes Getting
Started in either arrangement.

`ProofImage` owns the inset screenshot canvas, border, and light/dark background.
It fits the complete screenshot inside the canvas. `FeatureMedia` gives each
highlight image a card with optional `assets[].label` and
`assets[].description` displayed above the screenshot. Feature-level copy
stays outside the image card. Standard provider examples already own an image
card, so they omit the additional media wrapper to avoid nested outer cards.

`FeatureMedia` supplies
native horizontal scrolling and a small custom element that synchronizes
side chevron overlays and dots below the card with scroll position. Chevron
position follows the actual screenshot center, independently of caption height.
It handles resized
frames and removes its listeners/observer when Astro navigation removes the
element. Single images have no controls. Only pagination follows the image
card; no text link, caption, or scroll hint is added beneath it.

Shared grid rows align each compact pair's feature copy, image captions, and
screenshot canvases without fixed
text heights. At one column every item has independent rows; browsers without
subgrid retain ordinary vertical item flow. Screenshot galleries also reuse
the common image frame and keep titles/descriptions above it.

The former extra transparency and plugin-action galleries were folded into
their owning highlights. The `session-workbench` fragment identifies its
workspace highlight rather than a second lower-page pitch.

### Responsive proof sources and local candidates

An image asset can additionally define `srcCompact`, `srcCompactDark`,
`widthCompact`, and `heightCompact`. `ProofImage` uses that source in compact
feature placement at every viewport size. In expanded placement, `ThemedImage`
uses a `<picture>` source below the existing 760px breakpoint and the wide
image above it. Theme changes update both the image and source URLs. Existing
assets retain their original fields and behavior; the section layout is
independent of the source variants.

The Session actions candidate is available through an explicit local build:

```bash
CRYSTAL_SESSION_ACTIONS_PREVIEW=1 yarn build
CRYSTAL_SESSION_ACTIONS_PREVIEW=1 yarn preview --host 0.0.0.0 --port 4182
```

This applies the candidate to the first plugin-highlight image while retaining
its existing title/description and neighboring placeholders. It builds the
actual site under `artifacts/plugin-session-actions-site/` and copies only the
four generated candidate derivatives into that output. It does not change
authored homepage YAML, reviewed source masters, or `public/`. A normal build
continues to show the maintained placeholder.

Generate the required candidates through the catalog workflow documented in
[Visual Asset Processing Pipelines](../visual-assets.md). The preview is for
contextual review and is not final asset acceptance.

## Current Section Types

The current registry includes general product sections, richer proof and
action sections, mobile-specific sections, and legal content. Examples
include:

- hero and call-to-action sections;
- provider or configured-agent strips;
- feature grids and matrices;
- ordered getting-started workflows;
- action guides;
- feature/code showcases;
- screenshot galleries;
- prompt and code examples;
- mobile hero, feature, connection, and download sections;
- legal content.

Section type names are implementation details. Public content should use the
plain-language purpose of a section rather than explain its YAML or component
identity.

## Markdown

Markdown sources are loaded through the content helpers and transformed into
section data where a section definition supports them. Use Markdown when
structured prose is easier to maintain outside YAML. Keep page layout and
section ordering in YAML.

## Public Files

Files under `public/` are copied into the built site and referenced from page
content with root-relative paths.

- Draft screenshots, browser captures, and generated previews belong under
  ignored `artifacts/`.
- Only approved, sanitized production files belong under `public/`.
- Missing production images must fail validation or be omitted from the public
  page. Planning placeholders must not be rendered as product proof.

Theme-aware screenshots use one rendered image element with `src` and
`srcDark` content fields. The active theme source is selected by the layout
theme script, and below-the-fold proof remains lazy-loaded. The maintained
programmatic asset catalog, source lifecycle, deterministic derivative
commands, and browser checks are documented in
[Visual Asset Processing Pipelines](../visual-assets.md).
Framework users should start with
[Using the Visual Asset Framework](../visual-asset-framework.md), while
framework maintainers should use
[Visual Asset Framework Architecture](visual-content-and-screenshot-generation.md).

## Adding a Page

The current pattern is:

1. Add the authored page content under `src/content/pages/`.
2. Add an Astro route under `src/pages/`.
3. Load and prepare the page through the shared content helpers.
4. Render its sections through `SectionRenderer`.
5. Add navigation and footer links when the route should be publicly
   discoverable.
6. Verify responsive, accessible, link, and production behavior.

## Adding a Section Type

When existing sections cannot represent approved content clearly:

1. Add or extend the TypeScript content type in `src/content/pageTypes.ts`.
2. Add a section definition under `src/sections/`.
3. Add a content-neutral Astro component under `src/components/`.
4. Register the section in `src/section-system/registry.ts`.
5. Add focused content preparation or component tests where practical.
6. Exercise the section through a real page.

Do not add a new section type merely to encode page-specific styling or copy
that belongs in content.

## Source Boundaries

- `src/content/` is current public content.
- `visual_assets/` contains the executable visual catalog and reviewed source
  masters used to reproduce optimized public derivatives.
- This development page documents the current authoring and rendering system.
- The product website content specification defines intended communication
  outcomes.
- Research pages preserve supporting knowledge and uncertainty.
- Package-owned product behavior remains authoritative in the package that
  implements it.
- Generated `dist/` output is not edited.

## Build and Preview

From `landing_page/`:

```bash
yarn build
yarn preview
```

The package README documents public URL variables and the combined
landing/documentation-site smoke path.

For substantive content-system changes, verify:

- every content document loads;
- every registered section renders;
- public assets resolve;
- desktop and mobile layouts remain usable;
- keyboard and semantic accessibility;
- navigation and footer links;
- visual-asset catalog and theme-source behavior when public screenshots
  change;
- the production build;
- the landing-to-documentation browser smoke flow when applicable.
