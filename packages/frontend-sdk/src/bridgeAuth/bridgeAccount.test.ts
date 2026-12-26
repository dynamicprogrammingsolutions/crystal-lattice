import { describe, expect, it, vi } from "vitest";
import type { BridgeLoginProfile } from "./bridgeLoginProfile";
import type { BridgeServer } from "../transport/bridgeTransport";

import {
  createBridgeAccount,
  describeAccountError,
  type BridgeLoginPort,
} from "./bridgeAccount";

const PROFILE: BridgeLoginProfile = {
  issuer: "https://issuer.test/application/o/crystal-bridge/",
  clientId: "crystal-bridge-public",
  scopes: ["openid", "profile", "email", "offline_access"],
  audience: "crystal-bridge-public",
};
const SERVERS: BridgeServer[] = [
  {
    server_id: "server-1",
    display_name: "Office Mac",
    computer_name: "office-mac.local",
  },
  {
    server_id: "server-2",
    display_name: "Home PC",
    computer_name: "home-pc",
    location: "study",
  },
];

function world(
  script: {
    status?: "signed_out" | "signed_in" | "unavailable";
    reachable?: boolean;
    authorizeFails?: boolean;
    completeFails?: string;
    /** The host can wait for the return: its sign-in is seen through, or ends. */
    waiting?: "signs-in" | "fails";
  } = {},
) {
  let signedIn = script.status !== "signed_out";
  const login = {
    bridgeProfile: vi.fn(async () => {
      if (script.reachable === false) {
        throw new TypeError("Failed to fetch");
      }
      return PROFILE;
    }),
    profileAccountStatus: vi.fn(async () =>
      script.status === "unavailable"
        ? { state: "unavailable" as const }
        : signedIn
          ? { state: "signed_in" as const, name: "Local User" }
          : { state: "signed_out" as const },
    ),
    beginLogin: vi.fn(async () => ({
      authorizationUrl: "https://issuer.test/authorize",
    })),
    openAuthorization: vi.fn(async () => undefined),
    completeLogin: vi.fn(async () => {
      if (script.completeFails) {
        throw new Error(script.completeFails);
      }
      return "token";
    }),
    logoutProfile: vi.fn(async () => undefined),
    getAccessToken: vi.fn(async () => (signedIn ? "token-1" : null)),
    ...(script.waiting
      ? {
          loginAndWait: vi.fn(async () => {
            if (script.waiting === "fails") {
              throw new Error("bridge_auth_browser_expired");
            }
            signedIn = true;
          }),
        }
      : {}),
  } satisfies BridgeLoginPort;
  const control = {
    listServers: vi.fn(async () => SERVERS),
    authorizeServer: vi.fn(async () => {
      if (script.authorizeFails) {
        throw new Error("HTTP 403 Forbidden");
      }
    }),
    getPairingToken: vi.fn(() => (script.authorizeFails ? null : "pairing-1")),
  };
  const controls: Array<{ bridgeUrl: string; clientId: string }> = [];
  const account = createBridgeAccount({
    bridgeUrl: "https://bridge.test",
    clientId: "client-1",
    returnAddress: "https://app.test/sign-in/callback",
    login,
    createControl: (options) => {
      controls.push({
        bridgeUrl: options.bridgeUrl,
        clientId: options.clientId,
      });
      return control;
    },
  });
  return { account, login, control, controls };
}

describe("the account of a bridge", () => {
  it("is not signed in when nobody is, and asks for no server", async () => {
    const { account, control } = world({ status: "signed_out" });
    expect(account.getState().status).toBe("unknown");
    await account.check();
    expect(account.getState()).toEqual({
      status: "signed_out",
      servers: [],
      busy: false,
      error: null,
      name: undefined,
    });
    expect(control.listServers).not.toHaveBeenCalled();
  });

  it("is signed in, and lists the servers of the account", async () => {
    const { account, controls } = world();
    await account.check();
    expect(account.getState()).toMatchObject({
      status: "signed_in",
      name: "Local User",
      servers: SERVERS,
    });
    // The bridge is asked with this installation's id, and with the account's token.
    expect(controls).toEqual([
      { bridgeUrl: "https://bridge.test", clientId: "client-1" },
    ]);
    expect(await account.accessToken()).toBe("token-1");
  });

  it("is unavailable when the bridge cannot be reached, and says so", async () => {
    const { account } = world({ reachable: false });
    await account.check();
    expect(account.getState()).toMatchObject({
      status: "unavailable",
      error: "The bridge could not be reached.",
    });
  });

  it("tells the servers could not be listed, while staying signed in", async () => {
    const { account, control } = world();
    control.listServers.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    await account.check();
    expect(account.getState()).toMatchObject({
      status: "signed_in",
      servers: [],
      error: "The bridge could not be reached.",
    });
  });

  it("starts a sign-in with the address the provider returns to", async () => {
    const { account, login } = world({ status: "signed_out" });
    expect(await account.signIn()).toBe(true);
    expect(login.beginLogin).toHaveBeenCalledWith(PROFILE, {
      redirectUri: "https://app.test/sign-in/callback",
    });
    expect(login.openAuthorization).toHaveBeenCalledWith({
      authorizationUrl: "https://issuer.test/authorize",
    });
    expect(account.getState().error).toBeNull();
  });

  it("names the provider, not the bridge, when the sign-in cannot start for a network reason", async () => {
    const { account, login } = world({ status: "signed_out" });
    login.beginLogin.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    expect(await account.signIn()).toBe(false);
    expect(account.getState()).toMatchObject({
      error: "The sign-in provider could not be reached.",
    });

    // And the bridge, when it is the bridge that is out of reach: a fresh
    // account, which has not fetched the profile yet.
    const other = world({ status: "signed_out" });
    other.login.bridgeProfile.mockRejectedValueOnce(
      new TypeError("Failed to fetch"),
    );
    expect(await other.account.signIn()).toBe(false);
    expect(other.account.getState()).toMatchObject({
      error: "The bridge could not be reached.",
    });
  });

  it("names the provider when the return cannot be finished for a network reason", async () => {
    const { account, login } = world({
      status: "signed_out",
      completeFails: "TypeError",
    });
    await account.check();
    login.completeLogin.mockRejectedValueOnce(new TypeError("Failed to fetch"));
    expect(
      await account.completeSignIn("https://app.test/sign-in?code=a"),
    ).toBe(false);
    expect(account.getState()).toMatchObject({
      error: "The sign-in provider could not be reached.",
    });
  });

  it("on a host that waits, a sign-in is seen through and the servers are read", async () => {
    const { account, login, control } = world({
      status: "signed_out",
      waiting: "signs-in",
    });
    await account.check();
    expect(account.getState().status).toBe("signed_out");
    expect(await account.signIn()).toBe(true);
    // The host's core does the whole flow; the page's two steps are not taken.
    expect(login.beginLogin).not.toHaveBeenCalled();
    expect(login.openAuthorization).not.toHaveBeenCalled();
    expect(login.loginAndWait).toHaveBeenCalledWith(
      PROFILE,
      expect.objectContaining({
        redirectUri: "https://app.test/sign-in/callback",
      }),
    );
    expect(account.getState()).toMatchObject({
      status: "signed_in",
      name: "Local User",
      busy: false,
    });
    expect(control.listServers).toHaveBeenCalled();
    expect(account.getState().servers).toHaveLength(SERVERS.length);
  });

  it("on a host that waits, a sign-in that ends badly says why, in the provider's words", async () => {
    const { account } = world({ status: "signed_out", waiting: "fails" });
    expect(await account.signIn()).toBe(false);
    expect(account.getState()).toMatchObject({
      busy: false,
      error: "The sign-in took too long. Start it again.",
    });
  });

  it("says why a sign-in could not start", async () => {
    const { account, login } = world({ status: "signed_out" });
    login.beginLogin.mockRejectedValueOnce(
      new Error("bridge_auth_discovery_failed"),
    );
    expect(await account.signIn()).toBe(false);
    expect(account.getState()).toMatchObject({
      error: "The sign-in provider did not answer.",
      busy: false,
    });
  });

  it("finishes a sign-in the provider returned from, and lists the servers", async () => {
    const { account, login } = world({ status: "signed_out" });
    login.completeLogin.mockResolvedValueOnce("token");
    login.profileAccountStatus.mockResolvedValue({
      state: "signed_in",
      name: "Local User",
    });
    expect(
      await account.completeSignIn(
        "https://app.test/sign-in/callback?code=a&state=s",
      ),
    ).toBe(true);
    expect(login.completeLogin).toHaveBeenCalledWith(
      PROFILE,
      "https://app.test/sign-in/callback?code=a&state=s",
    );
    expect(account.getState()).toMatchObject({
      status: "signed_in",
      name: "Local User",
      servers: SERVERS,
    });
  });

  it.each([
    [
      "bridge_auth_login_missing",
      "There is no sign-in to finish. Start one again.",
    ],
    [
      "bridge_auth_browser_expired",
      "The sign-in took too long. Start it again.",
    ],
    [
      "bridge_auth_invalid_callback",
      "The provider came back with something other than this sign-in asked for. Start it again.",
    ],
  ])("does not finish a return refused as %s", async (code, words) => {
    const { account } = world({ status: "signed_out", completeFails: code });
    await account.check();
    expect(
      await account.completeSignIn("https://app.test/sign-in/callback?code=a"),
    ).toBe(false);
    expect(account.getState()).toMatchObject({
      status: "signed_out",
      error: words,
    });
  });

  it("signs out, and forgets the servers", async () => {
    const { account, login } = world();
    await account.check();
    await account.signOut();
    expect(login.logoutProfile).toHaveBeenCalledWith(PROFILE);
    expect(account.getState()).toMatchObject({
      status: "signed_out",
      servers: [],
    });
  });

  it("authorizes a server of the account, giving the pairing token", async () => {
    const { account, control } = world();
    await account.check();
    expect(await account.authorize("server-2")).toEqual({
      server: SERVERS[1],
      serverId: "server-2",
      pairingToken: "pairing-1",
    });
    expect(control.authorizeServer).toHaveBeenCalledWith("server-2");
  });

  it("authorizes no server the account does not have, and tells when the bridge refuses", async () => {
    const { account, control } = world();
    await account.check();
    expect(await account.authorize("server-9")).toBeNull();
    expect(control.authorizeServer).not.toHaveBeenCalled();
    control.authorizeServer.mockRejectedValueOnce(
      new Error("HTTP 403 Forbidden"),
    );
    expect(await account.authorize("server-1")).toBeNull();
    expect(account.getState()).toMatchObject({
      error: "HTTP 403 Forbidden",
      busy: false,
    });
  });

  it("tells its listeners when its state changes", async () => {
    const { account } = world({ status: "signed_out" });
    const listener = vi.fn();
    const stop = account.subscribe(listener);
    await account.check();
    expect(listener).toHaveBeenCalled();
    const calls = listener.mock.calls.length;
    stop();
    await account.check();
    expect(listener.mock.calls.length).toBe(calls);
  });
});

describe("what a failed step is called", () => {
  it("names the known refusals, a bridge out of reach, and nothing else invented", () => {
    expect(describeAccountError(new Error("bridge_auth_login_canceled"))).toBe(
      "The sign-in was canceled.",
    );
    expect(describeAccountError(new TypeError("Failed to fetch"))).toBe(
      "The bridge could not be reached.",
    );
    expect(describeAccountError(new Error("something else"))).toBe(
      "something else",
    );
    expect(describeAccountError("plain")).toBe("plain");
    expect(describeAccountError(new Error(""))).toBe(
      "The account could not be reached.",
    );
  });
});
