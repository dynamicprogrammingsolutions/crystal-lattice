import { describe, expect, it, vi } from "vitest";

import {
  createMemoryCredentialStore,
  type BridgeRedirectHandler,
} from "./bridgeLogin";
import { createHostBridgeService } from "./hostBridgeAccount";

const ISSUER = "https://issuer.test/application/o/crystal-bridge/";
const ORIGIN = "https://issuer.test";
const BRIDGE = "https://bridge.test";
const RETURN = "http://localhost:1455/auth/callback";
const SCOPES = ["openid", "profile", "email", "offline_access"];

function token(payload: Record<string, unknown>): string {
  const part = (value: string) => Buffer.from(value).toString("base64url");
  return `${part(JSON.stringify({ alg: "RS256" }))}.${part(JSON.stringify(payload))}.signature`;
}

const CLAIMS = {
  iss: ISSUER,
  sub: "user-1",
  aud: "crystal-bridge-public",
  scope: SCOPES.join(" "),
  preferred_username: "local",
};

/** A bridge and its provider, as a host's `fetch` reaches them. */
function bridgeAndProvider() {
  const calls: Array<{ url: string; headers: Record<string, string> }> = [];
  const json = (body: unknown, status = 200) =>
    new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  const fetchImpl: typeof fetch = async (input, init) => {
    const url = new URL(String(input));
    const headers = Object.fromEntries(
      Object.entries(
        (init?.headers as Record<string, string> | undefined) ?? {},
      ),
    );
    calls.push({ url: url.href, headers });
    if (url.href === `${BRIDGE}/bridge/v1/capabilities`) {
      return json({
        protocol_version: 1,
        authentication: { version: 1, path: "/bridge/v1/authentication" },
      });
    }
    if (url.href === `${BRIDGE}/bridge/v1/authentication`) {
      return json({
        version: 1,
        authentication: {
          mode: "oidc",
          provider: "oidc",
          issuer: ISSUER,
          client_id: "crystal-bridge-public",
          audience: "crystal-bridge-public",
          scopes: SCOPES,
          flows: { authorization_code_pkce: true, device_authorization: false },
        },
        pairing: { mode: "disabled" },
      });
    }
    if (url.href === `${BRIDGE}/bridge/v1/servers`) {
      return json({
        servers: [
          {
            server_id: "server-1",
            display_name: "Office Mac",
            computer_name: "office",
          },
        ],
      });
    }
    if (url.href === `${BRIDGE}/bridge/v1/servers/authorize`) {
      return json({
        server_id: "server-1",
        pairing_token: "account-bound-token",
      });
    }
    if (url.href === `${BRIDGE}/bridge/v1/proxy/api/hello`) {
      return json({ message: "hello" });
    }
    if (url.pathname.endsWith("/.well-known/openid-configuration")) {
      return json({
        issuer: ISSUER,
        authorization_endpoint: `${ORIGIN}/application/o/authorize/`,
        token_endpoint: `${ORIGIN}/application/o/token/`,
        userinfo_endpoint: `${ORIGIN}/application/o/userinfo/`,
      });
    }
    if (url.href === `${ORIGIN}/api/v3/core/brands/current/`) {
      return json({ flow_user_switch: "crystal-account-switch" });
    }
    if (url.pathname === "/application/o/token/") {
      return json({
        access_token: token(CLAIMS),
        refresh_token: "refresh-1",
        expires_in: 600,
        scope: SCOPES.join(" "),
      });
    }
    if (url.pathname === "/application/o/userinfo/") {
      return json({
        sub: "user-1",
        name: "Local User",
        preferred_username: "local",
      });
    }
    throw new Error(`Unexpected call ${url.href}`);
  };
  return { fetchImpl, calls };
}

/** A host of the service: the store, the opener, and the receiver under the test's hand. */
function host(options: { loginTimeoutMs?: number } = {}) {
  const remote = bridgeAndProvider();
  const credentials = createMemoryCredentialStore();
  const opened: string[] = [];
  let receiver: { resolve(address: string): void } | null = null;
  const redirect: BridgeRedirectHandler = {
    async open(url) {
      opened.push(url);
    },
    // As a receiver does: it stops waiting when the core gives the sign-in up.
    waitForCallback: (_redirectUri, signal) =>
      new Promise<string>((resolve, reject) => {
        receiver = { resolve };
        signal.addEventListener("abort", () => reject(new Error("aborted")));
      }),
  };
  const service = createHostBridgeService({
    bridgeUrl: BRIDGE,
    clientId: "installation-1",
    returnAddress: RETURN,
    credentials,
    redirect,
    fetchImpl: remote.fetchImpl,
    loginTimeoutMs: options.loginTimeoutMs,
  });
  return { service, credentials, remote, opened, receiver: () => receiver };
}

/**
 * The state a sign-in page asked the provider for. The core opens the
 * provider's account chooser first, which carries the authorization address
 * and its state in its own `next` parameter.
 */
function stateOf(url: string): string {
  const page = new URL(url);
  const direct = page.searchParams.get("state");
  if (direct !== null) {
    return direct;
  }
  const next = page.searchParams.get("next");
  return next === null
    ? ""
    : (new URL(next, page.origin).searchParams.get("state") ?? "");
}

/** Signs in as the receiver would let it finish: the return carries the page's own state. */
async function signInThrough(world: ReturnType<typeof host>): Promise<void> {
  const signingIn = world.service.account.signIn();
  await vi.waitFor(() => expect(world.opened).toHaveLength(1));
  world
    .receiver()
    ?.resolve(`${RETURN}?code=the-code&state=${stateOf(world.opened[0])}`);
  expect(await signingIn).toBe(true);
}

describe("the account of a bridge on the side that performs the requests", () => {
  it("a sign-in waits: the sign-in page opens, the return is received, and the servers are read", async () => {
    const world = host();
    let settled = false;
    const signingIn = world.service.account.signIn().then((result) => {
      settled = true;
      return result;
    });
    await vi.waitFor(() => expect(world.opened).toHaveLength(1));
    expect(settled).toBe(false);
    // No check has run yet: the status is still unknown, and the sign-in is under way.
    expect(world.service.account.getState()).toMatchObject({ busy: true });
    // The chooser's address carries the authorization address, and in it the
    // return address, encoded twice.
    expect(world.opened[0]).toContain(
      encodeURIComponent(encodeURIComponent(RETURN)),
    );

    world
      .receiver()
      ?.resolve(`${RETURN}?code=the-code&state=${stateOf(world.opened[0])}`);
    expect(await signingIn).toBe(true);
    expect(world.service.account.getState()).toMatchObject({
      status: "signed_in",
      name: "Local User",
      busy: false,
      servers: [{ server_id: "server-1" }],
    });
    // The credential is in the host's store.
    expect(
      await world.credentials.read(`${ISSUER}|crystal-bridge-public`),
    ).toMatchObject({
      refreshToken: "refresh-1",
    });
  });

  it("a return that never comes ends with the limit's words", async () => {
    const world = host({ loginTimeoutMs: 20 });
    expect(await world.service.account.signIn()).toBe(false);
    expect(world.service.account.getState()).toMatchObject({
      busy: false,
      error: "The sign-in took too long. Start it again.",
    });
  });

  it("a page reaches nothing until the account lets it; then its requests carry what the bridge needs", async () => {
    const world = host();
    const page = world.service.openPage();
    await expect(
      page.requests.request({ method: "GET", path: "/api/hello" }),
    ).rejects.toThrow("This page reaches no server through the bridge.");

    await signInThrough(world);
    const authorization = await world.service.account.authorize("server-1");
    expect(authorization).toMatchObject({
      serverId: "server-1",
      pairingToken: "account-bound-token",
    });
    page.accept(authorization as NonNullable<typeof authorization>);

    const before = world.remote.calls.length;
    expect(
      await page.requests.request<{ message: string }>({
        method: "GET",
        path: "/api/hello",
      }),
    ).toEqual({ status: 200, data: { message: "hello" } });
    const proxy = world.remote.calls
      .slice(before)
      .find((call) => call.url.endsWith("/bridge/v1/proxy/api/hello"));
    expect(proxy?.headers["X-Crystal-Bridge-Token"]).toBe(
      "account-bound-token",
    );
    expect(proxy?.headers["X-Crystal-Bridge-Access-Token"]).toBeTruthy();
    page.dispose();
  });

  it("each page has its own requests, and a sign-out ends them all", async () => {
    const world = host();
    const first = world.service.openPage();
    const second = world.service.openPage();
    await signInThrough(world);
    const authorization = await world.service.account.authorize("server-1");
    first.accept(authorization as NonNullable<typeof authorization>);
    await expect(
      second.requests.request({ method: "GET", path: "/api/hello" }),
    ).rejects.toThrow("This page reaches no server through the bridge.");

    await world.service.account.signOut();
    await expect(
      first.requests.request({ method: "GET", path: "/api/hello" }),
    ).rejects.toThrow("This page reaches no server through the bridge.");
    expect(world.service.account.getState()).toMatchObject({
      status: "signed_out",
      servers: [],
    });
    first.dispose();
    second.dispose();
  });

  it("names the bridge's address for HTTP, which is the address its transport is named by", () => {
    expect(host().service.httpBaseUrl).toBe("https://bridge.test");
  });
});
