import { MobileConnectionSessionStatusReader } from "../../connectionSessionStatusReader";
import { Platform } from "react-native";
import {
  MobileBridgeAuthManager,
  type BridgeSecureCredentialStore,
} from "../mobileBridgeAuth";

jest.mock("react-native-keychain", () => ({
  ACCESSIBLE: { AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY: "device-only" },
  getGenericPassword: jest.fn(),
  setGenericPassword: jest.fn(),
  resetGenericPassword: jest.fn(),
}));

function jsonResponse(payload: Record<string, any>, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { "content-type": "application/json" },
  });
}

class MemoryStore implements BridgeSecureCredentialStore {
  values = new Map<string, any>();

  async read(profileId: string) {
    return this.values.get(profileId) ?? null;
  }

  async write(profileId: string, credential: any) {
    this.values.set(profileId, credential);
  }

  async delete(profileId: string) {
    this.values.delete(profileId);
  }
}

const issuer = "https://auth.example/application/o/bridge/";
const jwt = (id: string) => `header.${Buffer.from(JSON.stringify({
  iss: issuer, aud: "bridge-api", scope: "openid offline_access", jti: id,
})).toString("base64url")}.signature`;
const initialAccess = jwt("initial");
const refreshedAccess = jwt("refreshed");
const redirect = "crystal-lattice://bridge-auth/callback";
function setup(callback: string, returnedIssuer = issuer) {
  const store = new MemoryStore();
  const browser = jest.fn(async (build: (uri: string) => string) => {
    const params = new URL(build(redirect)).searchParams;
    expect(params.get("code_challenge_method")).toBe("S256");
    expect(params.get("code_challenge")).toBe("challenge");
    expect(params.get("state")).toBe("random-state");
    expect(params.get("redirect_uri")).toBe(redirect);
    expect(params.has("code_verifier")).toBe(false);
    return { redirect, callback };
  });
  const fetchImpl = jest.fn(
    async (url: string | URL | Request, options?: RequestInit) => {
      const value = String(url);
      if (value.endsWith("/bridge/v1/capabilities")) {
        return jsonResponse({
          protocol_version: 1,
          authentication: {
            version: 1,
            path: "/bridge/v1/authentication",
          },
        });
      }
      if (value.endsWith("/bridge/v1/authentication")) {
        return jsonResponse({
          version: 1,
          authentication: {
            mode: "oidc",
            provider: "oidc",
            issuer: "https://auth.example/application/o/bridge/",
            client_id: "public-client",
            audience: "bridge-api",
            scopes: ["openid", "offline_access"],
            flows: {
              authorization_code_pkce: true,
              device_authorization: true,
            },
          },
          pairing: { mode: "disabled" },
        });
      }
      if (value.endsWith("/.well-known/openid-configuration"))
        return jsonResponse({
          issuer: returnedIssuer,
          authorization_endpoint: "https://auth.example/authorize",
          token_endpoint: "https://auth.example/token",
        });
      if (value === "https://auth.example/token") {
        const body = new URLSearchParams(String(options?.body));
        expect(body.get("grant_type")).toBe("authorization_code");
        expect(body.get("code_verifier")).toBe("private-verifier");
        expect(body.get("redirect_uri")).toBe(redirect);
        expect(body.get("code")).toBe("returned-code");
        return jsonResponse({
          access_token: initialAccess,
          refresh_token: "refresh-token",
          expires_in: 600,
        });
      }
      throw new Error("Unexpected fetch");
    }
  );
  const manager = new MobileBridgeAuthManager({
    fetchImpl: fetchImpl as typeof fetch,
    browser,
    pkce: async () => ({
      state: "random-state",
      verifier: "private-verifier",
      challenge: "challenge",
    }),
    store,
  });
  return { manager, store, browser, fetchImpl };
}
test("global login exchanges the callback once without a connected server", async () => {
  const { manager, store } = setup(
    redirect + "?code=returned-code&state=random-state"
  );
  expect(await manager.login("https://bridge.example")).toBe(initialAccess);
  expect(await manager.getAccessToken("https://bridge.example")).toBe(
    initialAccess
  );
  expect(store.values.size).toBe(1);
});

test.each(["ios", "android"] as const)(
  "login after logout opens a fresh %s attempt",
  async (platform) => {
    const originalPlatform = Platform.OS;
    Platform.OS = platform;
    try {
      const bridgeUrl = "https://bridge.example";
      const { manager, browser } = setup(
        redirect + "?code=returned-code&state=random-state"
      );
      await manager.login(bridgeUrl);
      await manager.logout(bridgeUrl);
      expect(await manager.getAccessToken(bridgeUrl)).toBeNull();
      await manager.login(bridgeUrl);

      const buildUrl = browser.mock.calls[1][0];
      expect(new URL(buildUrl(redirect)).searchParams.get("prompt")).toBe(
        "login consent"
      );
    } finally {
      Platform.OS = originalPlatform;
    }
  }
);
test.each([
  redirect + "?state=wrong&code=c",
  redirect + "?state=random-state&code=c&code=d",
  redirect + "?error=access_denied&state=wrong",
  redirect + "?error=access_denied&state=random-state&code=c",
  redirect + "?error=a&error=b&state=random-state",
  redirect + "?error=a&iss=wrong&state=random-state",
  redirect + "x?state=random-state&code=c",
])(
  "rejects an invalid callback without exchange or storage",
  async (callback) => {
    const { manager, store, fetchImpl } = setup(callback);
    await expect(manager.login("https://bridge.example")).rejects.toThrow(
      "bridge_auth_invalid_callback"
    );
    expect(
      fetchImpl.mock.calls.some(([url]) => url === "https://auth.example/token")
    ).toBe(false);
    expect(store.values.size).toBe(0);
  }
);
test("discovery issuer must match before presenting browser", async () => {
  const { manager, browser } = setup("", "https://other.example");
  await expect(manager.login("https://bridge.example")).rejects.toThrow(
    "bridge_auth_issuer_mismatch"
  );
  expect(browser).not.toHaveBeenCalled();
});

test("expired access tokens refresh once and logout removes the profile credential", async () => {
  const store = new MemoryStore();
  const profile = "https://auth.example/application/o/bridge/|public-client";
  store.values.set(profile, {
    accessToken: "expired",
    refreshToken: "refresh-token",
    expiresAtMs: Date.now() - 1,
    tokenEndpoint: "https://auth.example/token",
    clientId: "public-client",
    issuer: "https://auth.example/application/o/bridge/",
  });
  const fetchImpl = jest.fn(async (url: string | URL | Request) => {
    const value = String(url);
    if (value.endsWith("/bridge/v1/capabilities")) {
      return jsonResponse({
        protocol_version: 1,
        authentication: {
          version: 1,
          path: "/bridge/v1/authentication",
        },
      });
    }
    if (value.endsWith("/bridge/v1/authentication")) {
      return jsonResponse({
        version: 1,
        authentication: {
          mode: "oidc",
          provider: "oidc",
          issuer: "https://auth.example/application/o/bridge/",
          client_id: "public-client",
          audience: "bridge-api",
          scopes: ["openid", "offline_access"],
          flows: {
            authorization_code_pkce: true,
            device_authorization: true,
          },
        },
        pairing: { mode: "disabled" },
      });
    }
    if (value === "https://auth.example/token") {
      return jsonResponse({
        access_token: refreshedAccess,
        refresh_token: "rotated-refresh",
        expires_in: 600,
      });
    }
    throw new Error(`Unexpected URL ${value}`);
  });
  const manager = new MobileBridgeAuthManager({
    fetchImpl: fetchImpl as unknown as typeof fetch,
    store,
  });

  expect(await manager.getAccessToken("https://bridge.example")).toBe(
    refreshedAccess
  );
  await manager.logout("https://bridge.example");
  expect(store.values.size).toBe(0);
});


test.each([["access_denied", "bridge_auth_access_denied"], ["server_error", "bridge_auth_login_failed"]])(
  "handles valid %s without exchanging a code", async (reason, expected) => {
    const { manager, store, fetchImpl } = setup(redirect + `?error=${reason}&state=random-state&error_description=private`);
    await expect(manager.login("https://bridge.example")).rejects.toThrow(expected);
    expect(fetchImpl.mock.calls.some(([url]) => url === "https://auth.example/token")).toBe(false);
    expect(store.values.size).toBe(0);
  }
);

test('saved pairing is suspended for another subject and resumes when the owner returns', async () => {
  const {manager, store} = setup(redirect + '?code=returned-code&state=random-state');
  const url = 'https://bridge.example';
  await manager.login(url);
  const profile = issuer + '|public-client';
  const grant = store.values.get(profile);
  const saved = {
    kind: 'bridge' as const, id: 'one', name: 'Work', bridgeUrl: url, lastUsedAt: 1,
    serverName: 'Work', serverId: 'server', pairingToken: 'original',
    authenticationProfileId: profile, authenticationSubject: 'owner',
  };
  store.values.set(profile, {...grant, subject: 'other'});
  await expect(manager.connectionAccess(url, saved)).rejects.toThrow('account_mismatch');
  const legacy = {...saved, authenticationSubject: undefined};
  const {owner} = await manager.connectionAccess(url, legacy);
  manager.rememberMismatch(legacy.id, owner);
  await expect(manager.connectionAccess(url, legacy)).rejects.toThrow('account_mismatch');
  store.values.set(profile, {...grant, subject: 'owner'});
  expect((await manager.connectionAccess(url, saved)).token).toBe(initialAccess);
  expect((await manager.connectionAccess(url, legacy)).owner).toMatchObject({authenticationSubject: 'owner'});
  await expect(manager.connectionAccess(url, {...saved, authenticationProfileId: 'other|client'})).rejects.toThrow('account_mismatch');
  await manager.logout(url);
  await expect(manager.connectionAccess(url, saved)).rejects.toThrow('bridge_auth_login_required');
  expect(saved.pairingToken).toBe('original');
});

test('background reads send the account credential and stop on a rejected pairing', async () => {
  const {manager, store} = setup(redirect + '?code=returned-code&state=random-state');
  const url = 'https://bridge.example';
  await manager.login(url);
  const key = issuer + '|public-client';
  store.values.set(key, {...store.values.get(key), subject: 'other'});
  const record = {
    kind: 'bridge' as const, id: 'legacy', name: 'Work', bridgeUrl: url, lastUsedAt: 1,
    serverName: 'Work', serverId: 'server', pairingToken: 'original',
  };
  const reader = new MobileConnectionSessionStatusReader(null, null, manager);
  const request = jest.spyOn(global, 'fetch').mockImplementation(async () => jsonResponse({error:'account_mismatch'}, 403));
  try {
    for (let i = 0; i < 3; i++) {
      expect(await reader.getSessionRequestStatuses(record, ['id'])).toEqual({status:'unauthorized'});
    }
    expect(request).toHaveBeenCalledTimes(1);
    expect(request.mock.calls[0][1]?.headers).toMatchObject({'X-Crystal-Bridge-Access-Token': initialAccess});
    await manager.logout(url);
    expect(await reader.getSessionRequestStatuses(record, ['id'])).toEqual({status:'unauthorized'});
    expect(request).toHaveBeenCalledTimes(1);
  } finally { request.mockRestore(); }
});
