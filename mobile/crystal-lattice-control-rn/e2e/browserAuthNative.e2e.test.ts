/// <reference types="detox" />

import http from "node:http";
import net from "node:net";
import assert from "node:assert/strict";
import * as detox from "detox";

const detoxExpect = detox.expect;
let server: http.Server;
let authorizationURL: string;

beforeAll(async () => {
  server = http.createServer((request, response) => {
    const requestURL = new URL(request.url ?? "/", authorizationURL);
    if (requestURL.pathname !== "/authorize") {
      response.writeHead(404).end();
      return;
    }
    const redirectValue = requestURL.searchParams.get("redirect_uri");
    if (!redirectValue) {
      response.writeHead(400).end();
      return;
    }
    const redirect = new URL(redirectValue);
    redirect.searchParams.set("code", "simulator-code-canary");
    redirect.searchParams.set("state", "simulator-state-canary");
    response.writeHead(302, {
      Location: redirect.toString(),
      "Cache-Control": "no-store",
    });
    response.end();
  });
  await new Promise<void>((resolve) => {
    server.listen(0, "127.0.0.1", resolve);
  });
  const address = server.address();
  if (!address || typeof address === "string") {
    throw new Error("Browser-auth fixture failed to bind");
  }
  authorizationURL = `http://127.0.0.1:${address.port}/authorize`;
});

afterAll(async () => {
  await new Promise<void>((resolve, reject) => {
    server.close((error) => (error ? reject(error) : resolve()));
  });
});

async function launchReceiverHarness(
  interruptListenerOnBackground = false,
  receiver?: { ports: number[]; path: string }
): Promise<void> {
  await device.launchApp({
    newInstance: true,
    launchArgs: {
      clcBrowserAuthHarness: "1",
      clcBrowserAuthScenario: "receiver_only",
      ...(receiver
        ? {
            clcBrowserAuthPorts: receiver.ports.join(","),
            clcBrowserAuthPath: receiver.path,
          }
        : {}),
      ...(interruptListenerOnBackground
        ? { clcBrowserAuthInterruptListenerOnBackground: "1" }
        : {}),
    },
  });
  await waitFor(element(by.id("browser-auth-native-harness-status")))
    .toHaveText("waiting")
    .withTimeout(30_000);
}

test("receiver accepts a provider-declared unprivileged port and path", async () => {
  await launchReceiverHarness(false, {
    ports: [53692],
    path: "/callback",
  });
  const { response } = await sendRawRequest(
    53692,
    [
      "GET /callback?code=anthropic-code&state=anthropic-state HTTP/1.1",
      "Host: localhost:53692",
      "Connection: close",
      "",
      "",
    ].join("\r\n")
  );

  await waitFor(element(by.id("browser-auth-native-harness-status")))
    .toHaveText("completed")
    .withTimeout(30_000);
  assert.ok((await response).includes("HTTP/1.1 200 OK"));
  await expectConnectionRefused(53692);
});

function sendRawRequest(
  port: number,
  request: string,
  endRequest = true
): Promise<{ socket: net.Socket; response: Promise<string> }> {
  return new Promise((resolve, reject) => {
    const socket = net.createConnection({ host: "127.0.0.1", port }, () => {
      let response = "";
      socket.setEncoding("utf8");
      socket.on("data", (chunk) => {
        response += chunk;
      });
      const responsePromise = new Promise<string>((responseResolve) => {
        socket.on("close", () => responseResolve(response));
      });
      socket.write(request);
      if (endRequest) {
        socket.end();
      }
      resolve({ socket, response: responsePromise });
    });
    socket.once("error", reject);
  });
}

function expectConnectionRefused(port: number): Promise<void> {
  return new Promise((resolve, reject) => {
    const socket = net.createConnection({ host: "127.0.0.1", port });
    socket.once("connect", () => {
      socket.destroy();
      reject(new Error(`Expected callback port ${port} to be closed`));
    });
    socket.once("error", () => resolve());
  });
}

async function sendRawRequestWithRetry(
  port: number,
  request: string
): Promise<{ socket: net.Socket; response: Promise<string> }> {
  let lastError: unknown;
  for (let attempt = 0; attempt < 40; attempt += 1) {
    try {
      return await sendRawRequest(port, request);
    } catch (error) {
      lastError = error;
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
  }
  throw lastError ?? new Error(`Callback port ${port} did not recover`);
}

async function occupyPortWhenAvailable(port: number): Promise<net.Server> {
  let lastError: unknown;
  for (let attempt = 0; attempt < 40; attempt += 1) {
    const server = net.createServer();
    try {
      await new Promise<void>((resolve, reject) => {
        server.once("error", reject);
        server.listen(port, "127.0.0.1", resolve);
      });
      return server;
    } catch (error) {
      lastError = error;
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
  }
  throw (
    lastError ?? new Error(`Callback port ${port} did not become available`)
  );
}

test("receiver returns a fixed no-store response and closes after one callback", async () => {
  await launchReceiverHarness();
  const codeCanary = "raw-socket-code-canary";
  const stateCanary = "raw-socket-state-canary";
  const { response } = await sendRawRequest(
    1455,
    [
      `GET /auth/callback?code=${codeCanary}&state=${stateCanary} HTTP/1.1`,
      "Host: localhost:1455",
      "Connection: close",
      "",
      "",
    ].join("\r\n")
  );

  await waitFor(element(by.id("browser-auth-native-harness-status")))
    .toHaveText("completed")
    .withTimeout(30_000);
  const responseText = await response;
  assert.ok(responseText.includes("HTTP/1.1 200 OK"));
  assert.ok(responseText.includes("Cache-Control: no-store"));
  assert.ok(!responseText.includes(codeCanary));
  assert.ok(!responseText.includes(stateCanary));
  await expectConnectionRefused(1455);
});

test("receiver falls back to 1457 when 1455 is occupied", async () => {
  const occupied = net.createServer();
  await new Promise<void>((resolve) => {
    occupied.listen(1455, "127.0.0.1", resolve);
  });
  try {
    await launchReceiverHarness();
    const { response } = await sendRawRequest(
      1457,
      [
        "GET /auth/callback?code=fallback-code&state=fallback-state HTTP/1.1",
        "Host: 127.0.0.1:1457",
        "Connection: close",
        "",
        "",
      ].join("\r\n")
    );
    await waitFor(element(by.id("browser-auth-native-harness-status")))
      .toHaveText("completed")
      .withTimeout(30_000);
    assert.ok((await response).includes("HTTP/1.1 200 OK"));
  } finally {
    await new Promise<void>((resolve, reject) => {
      occupied.close((error) => (error ? reject(error) : resolve()));
    });
  }
});

test("receiver rejects an unapproved Host and closes the flow", async () => {
  await launchReceiverHarness();
  const { response } = await sendRawRequest(
    1455,
    [
      "GET /auth/callback?code=host-code&state=host-state HTTP/1.1",
      "Host: attacker.example",
      "Connection: close",
      "",
      "",
    ].join("\r\n")
  );

  await waitFor(element(by.id("browser-auth-native-harness-status")))
    .toHaveText("failed")
    .withTimeout(30_000);
  assert.ok((await response).includes("HTTP/1.1 400 Bad Request"));
  await expectConnectionRefused(1455);
});

test("receiver rejects non-GET callback requests", async () => {
  await launchReceiverHarness();
  const { response } = await sendRawRequest(
    1455,
    [
      "POST /auth/callback HTTP/1.1",
      "Host: localhost:1455",
      "Content-Length: 0",
      "Connection: close",
      "",
      "",
    ].join("\r\n")
  );

  await waitFor(element(by.id("browser-auth-native-harness-status")))
    .toHaveText("failed")
    .withTimeout(30_000);
  assert.ok((await response).includes("HTTP/1.1 405 Method Not Allowed"));
  await expectConnectionRefused(1455);
});

test("receiver rebinds the original port and accepts a callback after foreground", async () => {
  await launchReceiverHarness(true);
  await device.sendToHome();
  const availabilityProbe = await occupyPortWhenAvailable(1455);
  await new Promise<void>((resolve, reject) => {
    availabilityProbe.close((error) => (error ? reject(error) : resolve()));
  });

  const codeCanary = "foreground-recovery-code-canary";
  const callbackRequest = [
    `GET /auth/callback?code=${codeCanary}&state=foreground-state HTTP/1.1`,
    "Host: localhost:1455",
    "Connection: close",
    "",
    "",
  ].join("\r\n");
  await assert.rejects(sendRawRequest(1455, callbackRequest));

  await device.launchApp({ newInstance: false });
  const { response } = await sendRawRequestWithRetry(1455, callbackRequest);
  await waitFor(element(by.id("browser-auth-native-harness-status")))
    .toHaveText("completed")
    .withTimeout(30_000);
  const responseText = await response;
  assert.ok(responseText.includes("HTTP/1.1 200 OK"));
  assert.ok(!responseText.includes(codeCanary));
  await expectConnectionRefused(1455);
});

test("receiver fails instead of changing ports when its original port cannot rebind", async () => {
  await launchReceiverHarness(true);
  await device.sendToHome();
  const occupied = await occupyPortWhenAvailable(1455);
  try {
    await device.launchApp({ newInstance: false });
    await waitFor(element(by.id("browser-auth-native-harness-status")))
      .toHaveText("failed")
      .withTimeout(30_000);
    await expectConnectionRefused(1457);
  } finally {
    await new Promise<void>((resolve, reject) => {
      occupied.close((error) => (error ? reject(error) : resolve()));
    });
  }
});

test("receiver bounds request headers and accepted-connection time", async () => {
  await launchReceiverHarness();
  const oversized = await sendRawRequest(
    1455,
    [
      "GET /auth/callback HTTP/1.1",
      "Host: localhost:1455",
      `X-Oversized: ${"a".repeat(17 * 1024)}`,
      "",
      "",
    ].join("\r\n")
  );
  await waitFor(element(by.id("browser-auth-native-harness-status")))
    .toHaveText("failed")
    .withTimeout(30_000);
  assert.ok(
    (await oversized.response).includes(
      "HTTP/1.1 431 Request Header Fields Too Large"
    )
  );

  await launchReceiverHarness();
  const partial = await sendRawRequest(
    1455,
    "GET /auth/callback HTTP/1.1\r\nHost: localhost:1455\r\n",
    false
  );
  await waitFor(element(by.id("browser-auth-native-harness-status")))
    .toHaveText("failed")
    .withTimeout(15_000);
  assert.ok((await partial.response).includes("HTTP/1.1 408 Request Timeout"));
});

test("ASWebAuthenticationSession completes through the real localhost module", async () => {
  await device.launchApp({
    newInstance: true,
    launchArgs: {
      clcBrowserAuthHarness: "1",
      clcBrowserAuthAuthorizeUrl: authorizationURL,
      clcBrowserAuthScenario: "present_on_tap",
      detoxEnableSynchronization: "0",
    },
  });
  await device.disableSynchronization();
  await waitFor(element(by.id("browser-auth-native-harness-start")))
    .toBeVisible()
    .withTimeout(30_000);
  await element(by.id("browser-auth-native-harness-start")).tap();

  await new Promise((resolve) => setTimeout(resolve, 2_000));
  for (const label of ["Continue", "Open"]) {
    try {
      await system.element(by.system.label(label)).tap();
    } catch {}
  }

  await waitFor(element(by.id("browser-auth-native-harness-status")))
    .toHaveText("completed")
    .withTimeout(30_000);
  await detoxExpect(
    element(by.id("browser-auth-native-harness-status"))
  ).toHaveText("completed");
  await detoxExpect(element(by.text("simulator-code-canary"))).not.toExist();
  await detoxExpect(element(by.text("simulator-state-canary"))).not.toExist();
});
