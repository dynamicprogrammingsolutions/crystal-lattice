import { DEFAULT_LOGIN_PROFILE, loadAccountSettings, saveAccountSettings, tokenMatchesBridgeProfile } from "../accountProfileSettings";
import { MobileBridgeAuthManager, type BridgeSecureCredentialStore } from "../mobileBridgeAuth";

jest.mock("react-native-keychain", () => ({
  ACCESSIBLE: { AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY: "device-only" },
  getGenericPassword: jest.fn(), setGenericPassword: jest.fn(), resetGenericPassword: jest.fn(),
}));

const first = { ...DEFAULT_LOGIN_PROFILE, issuer: "https://first.example/application/o/account/" };
const second = { ...DEFAULT_LOGIN_PROFILE, issuer: "https://second.example/application/o/account/" };
const redirect = "crystal-lattice://bridge-auth/callback";

function response(data: any, status = 200) {
  return new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json" } });
}

function setup() {
  const credentials = new Map<string, any>();
  const store: BridgeSecureCredentialStore = {
    read: async key => credentials.get(key) ?? null,
    write: async (key, value) => { credentials.set(key, value); },
    delete: async key => { credentials.delete(key); },
  };
  const fetchImpl = jest.fn(async (url: any, options?: RequestInit): Promise<Response> => {
    const target = String(url);
    if (target.endsWith("/bridge/v1/capabilities")) {
      return response({ protocol_version: 1, authentication: { version: 1, path: "/bridge/v1/authentication" } });
    }
    if (target.endsWith("/bridge/v1/authentication")) {
      return response({
        version: 1, pairing: { mode: "disabled" },
        authentication: {
          mode: "oidc", issuer: second.issuer, client_id: second.clientId,
          scopes: second.scopes, audience: second.clientId,
          flows: { authorization_code_pkce: true, device_authorization: true },
        },
      });
    }
    if (target.endsWith("/.well-known/openid-configuration")) {
      const issuer = target.replace("/.well-known/openid-configuration", "") + "/";
      return response({
        issuer, authorization_endpoint: issuer + "authorize",
        token_endpoint: issuer + "token", userinfo_endpoint: issuer + "userinfo",
      });
    }
    if (target.endsWith("userinfo")) return response({ name: new URL(target).hostname });
    if (target.endsWith("token")) {
      const body = new URLSearchParams(String(options?.body));
      return response({
        access_token: `header.${Buffer.from(JSON.stringify({
          iss: target.slice(0, -"token".length), aud: body.get("client_id"),
        })).toString("base64url")}.signature`,
        refresh_token: "private-refresh", expires_in: 600,
      });
    }
    throw new Error("Unexpected request");
  });
  const browser = jest.fn(async (build: (uri: string) => string) => {
    const url = new URL(build(redirect));
    return { redirect, callback: `${redirect}?code=authorization-code&state=${url.searchParams.get("state")}` };
  });
  const manager = new MobileBridgeAuthManager({
    fetchImpl: fetchImpl as typeof fetch, store, browser,
    pkce: async () => ({ verifier: "private-verifier", challenge: "challenge", state: "state" }),
  });
  return { manager, credentials, store, browser, fetchImpl };
}

test("global login discovers its issuer without requiring any bridge", async () => {
  const { manager, fetchImpl, browser } = setup();
  await manager.loginProfile(first);
  expect(browser).toHaveBeenCalledTimes(1);
  expect(fetchImpl.mock.calls.some(([url]) => String(url).includes("/bridge/v1/"))).toBe(false);
  expect(await manager.accountStatus(first)).toEqual({ state: "signed_in", name: "first.example" });
});

test("a bridge on another issuer logs in and out without changing the global account", async () => {
  const { manager, credentials } = setup();
  await manager.loginProfile(first);
  const original = await manager.accountStatus(first);
  await manager.login("https://other-bridge.example");
  expect(await manager.accountStatus(first)).toEqual(original);
  expect(await manager.accountStatus(second)).toEqual({ state: "signed_in", name: "second.example" });
  expect(credentials.size).toBe(2);
  await manager.logout("https://other-bridge.example");
  expect(await manager.accountStatus(first)).toEqual(original);
  expect(await manager.accountStatus(second)).toEqual({ state: "signed_out" });
});

test("different public clients on one issuer keep separate secure entries", async () => {
  const { manager, credentials } = setup();
  await manager.loginProfile(first);
  const otherClient = { ...first, clientId: "another-public-client" };
  await manager.loginProfile(otherClient);
  expect(credentials.size).toBe(2);
  await manager.logoutProfile(otherClient);
  expect(await manager.accountStatus(first)).toEqual({ state: "signed_in", name: "first.example" });
});

test("logout retires an in-flight browser result before token exchange", async () => {
  const { manager, browser, fetchImpl, credentials } = setup();
  let release!: () => void;
  let opened!: () => void;
  const waiting = new Promise<void>(resolve => { release = resolve; });
  const started = new Promise<void>(resolve => { opened = resolve; });
  browser.mockImplementation(async build => {
    build(redirect);
    opened();
    await waiting;
    return { redirect, callback: `${redirect}?code=authorization-code&state=state` };
  });
  const login = manager.loginProfile(first);
  await started;
  await manager.logoutProfile(first);
  release();
  await expect(login).rejects.toThrow("bridge_auth_login_canceled");
  expect(credentials.size).toBe(0);
  expect(fetchImpl.mock.calls.some(([url]) => String(url).endsWith("token"))).toBe(false);
});

test("a temporary refresh failure retains the account and succeeds on retry", async () => {
  const { manager, credentials, fetchImpl } = setup();
  await manager.loginProfile(first);
  const entry = credentials.get(`${first.issuer}|${first.clientId}`);
  credentials.set(`${first.issuer}|${first.clientId}`, { ...entry, expiresAtMs: 1 });
  fetchImpl.mockImplementationOnce(async () => response({ error: "temporarily_unavailable" }, 503));
  expect(await manager.accountStatus(first)).toEqual({ state: "unavailable" });
  expect(credentials.size).toBe(1);
  expect(await manager.accountStatus(first)).toEqual({ state: "signed_in", name: "first.example" });
});

test("logout remains final when a native credential write is already in progress", async () => {
  const { manager, credentials, store } = setup();
  let release!: () => void;
  let writing!: () => void;
  const finish = new Promise<void>(resolve => { release = resolve; });
  const started = new Promise<void>(resolve => { writing = resolve; });
  store.write = async (key, value) => {
    writing();
    await finish;
    credentials.set(key, value);
  };
  const login = manager.loginProfile(first);
  const canceled = expect(login).rejects.toThrow("bridge_auth_login_canceled");
  await started;
  const logout = manager.logoutProfile(first);
  release();
  await canceled;
  await logout;
  expect(credentials.size).toBe(0);
  expect(await manager.accountStatus(first)).toEqual({ state: "signed_out" });
});

test("settings persist only public issuer/client configuration and leave other keys intact", async () => {
  const data = new Map<string, string>([["unrelated", "retained"]]);
  const store = {
    get: async (key: string) => data.get(key) ?? null,
    set: async (key: string, value: string) => { data.set(key, value); },
    delete: async (key: string) => { data.delete(key); },
  };
  expect(await loadAccountSettings(store)).toEqual(DEFAULT_LOGIN_PROFILE);
  await saveAccountSettings(store, first);
  expect(await loadAccountSettings(store)).toEqual(first);
  expect(data.get("unrelated")).toBe("retained");
  expect([...data.values()].join(" ")).not.toMatch(/accessToken|refreshToken|private-/);
  await expect(saveAccountSettings(store, { ...first, issuer: "http://insecure.example" })).rejects.toThrow();
  expect(await loadAccountSettings(store)).toEqual(first);
});

test("routing rejects an incompatible audience or issuer, including Unicode audience IDs", () => {
  const token = `header.${Buffer.from(JSON.stringify({
    iss: first.issuer, aud: ["共享客户端"], scope: first.scopes.join(" "),
  })).toString("base64url")}.signature`;
  expect(tokenMatchesBridgeProfile(token, { ...first, audience: "共享客户端" })).toBe(true);
  expect(tokenMatchesBridgeProfile(token, { ...first, audience: "共享客户端" }, "openid")).toBe(false);
  expect(tokenMatchesBridgeProfile(token, { ...first, audience: "other-api" })).toBe(false);
  expect(tokenMatchesBridgeProfile(token, { ...second, audience: "共享客户端" })).toBe(false);
  expect(tokenMatchesBridgeProfile("malformed", { ...first, audience: "共享客户端" })).toBe(false);
});