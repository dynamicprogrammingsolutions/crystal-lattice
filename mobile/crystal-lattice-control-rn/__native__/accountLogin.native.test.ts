import { execFile, spawn } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { promisify } from "node:util";
import { FetchTransport, RestAgentBackend } from "@crystal-lattice/frontend-sdk";
import { startBridgeAuthControl, startBridgeAuthFixture } from "../../../test/fixture/bridge-auth/backend";

const execute = promisify(execFile);
jest.setTimeout(45 * 60_000);

test("mobile account UI and real browser login through Detox and XCTest", async () => {
  const framework = process.env.ACCOUNT_TEST_FRAMEWORK || "both";
  if (!["both", "detox", "xctest"].includes(framework)) throw new Error("Unknown account test framework");
  const fixture = await startBridgeAuthFixture({ tls: true });
  const supplied = process.env.DETOX_IOS_DEVICE_ID;
  const recordPath = path.resolve("ios/build/account-ui-fixture.json");
  let simulator = supplied;
  let control: Awaited<ReturnType<typeof startBridgeAuthControl>> | null = null;
  try {
    if (!fixture.record.caCertificate) throw new Error("The mobile account suite requires an HTTPS fixture.");
    control = await startBridgeAuthControl(fixture);
    simulator = supplied || (await execute("xcrun", [
      "simctl", "create", `Crystal account acceptance ${Date.now()}`,
      "com.apple.CoreSimulator.SimDeviceType.iPhone-16e",
      "com.apple.CoreSimulator.SimRuntime.iOS-26-1",
    ])).stdout.trim();
    fs.mkdirSync(path.dirname(recordPath), { recursive: true });
    fs.writeFileSync(recordPath, JSON.stringify({
      issuer: fixture.record.issuer, bridgeHttpUrl: fixture.record.bridgeHttpUrl,
      primaryServerId: fixture.record.serverId,
      matchingBridgeHttpUrl: fixture.record.matchingBridgeHttpUrl,
      secondary: {
        bridgeHttpUrl: fixture.record.secondary.bridgeHttpUrl,
        serverId: fixture.record.secondary.serverId,
      },
      controlUrl: control.url, controlKey: control.key,
    }), { mode: 0o600 });
    const env: NodeJS.ProcessEnv = {
      ...process.env, FORCE_BUNDLING: "1",
      DETOX_IOS_DEVICE_ID: simulator, BRIDGE_AUTH_FIXTURE_DIR: fixture.directory,
    };
    const run = (command: string, args: string[]) => new Promise<void>((resolve, reject) => {
      const child = spawn(command, args, { cwd: process.cwd(), env, stdio: "inherit" });
      child.on("error", reject);
      child.on("exit", code => code === 0 ? resolve() : reject(new Error(`${command} exited ${code}`)));
    });
    const xcode = [
      "-workspace", "ios/CrystalLatticeControlRN.xcworkspace",
      "-scheme", "CrystalLatticeAccountUITests", "-configuration", "Release",
      "-destination", `platform=iOS Simulator,id=${simulator}`,
      "-derivedDataPath", "ios/build", "-jobs", process.env.ACCOUNT_XCODE_JOBS || "3",
      "-parallel-testing-enabled", "NO",
    ];
    env.ACCOUNT_BROWSER_CONSENT_XCODE_ARGS = JSON.stringify([
      ...xcode, "test-without-building", "-only-testing:CrystalLatticeAccountUITests/SystemBrowserConsentUITests",
    ]);
    const devices = JSON.parse((await execute("xcrun", ["simctl", "list", "devices", "-j"])).stdout).devices;
    const device = Object.values(devices).flat().find((item: any) => item.udid === simulator) as any;
    if (device?.state !== "Booted") await execute("xcrun", ["simctl", "boot", simulator]);
    await execute("xcrun", ["simctl", "bootstatus", simulator, "-b"]);
    await execute("open", ["-a", "Simulator", "--args", "-CurrentDeviceUDID", simulator]);
    const rootDER = path.join(path.dirname(fixture.record.caCertificate), "root.cer");
    await execute("openssl", ["x509", "-in", fixture.record.caCertificate, "-outform", "DER", "-out", rootDER]);
    await execute("xcrun", ["simctl", "keychain", simulator, "add-root-cert", rootDER]);
    await run("xcodebuild", [...xcode, "build-for-testing"]);
    if (framework !== "xctest") {
      await run(path.resolve("node_modules/.bin/detox"), [
        "test", "-c", "ios.sim.release", "e2e/accountProfiles.e2e.test.ts", "--cleanup",
      ]);
    }
    if (framework !== "detox") {
      await execute("xcrun", ["simctl", "uninstall", simulator, "com.dynamicprogrammingsolutions.crystallatticecontrolrn"])
        .catch(() => {});
      const backend = new RestAgentBackend({
        transport: new FetchTransport({ baseUrl: fixture.record.secondary.baseUrl }),
      });
      const existing = (await backend.listSessions()).length;
      await run("xcodebuild", [
        ...xcode, "test-without-building", "-only-testing:CrystalLatticeAccountUITests/AccountLoginUITests",
      ]);
      const afterBrowser = (await backend.listSessions()).length;
      expect(afterBrowser).toBeGreaterThan(existing);
      if (framework === "both") {
        env.ACCOUNT_SAVED_CONNECTION = "1";
        await run(path.resolve("node_modules/.bin/detox"), [
          "test", "-c", "ios.sim.release", "e2e/accountProfiles.e2e.test.ts", "--reuse", "--cleanup",
        ]);
        expect((await backend.listSessions()).length).toBe(afterBrowser + 1);
      }
    }
    await fixture.verifyProxy();
  } finally {
    fs.rmSync(recordPath, { force: true });
    await control?.close();
    await fixture.stop();
    if (!supplied && simulator) {
      await execute("xcrun", ["simctl", "shutdown", simulator]).catch(() => {});
      await execute("xcrun", ["simctl", "delete", simulator]);
    }
  }
});