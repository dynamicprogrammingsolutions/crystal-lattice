import { test, expect } from "@playwright/test";
import { createHash, randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";

const inbox = () => JSON.parse(readFileSync(process.env.WAITLIST_TEST_STATE, "utf8"));
const key = email => "email#" + createHash("sha256").update(email.toLowerCase()).digest("hex");
const staging = process.env.CRYSTAL_LATTICE_SITE_VARIANT === "staging";
const receiptSite = staging ? "https://staging.crystallattice.dev" : "https://crystallattice.dev";

async function join(page, email) {
  await page.goto("/");
  const form = page.locator("[data-waitlist-slot] form");
  await form.getByLabel("Email address").fill(email);
  await form.getByRole("checkbox").check();
  await form.getByRole("button", { name: "Join the mobile release waitlist" }).click();
  await expect(form.getByRole("status")).toContainText("Thanks.");
  return form;
}

for (const width of [320, 390, 768, 1440]) {
  test(`real local HTTP signup at ${width}px uses production client and SDK adapter`, async ({ page }) => {
    await page.setViewportSize({ width, height: 900 });
    const email = `browser-${randomUUID()}@example.com`;
    const form = await join(page, email);
    await expect(form.getByLabel("Email address")).toHaveValue("");
    await expect(form.getByRole("checkbox")).not.toBeChecked();
    const row = inbox().records[key(email)];
    expect(row).toEqual({ status: "active", hasEmail: true, confirmationState: "sent", hasSuppression: false });
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
  });
}

test("consent is unchecked and required; keyboard submission reaches backend once", async ({ page }) => {
  await page.goto("/");
  const form = page.locator("[data-waitlist-slot] form");
  await expect(form.getByRole("checkbox")).not.toBeChecked();
  await expect(form.getByRole("checkbox")).toHaveAttribute("required", "");
  const count = inbox().receipts.length;
  await form.getByLabel("Email address").fill(`keyboard-${randomUUID()}@example.com`);
  await form.getByRole("button").click();
  expect(inbox().receipts.length).toBe(count);
  await form.getByRole("checkbox").focus();
  await page.keyboard.press("Space");
  await page.keyboard.press("Tab");
  await expect(form.getByRole("link", { name: "Privacy policy" })).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(form.getByRole("button")).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(form.getByRole("status")).toContainText("Thanks.");
  expect(inbox().receipts.length).toBe(count + 1);
});

test("duplicate normalization does not generate another receipt", async ({ page }) => {
  const email = `duplicate-${randomUUID()}@example.com`;
  await join(page, email);
  const count = inbox().receipts.length;
  await join(page, email.toUpperCase());
  expect(inbox().receipts.length).toBe(count);
});

test("received link clears token; explicit withdrawal preserves signup and stores a separate entry", async ({ page }) => {
  const email = `withdraw-${randomUUID()}@example.com`;
  await join(page, email);
  const state = inbox();
  const receipt = state.receipts.find(receipt => receipt.key === key(email));
  const token = receipt.token;
  expect(new URL(receipt.url).origin).toBe(receiptSite);
  const requests = [];
  page.on("request", request => requests.push({ url: request.url(), referrer: request.headers().referer ?? "" }));
  await page.goto(`/waitlist/withdraw/#${token}`);
  await expect(page).toHaveURL(/\/waitlist\/withdraw\/$/);
  expect(inbox().records[key(email)].status).toBe("active");
  await expect(page.locator('[data-website-id],script[src*="insight"],script[src*="umami"]')).toHaveCount(0);
  await expect(page.locator("[data-staging-banner]")).toHaveCount(staging ? 1 : 0);
  await expect(page.locator('meta[name="robots"]')).toHaveAttribute(
    "content", staging ? "noindex, nofollow, noarchive, nosnippet" : "noindex",
  );
  if (staging) {
    await expect(page.locator('meta[name="googlebot"]')).toHaveAttribute(
      "content", "noindex, nofollow, noarchive, nosnippet",
    );
  }
  expect(await page.evaluate(() => document.querySelector('meta[name="referrer"]').content)).toBe("no-referrer");
  await page.getByRole("button", { name: "Withdraw", exact: true }).click();
  await expect(page.getByRole("status")).toContainText("withdrawn");
  expect(inbox().records[key(email)]).toEqual({
    status: "withdrawn", hasEmail: true, confirmationState: "sent", hasSuppression: true,
  });
  expect(requests.some(request => request.url.includes(token) || request.referrer.includes(token))).toBe(false);
  await join(page, email);
  expect(inbox().receipts.length).toBe(state.receipts.length);
});

test("invalid withdrawal link produces no request and a bounded message", async ({ page }) => {
  await page.goto("/waitlist/withdraw/#invalid");
  await expect(page).toHaveURL(/\/waitlist\/withdraw\/$/);
  await expect(page.getByRole("button", { name: "Withdraw", exact: true })).toBeDisabled();
  await expect(page.getByRole("status")).toContainText("incomplete or invalid");
});

test("service errors allow retry without reflecting private response details", async ({ page }) => {
  await page.goto("/");
  const form = page.locator("[data-waitlist-slot] form");
  await page.route("**/waitlist", route => route.fulfill({
    status: 503, contentType: "application/json", body: '{"private":"not for display"}',
  }));
  await form.getByLabel("Email address").fill("retry@example.com");
  await form.getByRole("checkbox").check();
  await form.getByRole("button").click();
  await expect(form.getByRole("status")).toContainText("try again");
  await expect(form.getByRole("status")).not.toContainText("not for display");
  await expect(form.getByRole("button")).toBeEnabled();
  await page.unroute("**/waitlist");
  await form.getByRole("button").click();
  await expect(form.getByRole("status")).toContainText("Thanks.");
});

test("pending submission is announced and cannot be submitted twice", async ({ page }) => {
  await page.goto("/");
  const form = page.locator("[data-waitlist-slot] form");
  let release;
  const gate = new Promise(resolve => { release = resolve; });
  let count = 0;
  await page.route("**/waitlist", async route => {
    count++;
    await gate;
    await route.continue();
  });
  await form.getByLabel("Email address").fill(`pending-${randomUUID()}@example.com`);
  await form.getByRole("checkbox").check();
  await form.getByRole("button").click();
  await expect(form.getByRole("button")).toBeDisabled();
  await expect(form.getByRole("status")).toContainText("Joining");
  await expect(form).toHaveAttribute("aria-busy", "true");
  await form.evaluate(element => element.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true })));
  release();
  await expect(form.getByRole("status")).toContainText("Thanks.");
  expect(count).toBe(1);
});
test('the active form links to the applicable waitlist policy', async ({ page }) => {
  await page.goto('/#get-mobile');
  const mobile = page.locator('#get-mobile');
  await expect(mobile).not.toContainText('form will be added');
  await mobile.getByRole('link', { name: 'Privacy policy' }).click();
  const section = page.locator('section').filter({ has: page.getByRole('heading', { name: 'Mobile release waitlist' }) });
  await expect(section).toContainText('Oregon, United States');
  await expect(section).toContainText('12 months');
  await expect(section).toContainText('30 days');
  await expect(section).toContainText('permanent deletion');
  await expect(section.getByRole('link', { name: 'support@dynamicprogrammingsolutions.com' }))
    .toHaveAttribute('href', 'mailto:support@dynamicprogrammingsolutions.com');
});

test('without JavaScript the form cannot submit personal data to the static site', async ({ browser, baseURL }) => {
  const context = await browser.newContext({ javaScriptEnabled: false, baseURL });
  try {
    const page = await context.newPage();
    await page.goto('/#get-mobile');
    const form = page.locator('[data-waitlist-slot] form');
    await expect(form.getByLabel('Email address')).toBeDisabled();
    await expect(form.getByRole('button')).toBeDisabled();
    const notice = form.locator('noscript p');
    await expect(notice).toBeVisible();
    await expect(notice).toContainText('Enable JavaScript', { useInnerText: true });
  } finally {
    await context.close();
  }
});
