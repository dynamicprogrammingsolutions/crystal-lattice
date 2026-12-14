import { test, expect } from "@playwright/test";
import { existsSync, readFileSync, realpathSync, statSync } from "node:fs";
import { execFileSync } from "node:child_process";
import { dirname, isAbsolute, join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { receivedWithdrawalUrl } from "./received-link.mjs";

const input = process.env.WAITLIST_PRIVATE_TEST_CONFIG;
const root = fileURLToPath(new URL("../../../", import.meta.url));
if (!input || !isAbsolute(input)) {
  throw new Error("Set WAITLIST_PRIVATE_TEST_CONFIG to a protected file outside the repository.");
}
const path = realpathSync(input);
let parent = dirname(path);
let insideGit = false;
while (true) {
  if (existsSync(join(parent, ".git"))) insideGit = true;
  const next = dirname(parent);
  if (next === parent) break;
  parent = next;
}
if (insideGit || !relative(root, path).startsWith("..") || (statSync(path).mode & 0o077)) {
  throw new Error("Set WAITLIST_PRIVATE_TEST_CONFIG to a protected file outside the repository.");
}
const config = JSON.parse(readFileSync(path, "utf8"));
if (!config.email || !config.profile || !config.stack) throw new Error("Private test config is incomplete.");
const phase = process.env.WAITLIST_PUBLIC_PHASE;
if (!["signup", "withdrawal"].includes(phase)) throw new Error("Select signup or withdrawal phase explicitly.");
const python = process.env.WAITLIST_PYTHON ?? fileURLToPath(new URL("../../../.venv/bin/python", import.meta.url));
const helper = fileURLToPath(new URL("../../../deploy/aws-waitlist/tests/public_state.py", import.meta.url));
const state = () => JSON.parse(execFileSync(python, [helper, path], { encoding: "utf8" }));

if (phase === "signup") {
  test("controlled public signup crosses production page, API and stored state", async ({ page }) => {
    expect(state().exists).toBe(false);
    await page.goto("/");
    const form = page.locator("[data-waitlist-slot] form");
    await form.getByLabel("Email address").fill(config.email);
    await form.getByRole("checkbox").check();
    await form.getByRole("button").click();
    await expect(form.getByRole("status")).toContainText("Thanks.");
    expect(state()).toEqual({
      exists: true, status: "active", confirmationState: "sent",
      hasEmail: true, emailMatches: true, activeForExport: true, hasSuppression: false,
    });
  });
} else {
  test("received recipient link withdraws through public page and excludes export", async ({ page }) => {
    const link = receivedWithdrawalUrl(config.withdrawalUrl, process.env.WAITLIST_SITE_URL);
    expect(state().status).toBe("active");
    await page.goto(link);
    expect(new URL(page.url()).hash === "").toBe(true);
    expect(state().status).toBe("active");
    await page.getByRole("button", { name: "Withdraw", exact: true }).click();
    await expect(page.getByRole("status")).toContainText("withdrawn");
    expect(state()).toEqual({
      exists: true, status: "withdrawn", confirmationState: "sent",
      hasEmail: true, emailMatches: true, activeForExport: false, hasSuppression: true,
    });
  });
}