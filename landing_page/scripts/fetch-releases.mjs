#!/usr/bin/env node

// Writes the three documents the website's release pages are built from,
// fetching them from the download domain, so that the website names what the
// domain serves and nothing has to be committed for it.
//
//   node scripts/fetch-releases.mjs            // a document that cannot be fetched leaves the committed file
//   node scripts/fetch-releases.mjs --strict   // a document that cannot be fetched fails the build
//
// CRYSTAL_LATTICE_RELEASES_BASE_URL names the domain; the default is the
// production download domain, which the staging site shows too (a rehearsal
// names the testing domain). The documents are
// <base>/crystal-lattice-cli/website-release.yaml,
// <base>/crystal-lattice-manage/website-release.yaml and
// <base>/crystal-lattice-desktop/website-release.yaml, each written by its
// product's release.

import { mkdirSync, writeFileSync } from "node:fs";
import path from "node:path";
import { load } from "js-yaml";

const DOCUMENTS = {
  cli: "crystal-lattice-cli",
  manage: "crystal-lattice-manage",
  desktop: "crystal-lattice-desktop",
};

const strict = process.argv.includes("--strict");
const base = (
  process.env.CRYSTAL_LATTICE_RELEASES_BASE_URL ||
  "https://download.crystallattice.dev"
).replace(/\/+$/, "");
const target = path.join(process.cwd(), "src", "content", "releases");
mkdirSync(target, { recursive: true });

/** The shape `src/content/loadRelease.ts` reads; a document of another shape
 * is refused here rather than breaking pages that expect a file of it. The
 * build number (the tool's, from its second build of a version on) is
 * optional. */
function isProductRelease(value) {
  if (!value || typeof value !== "object") return false;
  const release = value;
  return (
    typeof release.product === "string" &&
    typeof release.version === "string" &&
    (release.buildNumber === undefined ||
      (Number.isInteger(release.buildNumber) && release.buildNumber > 0)) &&
    typeof release.tag === "string" &&
    Array.isArray(release.files) &&
    release.files.every(
      (file) =>
        file &&
        typeof file.target === "string" &&
        typeof file.form === "string" &&
        typeof file.kind === "string" &&
        typeof file.name === "string" &&
        typeof file.url === "string" &&
        typeof file.sha256 === "string",
    )
  );
}

async function fetchDocument(product, prefix) {
  const url = `${base}/${prefix}/website-release.yaml`;
  const response = await fetch(url, {
    headers: { "user-agent": "crystal-lattice-website" },
    signal: AbortSignal.timeout(30_000),
  });
  if (!response.ok) {
    throw new Error(`${url}: HTTP ${response.status}`);
  }
  const text = await response.text();
  const document = load(text);
  const accepted =
    product === "desktop"
      ? isDesktopRelease(document)
      : isProductRelease(document);
  if (!accepted) {
    throw new Error(`${url}: not a release document of the expected shape`);
  }
  return { url, text };
}

/** The shape `src/content/loadDesktopRelease.ts` reads. */
function isDesktopRelease(value) {
  if (!value || typeof value !== "object") return false;
  const release = value;
  return (
    typeof release.product === "string" &&
    typeof release.version === "string" &&
    Number.isInteger(release.buildNumber) &&
    typeof release.minimumMacos === "string" &&
    Array.isArray(release.architectures) &&
    release.architectures.length > 0 &&
    release.architectures.every((item) => typeof item === "string") &&
    !!release.dmg &&
    typeof release.dmg.filename === "string" &&
    typeof release.dmg.url === "string" &&
    typeof release.dmg.sha256 === "string"
  );
}

let failed = false;
for (const [product, prefix] of Object.entries(DOCUMENTS)) {
  const file = path.join(target, `${product}.yaml`);
  try {
    const { text } = await fetchDocument(product, prefix);
    writeFileSync(file, text);
    console.log(
      `fetch-releases: ${product}: ${path.relative(process.cwd(), file)} from ${base}/${prefix}`,
    );
  } catch (error) {
    if (strict) {
      console.error(`fetch-releases: ${error.message}`);
      failed = true;
    } else {
      console.warn(
        `fetch-releases: ${error.message}; the committed ${path.relative(process.cwd(), file)} stays`,
      );
    }
  }
}
process.exit(failed ? 1 : 0);
