import { defineConfig } from "@playwright/test";
import { existsSync, mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { randomUUID } from "node:crypto";
import { tmpdir } from "node:os";
import { join } from "node:path";

const port = Number(process.env.PLAYWRIGHT_PORT ?? "4186");
const apiPort = Number(process.env.WAITLIST_TEST_API_PORT ?? "4187");
for (const value of [port, apiPort]) {
  if (!Number.isInteger(value) || value < 1024 || value > 65535) throw new Error("Invalid test port.");
}
const hosted = process.env.WAITLIST_PUBLIC_TEST === "1";
const variant = process.env.CRYSTAL_LATTICE_SITE_VARIANT ?? "production";
if (!["production", "staging"].includes(variant)) throw new Error("Invalid website variant.");
const receiptSite = variant === "staging" ? "https://staging.crystallattice.dev" : "https://crystallattice.dev";
if (hosted && !process.env.WAITLIST_SITE_URL) throw new Error("Public test requires WAITLIST_SITE_URL.");
const directory = process.env.WAITLIST_TEST_DIRECTORY ??
  mkdtempSync(join(tmpdir(), "crystal-waitlist-tests-"));
const owner = process.env.WAITLIST_TEST_OWNER ?? randomUUID();
const marker = join(directory, ".owner");
if (process.env.WAITLIST_TEST_DIRECTORY) {
  if (!existsSync(marker) || readFileSync(marker, "utf8") !== owner) {
    throw new Error("Waitlist scratch directory is not owned by this test run.");
  }
} else {
  writeFileSync(marker, owner, { mode: 0o600, flag: "wx" });
}
process.env.WAITLIST_TEST_DIRECTORY = directory;
process.env.WAITLIST_TEST_OWNER = owner;
if (!hosted) process.env.WAITLIST_TEST_STATE = join(directory, "private-inbox.json");
process.env.WAITLIST_TEST_API_URL = process.env.PUBLIC_CRYSTAL_LATTICE_WAITLIST_API_URL ??
  `http://127.0.0.1:${apiPort}`;
const baseURL = hosted ? process.env.WAITLIST_SITE_URL : `http://127.0.0.1:${port}`;
const quote = value => "'" + value.replaceAll("'", "'\\''") + "'";
const python = process.env.WAITLIST_PYTHON ?? new URL("../.venv/bin/python", import.meta.url).pathname;

export default defineConfig({
  testDir: "./tests/waitlist-browser",
  testMatch: hosted ? "public.spec.mjs" : "local.spec.mjs",
  outputDir: join(directory, "results"),
  preserveOutput: "never",
  globalTeardown: "./tests/waitlist-browser/cleanup.mjs",
  workers: 1,
  timeout: 30000,
  reporter: hosted ? "./tests/waitlist-browser/private-reporter.mjs" : "list",
  use: { baseURL, trace: "off", screenshot: "off", video: "off", reducedMotion: "reduce" },
  webServer: hosted ? undefined : [
    {
      command: `${quote(python)} ../deploy/aws-waitlist/tests/http_fixture.py --port ${apiPort} --origin ${quote(baseURL)} --state ${quote(process.env.WAITLIST_TEST_STATE)} --site-url ${quote(receiptSite)}`,
      port: apiPort,
      reuseExistingServer: false,
      timeout: 30000,
    },
    {
      command: `yarn build:${variant} && yarn preview:${variant} --host 127.0.0.1 --port ${port}`,
      url: baseURL,
      reuseExistingServer: false,
      timeout: 120000,
      env: {
        CRYSTAL_WAITLIST_LOCAL_PREVIEW: "1",
        PUBLIC_CRYSTAL_LATTICE_WAITLIST_API_URL: `http://127.0.0.1:${apiPort}`,
      },
    },
  ],
});