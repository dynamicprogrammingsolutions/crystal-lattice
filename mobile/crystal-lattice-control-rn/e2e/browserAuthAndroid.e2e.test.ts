/// <reference types="detox" />

import assert from "node:assert/strict";
import { execFile, spawn, type ChildProcess } from "node:child_process";
import { promisify } from "node:util";
import { createHash } from "node:crypto";
import http from "node:http";
import net from "node:net";
import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import { FetchTransport, RestAgentBackend } from "@crystal-lattice/frontend-sdk";
import {
  startBackendServer,
  type StartedServer,
} from "../../../packages/frontend-sdk/src/integration/harness";

const execute = promisify(execFile);
const APP_ID = "com.dynamicprogrammingsolutions.crystallatticecontrolrn";
const CODE = "android-native-code-canary";
const STATE = "android-native-state-canary";
let authorizationServer: http.Server;
let fixturePort: number;
const occupiers: Array<{ process: ChildProcess; pid: string }> = [];
let pendingAuthorize: URL | null = null;
let tokenRequests: Array<Record<string, string>> = [];
let mode: "automatic" | "manual" | "denied" = "automatic";

async function adb(...args: string[]): Promise<string> {
  const { stdout } = await execute(
    "adb",
    ["-s", device.id, ...args],
    { maxBuffer: 8 * 1024 * 1024 },
  );
  return stdout;
}

function rawRequest(
  localPort: number,
  request: string,
): Promise<string> {
  return new Promise((resolve, reject) => {
    const socket = net.createConnection({ host: "127.0.0.1", port: localPort });
    let response = "";
    socket.setEncoding("utf8");
    socket.on("connect", () => socket.write(request));
    socket.on("data", (chunk) => { response += chunk; });
    socket.on("end", () => { socket.destroy(); resolve(response); });
    socket.on("error", reject);
    socket.setTimeout(15_000, () => {
      socket.destroy();
      reject(new Error("Native receiver did not complete its bounded request"));
    });
  });
}

async function forward(port: number): Promise<number> {
  return Number((await adb("forward", "tcp:0", `tcp:${port}`)).trim());
}

function callbackRequest(port = 1455, query = `code=${CODE}&state=${STATE}`) {
  return [
    `GET /auth/callback?${query} HTTP/1.1`,
    `Host: localhost:${port}`,
    "Connection: close",
    "",
    "",
  ].join("\r\n");
}

async function status(value: string) {
  await waitFor(element(by.id("browser-auth-native-harness-status")))
    .toHaveText(value)
    .withTimeout(30_000);
}

async function launch(options: {
  receiverOnly?: boolean;
  ports?: number[];
  callbackPath?: string;
} = {}) {
  pendingAuthorize = null;
  await device.launchApp({
    newInstance: true,
    launchArgs: {
      detoxEnableSynchronization: "0",
      clcBrowserAuthHarness: "1",
      ...(options.receiverOnly !== false
        ? { clcBrowserAuthScenario: "receiver_only" }
        : { clcBrowserAuthAuthorizeUrl: `http://10.0.2.2:${fixturePort}/authorize` }),
      ...(options.ports ? { clcBrowserAuthPorts: options.ports.join(",") } : {}),
      ...(options.callbackPath ? { clcBrowserAuthPath: options.callbackPath } : {}),
    },
  });
  await device.disableSynchronization();
  if (options.receiverOnly !== false) await status("waiting");
}

async function until(condition: () => boolean | Promise<boolean>) {
  const deadline = Date.now() + 30_000;
  while (Date.now() < deadline) {
    if (await condition()) return;
    await new Promise((resolve) => setTimeout(resolve, 100));
  }
  throw new Error("Expected browser-auth condition was not reached");
}

async function appReturned() {
  await until(async () =>
    (await adb("shell", "dumpsys activity activities"))
      .split("\n")
      .some((line) => line.includes("topResumedActivity=") && line.includes(APP_ID)),
  );
}

async function nativeUi(): Promise<string> {
  await adb("shell", "uiautomator dump /data/local/tmp/clc-browser-auth-ui.xml");
  return adb("shell", "cat /data/local/tmp/clc-browser-auth-ui.xml");
}

function nodeForId(xml: string, id: string): string | undefined {
  return xml.match(/<node\b[^>]*>/g)?.find((node) =>
    node.includes(`resource-id="${id}"`),
  );
}

async function modalStatus(message: string) {
  await until(async () => {
    const node = nodeForId(await nativeUi(), "session-browser-auth-status-message");
    return node?.includes(`text="${message}"`) === true;
  });
}

async function tapNativeId(id: string) {
  let node: string | undefined;
  await until(async () => {
    node = nodeForId(await nativeUi(), id);
    const bounds = node?.match(/bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"/);
    return Boolean(bounds && Number(bounds[3]) > Number(bounds[1]) &&
      Number(bounds[4]) > Number(bounds[2]));
  });
  assert.ok(node, "The production UI control must be present");
  const bounds = node.match(/bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"/);
  assert.ok(bounds);
  const [, left, top, right, bottom] = bounds.map(Number);
  await adb("shell", "input", "tap",
    String(Math.floor((left + right) / 2)),
    String(Math.floor((top + bottom) / 2)),
  );
}

async function closeAuthModal() {
  await tapNativeId("session-browser-auth-close");
  await until(async () =>
    nodeForId(await nativeUi(), "session-browser-auth-status") === undefined,
  );
}

async function startFromSessionMenu() {
  await tapNativeId("session-actions-menu");
  await tapNativeId("actions-menu-action-session_browser_auth:chatgpt_auth_browser_login");
}

async function callbackPortClosed(port: number) {
  const sockets = await adb("shell", "cat /proc/net/tcp /proc/net/tcp6");
  const hexPort = port.toString(16).toUpperCase().padStart(4, "0");
  assert.ok(
    !sockets.split("\n").some(
      (row) => row.includes(`:${hexPort} `) && row.trim().split(/\s+/)[3] === "0A",
    ),
    "The callback listener must close after a terminal outcome",
  );
}

function returnFromFixture(response: http.ServerResponse, authorization: URL) {
  const callback = new URL(authorization.searchParams.get("redirect_uri")!);
  if (mode === "denied") {
    callback.searchParams.set("error", "access_denied");
  } else {
    callback.searchParams.set("code", CODE);
  }
  callback.searchParams.set("state", authorization.searchParams.get("state") || STATE);
  response.writeHead(302, {
    Location: callback.toString(),
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
  }).end();
}

beforeAll(async () => {
  assert.equal(device.getPlatform(), "android");
  assert.match(device.id, /^emulator-/);
  await adb("root");
  await adb("wait-for-device");
  assert.equal((await adb("shell", "id -u")).trim(), "0",
    "Private-store inspection requires a root-capable Google APIs emulator");
  authorizationServer = http.createServer((request, response) => {
    const url = new URL(request.url || "/", "http://fixture.test");
    if (url.pathname === "/authorize" || url.pathname === "/oauth/authorize") {
      pendingAuthorize = url;
      if (mode === "manual") {
        response.writeHead(200, {
          "Content-Type": "text/html",
          "Cache-Control": "no-store",
        }).end('<!doctype html><title>Local sign-in fixture</title><a href="/complete">Complete sign-in</a>');
      } else {
        returnFromFixture(response, url);
      }
      return;
    }
    if (url.pathname === "/complete" && pendingAuthorize) {
      returnFromFixture(response, pendingAuthorize);
      return;
    }
    if (request.method === "POST" && url.pathname === "/oauth/token") {
      let body = "";
      request.on("data", (chunk) => { body += String(chunk); });
      request.on("end", () => {
        const form = Object.fromEntries(new URLSearchParams(body));
        tokenRequests.push(form);
        assert.equal(form.code, CODE);
        response.writeHead(200, { "Content-Type": "application/json" }).end(
          JSON.stringify({
            id_token: [
              Buffer.from(JSON.stringify({ alg: "none", typ: "JWT" })).toString("base64url"),
              Buffer.from(JSON.stringify({
                "https://api.openai.com/auth": {
                  chatgpt_account_id: "android-account-canary",
                  email: "android-account@example.test",
                },
              })).toString("base64url"),
              "fixture",
            ].join("."),
            access_token: "android-access-token-canary",
            refresh_token: "android-refresh-token-canary",
            token_type: "Bearer",
            expires_in: 3600,
          }),
        );
      });
      return;
    }
    response.writeHead(404).end();
  });
  await new Promise<void>((resolve) => authorizationServer.listen(0, "0.0.0.0", resolve));
  fixturePort = (authorizationServer.address() as net.AddressInfo).port;
  // This provisions the test browser's first-run state; the app still launches
  // its production Custom Tabs adapter and follows the actual browser redirect.
  await adb("shell", "am set-debug-app --persistent com.android.chrome");
  await adb("shell", "echo 'chrome --disable-fre --no-default-browser-check' > /data/local/tmp/chrome-command-line");
});

afterEach(async () => {
  for (const occupied of occupiers.splice(0)) {
    await adb("shell", "kill", occupied.pid).catch(() => {});
    occupied.process.kill();
  }
  await adb("forward", "--remove-all");
  await device.terminateApp();
  mode = "automatic";
});

afterAll(async () => {
  await adb("shell", "am clear-debug-app");
  await new Promise<void>((resolve) => authorizationServer.close(() => resolve()));
});

test("one-shot receiver returns only an opaque app-return link and releases its socket", async () => {
  await launch();
  const local = await forward(1455);
  const response = await rawRequest(local, callbackRequest());
  assert.match(response, /^HTTP\/1.1 302 Found/);
  assert.match(response, /Cache-Control: no-store/);
  assert.match(response, /Location: crystal-lattice:\/\/auth-return\/[a-f0-9-]+\r\n/);
  assert.ok(!response.includes(CODE) && !response.includes(STATE));
  await status("completed");
  await callbackPortClosed(1455);
});

test.each([
  ["wrong host", "GET /auth/callback HTTP/1.1\r\nHost: attacker.test\r\n\r\n", 400],
  ["wrong path", "GET /wrong HTTP/1.1\r\nHost: localhost:1455\r\n\r\n", 404],
  ["non-GET", "POST /auth/callback HTTP/1.1\r\nHost: localhost:1455\r\n\r\n", 405],
  ["body", "GET /auth/callback HTTP/1.1\r\nHost: localhost:1455\r\nContent-Length: 1\r\n\r\nx", 400],
  ["duplicate host", "GET /auth/callback HTTP/1.1\r\nHost: localhost:1455\r\nHost: localhost:1455\r\n\r\n", 400],
  ["oversized headers", `GET /auth/callback HTTP/1.1\r\nHost: localhost:1455\r\nX-Large: ${"x".repeat(17 * 1024)}\r\n\r\n`, 431],
  ["partial request timeout", "GET /auth/callback HTTP/1.1\r\nHost:", 408],
])("rejects %s and cleans up", async (_name, request, code) => {
  await launch();
  const local = await forward(1455);
  const response = await rawRequest(local, String(request));
  assert.match(response, new RegExp(`^HTTP/1.1 ${code}`));
  await status("failed");
  await callbackPortClosed(1455);
});

test("supports the other provider's declared port and path", async () => {
  await launch({ ports: [53692], callbackPath: "/callback" });
  const local = await forward(53692);
  await rawRequest(
    local,
    `GET /callback?code=${CODE}&state=${STATE} HTTP/1.1\r\nHost: localhost:53692\r\n\r\n`,
  );
  await status("completed");
  await callbackPortClosed(53692);
});

async function occupy(port: number) {
  const process = spawn("adb", [
    "-s", device.id, "shell", `echo $$; exec toybox nc -4 -s 127.0.0.1 -l -p ${port}`,
  ], { stdio: ["ignore", "pipe", "ignore"] });
  const pid = await new Promise<string>((resolve) => {
    process.stdout!.once("data", (chunk) => resolve(String(chunk).trim()));
  });
  assert.match(pid, /^\d+$/);
  occupiers.push({ process, pid });
  await until(async () => {
    const sockets = await adb("shell", "cat /proc/net/tcp");
    return sockets.includes(`:${port.toString(16).toUpperCase().padStart(4, "0")} `);
  });
}

test("falls back to the second port before start", async () => {
  await occupy(1455);
  await launch();
  const local = await forward(1457);
  await rawRequest(local, callbackRequest(1457));
  await status("completed");
  await callbackPortClosed(1457);
});

test("fails before start when both accepted ports are occupied", async () => {
  await occupy(1455);
  await occupy(1457);
  await device.launchApp({
    newInstance: true,
    launchArgs: {
      detoxEnableSynchronization: "0",
      clcBrowserAuthHarness: "1",
      clcBrowserAuthScenario: "receiver_only",
    },
  });
  await status("failed");
});

test("cancel and process death close memory-only receivers; an old return cannot restore them", async () => {
  await launch();
  await element(by.id("browser-auth-native-harness-cancel")).tap();
  await status("canceled");
  await callbackPortClosed(1455);
  await launch();
  await device.terminateApp();
  await callbackPortClosed(1455);
  await device.launchApp({
    newInstance: true,
    url: "crystal-lattice://auth-return/00000000-0000-0000-0000-000000000000",
    launchArgs: { detoxEnableSynchronization: "0" },
  });
  await waitFor(element(by.id("home-tab"))).toBeVisible().withTimeout(30_000);
  await callbackPortClosed(1455);
});

test("Custom Tabs completes the localhost callback and returns to the app", async () => {
  await launch({ receiverOnly: false });
  await until(() => pendingAuthorize !== null);
  await status("completed");
  await callbackPortClosed(1455);
});

test("the receiver survives task switching and a delayed system browser session", async () => {
  mode = "manual";
  await launch({ receiverOnly: false });
  await until(() => pendingAuthorize !== null);
  await device.sendToHome();
  await adb("shell", "am start -a android.settings.SETTINGS");
  const local = await forward(1455);
  await new Promise((resolve) => setTimeout(resolve, 1500));
  await rawRequest(local, callbackRequest());
  await device.launchApp({ newInstance: false });
  await status("completed");
  await callbackPortClosed(1455);
});

test("dismissing the Custom Tab cancels and closes the receiver", async () => {
  mode = "manual";
  await launch({ receiverOnly: false });
  await until(() => pendingAuthorize !== null);
  await adb("shell", "input keyevent KEYCODE_BACK");
  await status("canceled");
  await callbackPortClosed(1455);
});

test("production session UI completes Codex login and preserves credentials after denial and activity recreation", async () => {
  let server: StartedServer | null = null;
  const workspace = await fs.mkdtemp(path.join(os.tmpdir(), "clc-android-auth-"));
  const credentialPath = path.join(workspace, "chatgpt-auth.json");
  const originalFontScale = (await adb("shell", "settings get system font_scale")).trim();
  tokenRequests = [];
  try {
    server = await startBackendServer({
      config: {
        providers: {
          openai: {
            provider: "openai_responses",
            provider_transport: "requests",
            api_key: "fixture-key",
            model: "gpt-5",
            auth_mode: "auto",
            chatgpt_credentials_path: credentialPath,
          },
        },
        plugins: [
          "path:${env:BUILTIN_PLUGINS}/chatgpt-auth-app",
          "path:${env:BUILTIN_PLUGINS}/openai_responses",
        ],
        agents: { default: { provider: "openai" } },
        application: {
          chatgpt_auth: {
            credentials_path: credentialPath,
            issuer: `http://127.0.0.1:${fixturePort}`,
            authorize_endpoint: `http://10.0.2.2:${fixturePort}/oauth/authorize`,
            token_exchange_endpoint: `http://127.0.0.1:${fixturePort}/oauth/token`,
            login_timeout_seconds: 120,
            http_timeout_seconds: 5,
          },
        },
      },
      startupTimeoutMs: 60_000,
    });
    const backend = new RestAgentBackend({
      transport: new FetchTransport({ baseUrl: server.baseUrl }),
    });
    const created = await backend.createSession({ agentId: "default" });
    await device.launchApp({
      newInstance: true,
      delete: true,
      launchArgs: { detoxEnableSynchronization: "0" },
    });
    await device.disableSynchronization();
    await waitFor(element(by.id("home-tab"))).toBeVisible().withTimeout(30_000);
    await element(by.id("connections-new-connection")).tap();
    await element(by.id("connection-method-manual")).tap();
    await element(by.id("manual-host-input")).replaceText("10.0.2.2");
    await element(by.id("manual-port-input")).replaceText(new URL(server.baseUrl).port);
    await waitFor(element(by.id("manual-connect-button"))).toBeVisible().withTimeout(10_000);
    await element(by.id("manual-connect-button")).tap();
    await waitFor(element(by.id("sessions-tab"))).toBeVisible().withTimeout(30_000);
    await element(by.id("sessions-tab")).tap();
    const sessionId = created.session.session_id;
    await waitFor(element(by.id(`session-row-${sessionId}`))).toBeVisible().withTimeout(30_000);
    await element(by.id(`session-row-${sessionId}`)).tap();
    await waitFor(element(by.id("session-actions-menu"))).toBeVisible().withTimeout(30_000);
    const appPid = (await adb("shell", "pidof", APP_ID)).trim();
    await startFromSessionMenu();
    await until(() => tokenRequests.length === 1);
    await appReturned();
    await modalStatus("Browser login completed.");
    assert.equal(tokenRequests.length, 1);
    assert.ok(pendingAuthorize);
    assert.equal(pendingAuthorize!.searchParams.get("code_challenge_method"), "S256");
    assert.equal(
      createHash("sha256").update(tokenRequests[0].code_verifier).digest("base64url"),
      pendingAuthorize!.searchParams.get("code_challenge"),
    );
    assert.match(tokenRequests[0].code_verifier, /^[A-Za-z0-9_-]+$/);
    assert.ok(["http://localhost:1455/auth/callback", "http://localhost:1457/auth/callback"]
      .includes(tokenRequests[0].redirect_uri));
    const credential = JSON.parse(await fs.readFile(credentialPath, "utf8"));
    assert.equal(credential.access_token, "android-access-token-canary");
    assert.equal((await fs.stat(credentialPath)).mode & 0o777, 0o600);
    await callbackPortClosed(1455);
    await callbackPortClosed(1457);
    const frontendFiles = await adb(
      "shell", `cd /data/user/0/${APP_ID} && for storeDir in files shared_prefs databases; do if test -d "$storeDir"; then find "$storeDir" -type f; fi; done`,
    );
    assert.ok(!frontendFiles.includes("chatgpt-auth"));
    const persisted = await adb(
      "shell", `cd /data/user/0/${APP_ID} && for storeDir in files shared_prefs databases; do if test -d "$storeDir"; then find "$storeDir" -type f -exec cat {} \\;; fi; done`,
    );
    const nativeLogs = await adb("logcat", "-d", "--pid", appPid);
    const activityState = await adb("shell", "dumpsys activity activities");
    const completedUi = await nativeUi();
    for (const secret of [
      CODE,
      pendingAuthorize!.searchParams.get("state")!,
      "android-access-token-canary",
      "android-refresh-token-canary",
      "android-account-canary",
      "android-account@example.test",
    ]) {
      assert.ok(!persisted.includes(secret), "OAuth secrets must not persist on the frontend");
      assert.ok(!nativeLogs.includes(secret), "OAuth secrets must not enter app logs");
      assert.ok(!activityState.includes(secret), "Completed activities must not retain OAuth secrets");
      assert.ok(!completedUi.includes(secret), "OAuth secrets must not enter the native accessibility tree");
    }

    await closeAuthModal();
    mode = "denied";
    pendingAuthorize = null;
    await startFromSessionMenu();
    await until(() => pendingAuthorize !== null);
    await appReturned();
    await modalStatus("Browser login could not be completed. Use device code or try again.");
    assert.equal(tokenRequests.length, 1, "Denial must not exchange a code");
    assert.deepEqual(JSON.parse(await fs.readFile(credentialPath, "utf8")), credential);
    await callbackPortClosed(1455);
    await callbackPortClosed(1457);

    await closeAuthModal();
    mode = "manual";
    pendingAuthorize = null;
    await startFromSessionMenu();
    await until(() => pendingAuthorize !== null);
    // fontScale is not in MainActivity.configChanges, so Android recreates
    // the real Activity on return without killing the application process.
    await adb("shell", "settings put system font_scale 1.15");
    await device.launchApp({ newInstance: false });
    await waitFor(element(by.id("home-tab"))).toBeVisible().withTimeout(30_000);
    await until(async () => {
      try {
        await callbackPortClosed(1455);
        await callbackPortClosed(1457);
        return true;
      } catch {
        return false;
      }
    });
    assert.equal((await adb("shell", "pidof", APP_ID)).trim(), appPid);
    assert.equal(tokenRequests.length, 1, "Activity recreation must not resume a lost callback");
    assert.deepEqual(JSON.parse(await fs.readFile(credentialPath, "utf8")), credential);
  } finally {
    if (originalFontScale === "null") {
      await adb("shell", "settings delete system font_scale");
    } else {
      await adb("shell", "settings put system font_scale", originalFontScale);
    }
    await server?.stop();
    await fs.rm(workspace, { recursive: true, force: true });
  }
}, 240_000);