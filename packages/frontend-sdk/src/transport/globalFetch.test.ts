import { afterEach, beforeEach, expect, it } from "vitest";

import { CloudTransport } from "./cloudTransport";
import { FetchTransport } from "./fetchTransport";
import { globalFetch } from "./globalFetch";
import { HttpBridgeTransport } from "./httpBridgeTransport";

const NATIVE_FETCH = globalThis.fetch;

let receivers: unknown[] = [];

/**
 * A `fetch` with a browser's receiver rule: it runs only on the global
 * object, and throws "Illegal invocation" for any other receiver.
 */
function installBrowserLikeFetch(): void {
  receivers = [];
  const browserLikeFetch = function (this: unknown): Promise<Response> {
    receivers.push(this);
    if (this !== globalThis) {
      throw new TypeError(
        "Failed to execute 'fetch' on 'Window': Illegal invocation",
      );
    }
    return Promise.resolve(
      new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "content-type": "application/json" },
      }),
    );
  };
  globalThis.fetch = browserLikeFetch as unknown as typeof fetch;
}

beforeEach(() => {
  installBrowserLikeFetch();
});

afterEach(() => {
  globalThis.fetch = NATIVE_FETCH;
});

it("globalFetch calls the global fetch on the global object, whoever calls it", async () => {
  const stored = globalFetch;
  await stored.call({ someOther: "object" }, "http://127.0.0.1:1/agents");

  expect(receivers).toEqual([globalThis]);
});

it("FetchTransport runs in a browser with its default fetch", async () => {
  const transport = new FetchTransport({ baseUrl: "http://127.0.0.1:1" });

  const result = await transport.request({ method: "GET", path: "/agents" });

  expect(result).toEqual({ status: 200, data: { ok: true } });
  expect(receivers).toEqual([globalThis]);
});

it("CloudTransport runs in a browser with its default fetch", async () => {
  const transport = new CloudTransport({
    orchestratorUrl: "http://127.0.0.1:1",
    connectionId: "connection-1",
    token: "token",
  });

  const result = await transport.request({ method: "GET", path: "/api/hello" });

  expect(result).toEqual({ status: 200, data: { ok: true } });
  expect(receivers).toEqual([globalThis]);
});

it("HttpBridgeTransport runs in a browser with its default fetch", async () => {
  const transport = new HttpBridgeTransport({
    bridgeUrl: "https://bridge.test",
    serverId: "server-1",
    pairingToken: "pairing-token",
  });

  const result = await transport.request({ method: "GET", path: "/api/hello" });

  expect(result).toEqual({ status: 200, data: { ok: true } });
  expect(receivers.length).toBeGreaterThan(0);
  expect(receivers.every((receiver) => receiver === globalThis)).toBe(true);
});

it("an injected fetch still replaces the default", async () => {
  const fetchImpl = (() =>
    Promise.resolve(
      new Response(JSON.stringify({ injected: true }), {
        status: 200,
        headers: { "content-type": "application/json" },
      }),
    )) as unknown as typeof fetch;

  const transport = new FetchTransport({
    baseUrl: "http://127.0.0.1:1",
    fetchImpl,
  });

  const result = await transport.request({ method: "GET", path: "/agents" });

  expect(result).toEqual({ status: 200, data: { injected: true } });
  expect(receivers).toEqual([]);
});
