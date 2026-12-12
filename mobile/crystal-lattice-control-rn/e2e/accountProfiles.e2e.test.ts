/// <reference types="detox" />

import * as detox from "detox";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
import { startBridgeAuthFixture } from "../../../test/fixture/bridge-auth/backend";
import { waitForAsync } from "../../../packages/frontend-sdk/src/integration/harness";

const detoxExpect = detox.expect;
const execute = promisify(execFile);
let fixture: Awaited<ReturnType<typeof startBridgeAuthFixture>>;

async function settle() {
  await new Promise(resolve => setTimeout(resolve, 500));
}

async function launch() {
  await device.launchApp({
    newInstance: true, launchArgs: { detoxEnableSynchronization: "0" },
  });
  await device.disableSynchronization();
  await waitFor(element(by.id("global-account-menu"))).toBeVisible().withTimeout(30000);
}

async function requestCount(port: number) {
  const entries = JSON.parse(await fixture.command("accesses")) as Array<{ port: number; path: string }>;
  return entries.filter(entry => entry.port === port && ["/application/o/authorize/", "/if/flow/crystal-bridge-authentication/"].includes(entry.path)).length;
}

async function waitForAuthorization(port: number, before: number) {
  if (device.getPlatform() === "ios" && await requestCount(port) <= before) {
    const args = process.env.ACCOUNT_BROWSER_CONSENT_XCODE_ARGS;
    if (!args) throw new Error("Use test:ios-ui:accounts for the native system-consent driver");
    await execute("xcodebuild", JSON.parse(args), {timeout: 120000, maxBuffer: 8 * 1024 * 1024});
  }
  await waitForAsync(async () => {
    if (await requestCount(port) > before) return true;
    if (device.getPlatform() !== "android") return false;
    // The app trusts the disposable CA. The separately installed system browser
    // uses the emulator's trust store, so its received HTTPS intent is the
    // observable handoff before the browser itself establishes TLS.
    const { stdout } = await execute("adb", ["-s", device.id, "shell", "dumpsys", "activity", "activities"]);
    return stdout.split("\n").some(line =>
      line.includes("android.intent.action.VIEW") && line.includes(`https://127.0.0.1:${port}/`));
  }, { timeoutMs: 30000 });
}

describe("global and bridge account entry points", () => {
  beforeAll(async () => {
    fixture = await startBridgeAuthFixture({ tls: true });
    if (device.getPlatform() === "android") {
      for (const url of [fixture.record.issuer, fixture.record.secondary.issuer, fixture.record.secondary.bridgeHttpUrl]) {
        await device.reverseTcpPort(Number(new URL(url).port));
      }
    }
  }, 600000);
  afterAll(async () => { await fixture?.stop(); }, 600000);

  it("persists global settings and routes independent real browser attempts to their issuers", async () => {
    await device.launchApp({
      newInstance: true, delete: true, launchArgs: { detoxEnableSynchronization: "0" },
    });
    await device.disableSynchronization();
    await waitFor(element(by.id("global-account-menu"))).toBeVisible().withTimeout(30000);
    await detoxExpect(element(by.id("connections-bridge-login"))).not.toExist();
    await detoxExpect(element(by.id("connections-bridge-logout"))).not.toExist();
    await element(by.id("global-account-menu")).tap();
    await waitFor(element(by.id("global-account-settings"))).toBeVisible().withTimeout(10000);
    await settle();
    await element(by.id("global-account-settings")).tap();
    await settle();
    await waitFor(element(by.id("account-issuer-input"))).toBeVisible().withTimeout(10000);
    await settle();
    await element(by.id("account-issuer-input")).tap();
    await element(by.id("account-issuer-input")).replaceText(fixture.record.issuer);
    await element(by.id("account-issuer-input")).tapReturnKey();
    await waitFor(element(by.id("account-issuer-input"))).toHaveText(fixture.record.issuer).withTimeout(5000);
    await settle();
    await element(by.id("account-settings-save")).tap();
    await waitFor(element(by.id("account-settings-saved"))).toBeVisible().withTimeout(10000);
    await element(by.id("global-settings-modal-close")).tap();
    await settle();
    await launch();
    await element(by.id("global-account-menu")).tap();
    await waitFor(element(by.id("global-account-issuer")))
      .toHaveText(new URL(fixture.record.issuer).host).withTimeout(10000);
    const firstPort = Number(new URL(fixture.record.issuer).port);
    const firstBefore = await requestCount(firstPort);
    await settle();
    await element(by.id("global-account-login")).tap();
    await waitForAuthorization(firstPort, firstBefore);
    await launch();
    await element(by.id("connections-new-connection")).tap();
    await waitFor(element(by.id("connection-method-bridge"))).toBeVisible().withTimeout(10000);
    await settle();
    await element(by.id("connection-method-bridge")).tap();
    await waitFor(element(by.id("bridge-add-new"))).toBeVisible().withTimeout(10000);
    await element(by.id("bridge-add-new")).tap();
    await element(by.id("bridge-url-input")).tap();
    await element(by.id("bridge-url-input")).replaceText(fixture.record.secondary.bridgeHttpUrl);
    await element(by.id("bridge-url-input")).tapReturnKey();
    await waitFor(element(by.id("bridge-address-login"))).toExist().withTimeout(20000);
    await element(by.id("connection-wizard-scroll")).scrollTo("bottom");
    const secondPort = Number(new URL(fixture.record.secondary.issuer).port);
    const secondBefore = await requestCount(secondPort);
    await element(by.id("bridge-connect-button")).tap();
    await element(by.id("connection-wizard-scroll")).scrollTo("top");
    await waitFor(element(by.text("Bridge login required"))).toBeVisible().withTimeout(15000);
    await settle();
    await element(by.id(`notification-banner-bridge:${fixture.record.secondary.bridgeHttpUrl}-action-login`)).tap();
    await waitForAuthorization(secondPort, secondBefore);
    await launch();
    await element(by.id("global-account-menu")).tap();
    await waitFor(element(by.id("global-account-issuer")))
      .toHaveText(new URL(fixture.record.issuer).host).withTimeout(10000);
    await detoxExpect(element(by.id("global-account-state"))).toHaveText("Signed out");
  }, 240000);
});