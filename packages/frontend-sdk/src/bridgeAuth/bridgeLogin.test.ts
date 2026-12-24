import { describe, expect, it, vi } from "vitest";

import {
  ATTEMPT_LIFETIME_MS,
  BridgeLoginManager,
  bridgeLoginProfile,
  checkedProviderEndpoint,
  checkedReturnAddress,
  createMemoryAttemptStore,
  createMemoryCredentialStore,
  noRedirect,
} from "./bridgeLogin";
import type {
  BridgeCredentialStore,
  BridgeLoginAttemptStore,
  BridgeLoginRequest,
  BridgeRedirectHandler,
} from "./bridgeLogin";
import {
  bridgeTokenClaims,
  isLoopbackHost,
  loginProfileId,
  tokenMatchesBridgeProfile,
} from "./bridgeLoginProfile";
import type { BridgeLoginProfile } from "./bridgeLoginProfile";
import type { BridgeAuthenticationDescriptor } from "../transport/bridgeConnectionTransport";

const ISSUER = "https://issuer.test/application/o/crystal-bridge/";
const ORIGIN = "https://issuer.test";
const BRIDGE = "https://bridge.test";
const RETURN = "https://app.test/sign-in/callback";
const SCOPES = ["openid", "profile", "email", "offline_access"];
const PROFILE: BridgeLoginProfile = {
  issuer: ISSUER,
  clientId: "crystal-bridge-public",
  scopes: SCOPES,
  audience: "crystal-bridge-public",
};
const START = 1_700_000_000_000;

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

const issuedToken = token(CLAIMS);

interface ProviderScript {
  /** The issuer the provider's document names, when not the profile's. */
  issuer?: string;
  /** The provider has no account-switch flow. */
  noSwitchFlow?: boolean;
  /** The exchange answers with this status. */
  exchangeStatus?: number;
  /** The settings document answers with this status. */
  discoveryStatus?: number;
  /** The refresh answers with `invalid_grant`. */
  rejectRefresh?: boolean;
  /** Refresh calls do not reach the provider. */
  unreachableRefresh?: boolean;
  /** No call reaches anything. */
  unreachable?: boolean;
  /** The audience the issued token names, when not the profile's. */
  audience?: string;
}

interface Provider {
  fetchImpl: typeof fetch;
  calls: Array<{ url: string; body: URLSearchParams | null }>;
  codes: string[];
}

/** A bridge and its provider, as the manager sees them. */
function provider(script: ProviderScript = {}): Provider {
  const calls: Provider["calls"] = [];
  const codes: string[] = [];
  const issuer = script.issuer ?? ISSUER;
  const descriptor: BridgeAuthenticationDescriptor = {
    version: 1,
    authentication: {
      mode: "oidc",
      provider: "oidc",
      issuer,
      client_id: PROFILE.clientId,
      audience: script.audience ?? (PROFILE.audience as string),
      scopes: SCOPES,
      flows: { authorization_code_pkce: true, device_authorization: false },
    },
    pairing: { mode: "disabled" },
  };
  const json = (body: unknown, status = 200) =>
    new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  const fetchImpl: typeof fetch = async (input, init) => {
    const url = new URL(String(input));
    const body =
      typeof init?.body === "string" ? new URLSearchParams(init.body) : null;
    calls.push({ url: url.href, body });
    if (script.unreachable) throw new TypeError("network");
    if (url.href === `${BRIDGE}/bridge/v1/capabilities`) {
      return json({
        protocol_version: 1,
        authentication: { version: 1, path: "/bridge/v1/authentication" },
      });
    }
    if (url.href === `${BRIDGE}/bridge/v1/authentication`)
      return json(descriptor);
    if (url.pathname.endsWith("/.well-known/openid-configuration")) {
      if (script.discoveryStatus) return json({}, script.discoveryStatus);
      return json({
        issuer,
        authorization_endpoint: `${ORIGIN}/application/o/authorize/`,
        token_endpoint: `${ORIGIN}/application/o/token/`,
        userinfo_endpoint: `${ORIGIN}/application/o/userinfo/`,
      });
    }
    if (url.href === `${ORIGIN}/api/v3/core/brands/current/`) {
      return script.noSwitchFlow
        ? new Response("", { status: 404 })
        : json({ flow_user_switch: "crystal-account-switch" });
    }
    if (url.pathname === "/application/o/token/") {
      const issued = token({ ...CLAIMS, aud: script.audience ?? CLAIMS.aud });
      if (body?.get("grant_type") === "authorization_code") {
        codes.push(body.get("code") ?? "");
        if (script.exchangeStatus)
          return json({ error: "invalid_grant" }, script.exchangeStatus);
        return json({
          access_token: issued,
          refresh_token: "refresh-1",
          expires_in: 600,
          scope: SCOPES.join(" "),
        });
      }
      if (script.unreachableRefresh) throw new TypeError("network");
      if (script.rejectRefresh) return json({ error: "invalid_grant" }, 400);
      return json({
        access_token: issued,
        refresh_token: "refresh-2",
        expires_in: 600,
      });
    }
    if (url.pathname === "/application/o/userinfo/") {
      return json({
        sub: "user-1",
        name: "Local User",
        preferred_username: "local",
      });
    }
    return new Response("not found", { status: 404 });
  };
  return { fetchImpl, calls, codes };
}

function harness(script: ProviderScript = {}) {
  const remote = provider(script);
  let clock = START;
  let pkceCalls = 0;
  const manager = new BridgeLoginManager({
    fetchImpl: remote.fetchImpl,
    now: () => clock,
    pkce: async () => {
      pkceCalls += 1;
      return {
        verifier: "v".repeat(43),
        challenge: "c".repeat(43),
        state: `state-${pkceCalls}`,
      };
    },
    credentials: createMemoryCredentialStore(),
    attempts: createMemoryAttemptStore(),
  });
  return {
    manager,
    remote,
    advance: (ms: number) => {
      clock += ms;
    },
  };
}

const CODE = `${RETURN}?code=the-code&state=state-1`;
/** A manager that waits for the return, on the same provider. */
function waiting(world: ReturnType<typeof harness>) {
  const opened: string[] = [];
  let give: ((address: string) => void) | undefined;
  const redirect: BridgeRedirectHandler = {
    async open(url) {
      opened.push(url);
    },
    waitForCallback: (_redirectUri, signal) =>
      new Promise<string>((resolve, reject) => {
        give = resolve;
        signal.addEventListener("abort", () => reject(new Error("aborted")));
      }),
  };
  const manager = new BridgeLoginManager({
    fetchImpl: world.remote.fetchImpl,
    pkce: async () => ({
      verifier: "v".repeat(43),
      challenge: "c",
      state: "state-1",
    }),
    redirect,
  });
  return { manager, opened, returnWith: (address: string) => give?.(address) };
}

async function signedIn(script: ProviderScript = {}) {
  const world = harness(script);
  await world.manager.beginLogin(PROFILE, { redirectUri: RETURN });
  const accessToken = await world.manager.completeLogin(PROFILE, CODE);
  return { ...world, accessToken };
}

function storeOf(manager: BridgeLoginManager): BridgeCredentialStore {
  return (manager as unknown as { credentials: BridgeCredentialStore })
    .credentials;
}

function attemptsOf(manager: BridgeLoginManager): BridgeLoginAttemptStore {
  return (manager as unknown as { attempts: BridgeLoginAttemptStore }).attempts;
}

describe("the profile of a bridge", () => {
  it("is the issuer, the client, the scopes, and the audience it advertises, asked for once", async () => {
    const world = harness();
    expect(await world.manager.bridgeProfile(BRIDGE)).toEqual(PROFILE);
    const before = world.remote.calls.length;
    await world.manager.bridgeProfile(BRIDGE);
    expect(world.remote.calls.length).toBe(before);
  });

  it("is refused when the bridge signs in with no provider, or without PKCE", () => {
    const base = { version: 1, pairing: { mode: "disabled" as const } };
    const oidc = (flows: {
      authorization_code_pkce: boolean;
      device_authorization: boolean;
    }) =>
      bridgeLoginProfile({
        ...base,
        authentication: {
          mode: "oidc",
          provider: "oidc",
          issuer: ISSUER,
          client_id: "c",
          audience: "a",
          scopes: SCOPES,
          flows,
        },
      });
    expect(() =>
      bridgeLoginProfile({
        ...base,
        authentication: { mode: "local_open" },
      } as BridgeAuthenticationDescriptor),
    ).toThrow("bridge_auth_oidc_not_enabled");
    expect(() =>
      oidc({ authorization_code_pkce: false, device_authorization: true }),
    ).toThrow("bridge_auth_pkce_unavailable");
  });
});

describe("the addresses the manager accepts", () => {
  it("takes https everywhere, and plain http on loopback only", () => {
    expect(
      checkedProviderEndpoint(`${ORIGIN}/application/o/token/`).protocol,
    ).toBe("https:");
    for (const host of ["localhost", "127.0.0.1", "[::1]", "app.localhost"]) {
      expect(isLoopbackHost(host)).toBe(true);
      expect(
        checkedProviderEndpoint(`http://${host}:9000/token`).protocol,
      ).toBe("http:");
    }
    expect(isLoopbackHost("issuer.test")).toBe(false);
    expect(() =>
      checkedProviderEndpoint("http://issuer.test/application/o/token/"),
    ).toThrow("bridge_auth_invalid_endpoint");
    expect(() =>
      checkedProviderEndpoint("https://user:pass@issuer.test/"),
    ).toThrow("bridge_auth_invalid_endpoint");
    expect(() =>
      checkedProviderEndpoint("https://issuer.test/#fragment"),
    ).toThrow("bridge_auth_invalid_endpoint");
    expect(() => checkedProviderEndpoint(42)).toThrow(
      "bridge_auth_invalid_endpoint",
    );
  });

  it("takes an application scheme, https, and plain http on loopback as the return address", () => {
    expect(checkedReturnAddress("crystal-lattice://bridge-auth/callback")).toBe(
      "crystal-lattice://bridge-auth/callback",
    );
    expect(checkedReturnAddress("vscode://publisher.extension/callback")).toBe(
      "vscode://publisher.extension/callback",
    );
    expect(checkedReturnAddress("http://localhost:5173/sign-in/callback")).toBe(
      "http://localhost:5173/sign-in/callback",
    );
    expect(() =>
      checkedReturnAddress("http://app.test/sign-in/callback"),
    ).toThrow("bridge_auth_invalid_return_address");
    expect(() => checkedReturnAddress("https://app.test/callback#x")).toThrow(
      "bridge_auth_invalid_return_address",
    );
  });
});

describe("beginLogin", () => {
  it("builds the request and keeps what the return is checked against", async () => {
    const world = harness();
    const request: BridgeLoginRequest = await world.manager.beginLogin(
      PROFILE,
      {
        redirectUri: RETURN,
      },
    );
    // Nobody signed in before: the provider's account-switch entry.
    const entry = new URL(request.authorizationUrl);
    expect(entry.origin + entry.pathname).toBe(
      `${ORIGIN}/if/flow/crystal-account-switch/`,
    );
    const authorization = new URL(entry.searchParams.get("next") ?? "", ORIGIN);
    expect(authorization.origin + authorization.pathname).toBe(
      `${ORIGIN}/application/o/authorize/`,
    );
    expect(Object.fromEntries(authorization.searchParams)).toEqual({
      client_id: PROFILE.clientId,
      scope: SCOPES.join(" "),
      response_type: "code",
      state: "state-1",
      code_challenge: "c".repeat(43),
      code_challenge_method: "S256",
      redirect_uri: RETURN,
    });
    expect(request).toMatchObject({ redirectUri: RETURN, state: "state-1" });
    expect(
      await attemptsOf(world.manager).read(loginProfileId(PROFILE)),
    ).toMatchObject({
      verifier: "v".repeat(43),
      state: "state-1",
      redirectUri: RETURN,
      tokenEndpoint: `${ORIGIN}/application/o/token/`,
      userinfoEndpoint: `${ORIGIN}/application/o/userinfo/`,
      generation: 1,
      startedAtMs: START,
    });
  });

  it("asks which account to use again after a logout", async () => {
    const world = await signedIn();
    await world.manager.logoutProfile(PROFILE);
    const request = await world.manager.beginLogin(PROFILE, {
      redirectUri: RETURN,
    });
    expect(new URL(request.authorizationUrl).pathname).toBe(
      "/if/flow/crystal-account-switch/",
    );
  });

  it("needs the provider to have an account-switch entry for a first sign-in", async () => {
    const world = harness({ noSwitchFlow: true });
    await expect(
      world.manager.beginLogin(PROFILE, { redirectUri: RETURN }),
    ).rejects.toThrow("bridge_auth_user_switch_flow_required");
  });

  it("refuses a provider that names another issuer, or answers with an error", async () => {
    const other = harness({
      issuer: "https://other.test/application/o/crystal-bridge/",
    });
    await expect(
      other.manager.beginLogin(PROFILE, { redirectUri: RETURN }),
    ).rejects.toThrow("bridge_auth_issuer_mismatch");
    const down = harness({ discoveryStatus: 500 });
    await expect(
      down.manager.beginLogin(PROFILE, { redirectUri: RETURN }),
    ).rejects.toThrow("bridge_auth_discovery_failed");
  });

  it("lets a provider that cannot be reached at all say so in its own error", async () => {
    const away = harness({ unreachable: true });
    await expect(
      away.manager.beginLogin(PROFILE, { redirectUri: RETURN }),
    ).rejects.toThrow("network");
  });

  it("accepts a provider on the same machine over plain http", async () => {
    const local: BridgeLoginProfile = {
      ...PROFILE,
      issuer: "http://localhost:9000/application/o/crystal-bridge/",
    };
    const fetchImpl: typeof fetch = async (input) => {
      const url = new URL(String(input));
      const json = (body: unknown) =>
        new Response(JSON.stringify(body), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });
      if (url.pathname === "/api/v3/core/brands/current/") {
        return json({ flow_user_switch: "switch" });
      }
      return json({
        issuer: local.issuer,
        authorization_endpoint:
          "http://localhost:9000/application/o/authorize/",
        token_endpoint: "http://localhost:9000/application/o/token/",
      });
    };
    const manager = new BridgeLoginManager({
      fetchImpl,
      pkce: async () => ({ verifier: "v", challenge: "c", state: "s" }),
      redirect: noRedirect,
    });
    const request = await manager.beginLogin(local, {
      redirectUri: "http://localhost:5173/sign-in/callback",
    });
    expect(new URL(request.authorizationUrl).origin).toBe(
      "http://localhost:9000",
    );
  });
});

describe("completeLogin", () => {
  it("exchanges the code, keeps the account, and gives the token", async () => {
    const world = harness();
    const notified: number[] = [];
    world.manager.subscribe(() => notified.push(1));
    await world.manager.beginLogin(PROFILE, { redirectUri: RETURN });
    const accessToken = await world.manager.completeLogin(PROFILE, CODE);
    expect(accessToken).toBe(issuedToken);
    const exchange = world.remote.calls.find((call) =>
      call.url.endsWith("/application/o/token/"),
    );
    expect(Object.fromEntries(exchange?.body ?? [])).toEqual({
      grant_type: "authorization_code",
      code: "the-code",
      redirect_uri: RETURN,
      client_id: PROFILE.clientId,
      code_verifier: "v".repeat(43),
    });
    expect(await world.manager.profileAccountStatus(PROFILE)).toEqual({
      state: "signed_in",
      name: "Local User",
      subject: "user-1",
    });
    expect(
      await attemptsOf(world.manager).read(loginProfileId(PROFILE)),
    ).toBeNull();
    expect(notified).toHaveLength(1);
  });

  it("is finished by another instance, as a browser that navigated away and came back", async () => {
    const credentials = createMemoryCredentialStore();
    const attempts = createMemoryAttemptStore();
    const remote = provider();
    const pkce = async () => ({
      verifier: "v".repeat(43),
      challenge: "c",
      state: "state-1",
    });
    const before = new BridgeLoginManager({
      fetchImpl: remote.fetchImpl,
      pkce,
      credentials,
      attempts,
    });
    await before.beginLogin(PROFILE, { redirectUri: RETURN });
    const after = new BridgeLoginManager({
      fetchImpl: remote.fetchImpl,
      pkce,
      credentials,
      attempts,
    });
    expect(await after.completeLogin(PROFILE, CODE)).toBe(issuedToken);
    expect(await after.profileAccountStatus(PROFILE)).toMatchObject({
      state: "signed_in",
    });
  });

  it.each([
    ["another state", `${RETURN}?code=the-code&state=other`],
    ["an error", `${RETURN}?error=access_denied&state=state-1`],
    ["two codes", `${RETURN}?code=a&code=b&state=state-1`],
    ["a fragment", `${RETURN}?code=the-code&state=state-1#x`],
    ["another address", `https://app.test/other?code=the-code&state=state-1`],
    [
      "another issuer",
      `${RETURN}?code=the-code&state=state-1&iss=https%3A%2F%2Fother.test%2F`,
    ],
  ])(
    "refuses a return with %s, and nothing is exchanged",
    async (_name, address) => {
      const world = harness();
      await world.manager.beginLogin(PROFILE, { redirectUri: RETURN });
      await expect(
        world.manager.completeLogin(PROFILE, address),
      ).rejects.toThrow("bridge_auth_invalid_callback");
      expect(world.remote.codes).toHaveLength(0);
    },
  );

  it("keeps a sign-in under way when a return is refused, so that the right one can still come", async () => {
    const world = harness();
    await world.manager.beginLogin(PROFILE, { redirectUri: RETURN });
    await expect(
      world.manager.completeLogin(
        PROFILE,
        `${RETURN}?code=the-code&state=other`,
      ),
    ).rejects.toThrow("bridge_auth_invalid_callback");
    expect(await world.manager.completeLogin(PROFILE, CODE)).toBe(issuedToken);
  });

  it("takes the issuer when the provider sends its own", async () => {
    const world = harness();
    await world.manager.beginLogin(PROFILE, { redirectUri: RETURN });
    const iss = encodeURIComponent(ISSUER);
    await expect(
      world.manager.completeLogin(
        PROFILE,
        `${RETURN}?code=the-code&state=state-1&iss=${iss}`,
      ),
    ).resolves.toBe(issuedToken);
  });

  it("refuses a return nobody asked for, or one that waited too long", async () => {
    const world = harness();
    await expect(world.manager.completeLogin(PROFILE, CODE)).rejects.toThrow(
      "bridge_auth_login_missing",
    );
    await world.manager.beginLogin(PROFILE, { redirectUri: RETURN });
    world.advance(ATTEMPT_LIFETIME_MS + 1);
    await expect(world.manager.completeLogin(PROFILE, CODE)).rejects.toThrow(
      "bridge_auth_browser_expired",
    );
    // Dropped with the refusal: a late return cannot be tried again.
    await expect(world.manager.completeLogin(PROFILE, CODE)).rejects.toThrow(
      "bridge_auth_login_missing",
    );
  });

  it("refuses a return that came after a logout, as canceled", async () => {
    const world = harness();
    await world.manager.beginLogin(PROFILE, { redirectUri: RETURN });
    await world.manager.logoutProfile(PROFILE);
    await expect(world.manager.completeLogin(PROFILE, CODE)).rejects.toThrow(
      "bridge_auth_login_canceled",
    );
  });

  it("refuses a return that came after the sign-in was dropped", async () => {
    const world = harness();
    await world.manager.beginLogin(PROFILE, { redirectUri: RETURN });
    await world.manager.cancelLogin(PROFILE);
    await expect(world.manager.completeLogin(PROFILE, CODE)).rejects.toThrow(
      "bridge_auth_login_missing",
    );
  });

  it("refuses a token issued for another audience, or an exchange that failed", async () => {
    const other = harness({ audience: "somebody-else" });
    await other.manager.beginLogin(PROFILE, { redirectUri: RETURN });
    await expect(other.manager.completeLogin(PROFILE, CODE)).rejects.toThrow(
      "bridge_auth_profile_mismatch",
    );
    expect(await other.manager.profileAccountStatus(PROFILE)).toEqual({
      state: "signed_out",
    });
    const failed = harness({ exchangeStatus: 400 });
    await failed.manager.beginLogin(PROFILE, { redirectUri: RETURN });
    await expect(failed.manager.completeLogin(PROFILE, CODE)).rejects.toThrow(
      "bridge_auth_token_exchange_failed",
    );
  });
});

describe("the calls the core makes on its own", () => {
  it("reach the host through its global fetch, as a browser allows it", async () => {
    // A browser's `fetch` refuses to run as a method of another object.
    const strict = vi.spyOn(globalThis, "fetch").mockImplementation(function (
      this: unknown,
    ) {
      if (this !== globalThis) {
        throw new TypeError("Illegal invocation");
      }
      return Promise.resolve(
        new Response(JSON.stringify({ protocol_version: 1 }), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        }),
      );
    });
    try {
      const descriptor = await new BridgeLoginManager().discover(
        "https://bridge.test",
      );
      expect(strict).toHaveBeenCalledTimes(1);
      expect(descriptor.version).toBe(1);
    } finally {
      strict.mockRestore();
    }
  });
});

describe("login, for a host that waits for the return", () => {
  it("opens the request, waits, and finishes", async () => {
    const world = harness();
    const host = waiting(world);
    expect(host.manager.canAwaitReturn()).toBe(true);
    const pending = host.manager.login(PROFILE, { redirectUri: RETURN });
    await vi.waitFor(() => expect(host.opened).toHaveLength(1));
    expect(new URL(host.opened[0]).pathname).toBe(
      "/if/flow/crystal-account-switch/",
    );
    host.returnWith(CODE);
    expect(await pending).toBe(issuedToken);
  });

  it("needs a receiver, and signs in one account at a time", async () => {
    const world = harness();
    expect(world.manager.canAwaitReturn()).toBe(false);
    await expect(
      world.manager.login(PROFILE, { redirectUri: RETURN }),
    ).rejects.toThrow("bridge_auth_no_return_receiver");
    const host = waiting(world);
    const first = host.manager.login(PROFILE, { redirectUri: RETURN });
    await vi.waitFor(() => expect(host.opened).toHaveLength(1));
    await expect(
      host.manager.login(PROFILE, { redirectUri: RETURN }),
    ).rejects.toThrow("bridge_auth_login_in_progress");
    host.returnWith(CODE);
    expect(await first).toBe(issuedToken);
  });

  it("gives up after the wait", async () => {
    const world = harness();
    const host = waiting(world);
    await expect(
      host.manager.login(PROFILE, { redirectUri: RETURN, timeoutMs: 20 }),
    ).rejects.toThrow("bridge_auth_browser_expired");
    // A return that comes after the wait is refused.
    await expect(world.manager.completeLogin(PROFILE, CODE)).rejects.toThrow();
  });
});

describe("the token of a signed-in account", () => {
  it("is nothing when nobody signed in", async () => {
    const world = harness();
    expect(await world.manager.getProfileAccessToken(PROFILE)).toBeNull();
    expect(await world.manager.getAccessToken(BRIDGE)).toBeNull();
    expect(await world.manager.accountStatus(BRIDGE)).toEqual({
      state: "signed_out",
    });
  });

  it("is the saved token while it lasts, with no request made", async () => {
    const world = await signedIn();
    const before = world.remote.calls.length;
    world.advance(500_000);
    expect(await world.manager.getProfileAccessToken(PROFILE)).toBe(
      world.accessToken,
    );
    expect(world.remote.calls.length).toBe(before);
  });

  it("is refreshed once near expiry, however many ask, and the new pair is kept", async () => {
    const world = await signedIn();
    const notified: number[] = [];
    world.manager.subscribe(() => notified.push(1));
    world.advance(560_000);
    const tokens = await Promise.all([
      world.manager.getProfileAccessToken(PROFILE),
      world.manager.getProfileAccessToken(PROFILE),
      world.manager.getAccessToken(BRIDGE),
    ]);
    const refreshes = world.remote.calls.filter(
      (call) => call.body?.get("grant_type") === "refresh_token",
    );
    expect(refreshes).toHaveLength(1);
    expect(Object.fromEntries(refreshes[0]?.body ?? [])).toEqual({
      grant_type: "refresh_token",
      refresh_token: "refresh-1",
      client_id: PROFILE.clientId,
    });
    expect(new Set(tokens)).toEqual(new Set([issuedToken]));
    expect(
      await storeOf(world.manager).read(loginProfileId(PROFILE)),
    ).toMatchObject({
      refreshToken: "refresh-2",
      name: "Local User",
      subject: "user-1",
      expiresAtMs: START + 560_000 + 600_000,
    });
    expect(notified).toHaveLength(1);
  });

  it("is nothing when the saved sign-in belongs to another issuer or client", async () => {
    const world = await signedIn();
    expect(
      await world.manager.getProfileAccessToken({
        ...PROFILE,
        clientId: "another-client",
      }),
    ).toBeNull();
    expect(
      await world.manager.getProfileAccessToken({
        ...PROFILE,
        issuer: "https://other.test/application/o/crystal-bridge/",
      }),
    ).toBeNull();
  });

  it("ends when the provider rejects the refresh: the sign-in is forgotten, the account remembered", async () => {
    const world = await signedIn({ rejectRefresh: true });
    expect(await world.manager.getProfileAccessToken(PROFILE)).toBe(
      world.accessToken,
    );
    world.advance(560_000);
    expect(await world.manager.getProfileAccessToken(PROFILE)).toBeNull();
    expect(await world.manager.profileAccountStatus(PROFILE)).toEqual({
      state: "signed_out",
    });
    // The next request goes straight to the authorization address: an account signed in before.
    const request = await world.manager.beginLogin(PROFILE, {
      redirectUri: RETURN,
    });
    expect(new URL(request.authorizationUrl).pathname).toBe(
      "/application/o/authorize/",
    );
  });

  it("holds the unexpired token when the provider cannot be reached", async () => {
    const world = await signedIn({ unreachableRefresh: true });
    // Ten seconds before the end: inside the margin, so the refresh is tried.
    world.advance(590_000);
    expect(await world.manager.getProfileAccessToken(PROFILE)).toBe(
      world.accessToken,
    );
  });

  it("reports the provider unavailable when it cannot be reached and the token has expired", async () => {
    const world = await signedIn({ unreachableRefresh: true });
    world.advance(610_000);
    await expect(world.manager.getProfileAccessToken(PROFILE)).rejects.toThrow(
      "bridge_auth_provider_unavailable",
    );
    expect(await world.manager.profileAccountStatus(PROFILE)).toEqual({
      state: "unavailable",
    });
  });

  it("is nothing when a logout lands during the refresh", async () => {
    const world = await signedIn();
    world.advance(560_000);
    const pending = world.manager.getProfileAccessToken(PROFILE);
    await world.manager.logoutProfile(PROFILE);
    expect(await pending).toBeNull();
    expect(await world.manager.profileAccountStatus(PROFILE)).toEqual({
      state: "signed_out",
    });
  });
});

describe("the token helpers", () => {
  it("read the claims, and tell a token that fits the profile from one that does not", () => {
    expect(bridgeTokenClaims(issuedToken)).toMatchObject({
      iss: ISSUER,
      sub: "user-1",
    });
    expect(bridgeTokenClaims("not-a-token")).toBeNull();
    expect(bridgeTokenClaims("a.###.c")).toBeNull();
    expect(tokenMatchesBridgeProfile(issuedToken, PROFILE)).toBe(true);
    expect(
      tokenMatchesBridgeProfile(
        token({ ...CLAIMS, iss: "https://other.test/" }),
        PROFILE,
      ),
    ).toBe(false);
    expect(
      tokenMatchesBridgeProfile(token({ ...CLAIMS, aud: "other" }), PROFILE),
    ).toBe(false);
    expect(
      tokenMatchesBridgeProfile(token({ ...CLAIMS, scope: "openid" }), PROFILE),
    ).toBe(false);
    // A token whose payload cannot be read, for a profile that asks for an audience.
    expect(tokenMatchesBridgeProfile("opaque", PROFILE)).toBe(false);
    expect(
      tokenMatchesBridgeProfile("opaque", { ...PROFILE, audience: undefined }),
    ).toBe(true);
  });
});
