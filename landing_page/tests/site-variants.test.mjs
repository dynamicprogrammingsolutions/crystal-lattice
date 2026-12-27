import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readFile, readdir } from "node:fs/promises";
import test from "node:test";
import { load } from "js-yaml";

const productionHomeUrl = new URL(
  "../sites/production/content/pages/home.yaml",
  import.meta.url,
);
const stagingHomeUrl = new URL(
  "../sites/staging/content/pages/home.yaml",
  import.meta.url,
);
const productionGettingStartedUrl = new URL(
  "../sites/production/content/sections/getting-started.yaml",
  import.meta.url,
);

test("production homepage source exactly matches the approved historical baseline", async () => {
  const actual = await readFile(productionHomeUrl, "utf8");
  assert.equal(
    createHash("sha256").update(actual).digest("hex"),
    "8dd7f715d97cd6fb89c7aeb58e6200e9a6a2470d701994a906c9047c900315d2",
  );

  try {
    const expected = execFileSync(
      "git",
      [
        "show",
        "d3fe28a62ccdf82451e8273dc30245ca9075f0dd:landing_page/src/content/pages/home.yaml",
      ],
      {
        cwd: new URL("../..", import.meta.url),
        encoding: "utf8",
        stdio: ["ignore", "pipe", "ignore"],
      },
    );
    assert.equal(actual, expected);
  } catch (error) {
    if (!error || typeof error !== "object" || error.status !== 128) {
      throw error;
    }
  }
});

test("production Getting Started has six steps and no review or visual placeholders", async () => {
  const section = load(await readFile(productionGettingStartedUrl, "utf8"));
  assert.equal(section.type, "gettingStarted");
  assert.deepEqual(
    section.steps.map(({ id, kind }) => ({ id, kind })),
    [
      { id: "install", kind: "install" },
      { id: "start-workspace", kind: "command" },
      { id: "download-desktop", kind: "desktop-download" },
      { id: "connect-desktop", kind: "desktop-connect" },
      { id: "get-mobile", kind: "mobile-download" },
      { id: "connect-mobile", kind: "mobile-connect" },
    ],
  );
  const serialized = JSON.stringify(section);
  assert.doesNotMatch(
    serialized,
    /reviewStatus|placeholder-needed|Planned visual/,
  );
  // The first step installs the application; the tool's own installers are
  // on the download page.
  assert.match(
    section.steps[0].install.methods[0].download.href,
    /^\$release:manage:/,
  );
  assert.doesNotMatch(serialized, /crystal-lattice-cli\/install\.(?:sh|ps1)/);
  for (const step of section.steps) {
    assert.equal(step.media, undefined);
  }
});

test("production sends the hero's primary action to the download page and drops its install chooser", async () => {
  const adjustments = load(
    await readFile(
      new URL(
        "../sites/production/content/home-adjustments.yaml",
        import.meta.url,
      ),
      "utf8",
    ),
  );
  assert.deepEqual(adjustments, {
    hero: {
      removeInstall: true,
      primaryAction: {
        label: "Download",
        href: "/download",
      },
    },
  });
});

test("staging retains the in-progress homepage instead of the production baseline", async () => {
  const staging = load(await readFile(stagingHomeUrl, "utf8"));
  assert.ok(staging.sections.some(({ id }) => id === "product-highlights"));
  assert.ok(staging.sections.some(({ id }) => id === "getting-started"));
  assert.equal(
    staging.sections.some(({ id }) => id === "computer-to-phone"),
    false,
  );
});

test("draft homepage assets are owned by staging and unavailable to production public sources", async () => {
  const stagingAssets = await readdir(
    new URL("../sites/staging/public/homepage-draft/", import.meta.url),
  );
  assert.deepEqual(stagingAssets.sort(), [
    "agent-claude-dark.webp",
    "agent-claude-light.webp",
    "agent-codex-dark.webp",
    "agent-codex-light.webp",
    "vibe-dark.webp",
    "vibe-light.webp",
  ]);
  let sharedDraftAssets = [];
  try {
    sharedDraftAssets = await readdir(
      new URL("../public/homepage-draft/", import.meta.url),
    );
  } catch (error) {
    if (!error || typeof error !== "object" || error.code !== "ENOENT") {
      throw error;
    }
  }
  assert.deepEqual(sharedDraftAssets, []);
});
