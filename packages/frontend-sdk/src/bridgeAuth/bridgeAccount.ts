import type { BridgeAccessTokenProvider } from "../transport/bridgeConnectionTransport";
import { HttpBridgeTransport } from "../transport/httpBridgeTransport";
import type { BridgeLoginProfile } from "./bridgeLoginProfile";
import type { BridgeServer } from "../transport/bridgeTransport";

/**
 * The account a person signs in to, and the servers it reaches through the
 * bridge.
 *
 * One object over the shared sign-in core, with a state that views subscribe
 * to. Nothing here is a browser's or React's: a shell supplies the core with
 * its own stores, and a view reads the state.
 */

export type AccountStatus =
  "unknown" | "signed_out" | "signed_in" | "unavailable";

export interface BridgeAccountSnapshot {
  status: AccountStatus;
  /** The account's name, when signed in and the provider told it. */
  name?: string;
  /** The account's servers: when signed in, and the bridge answered. */
  servers: readonly BridgeServer[];
  /** A sign-in, a sign-out, an account check, or an authorization under way. */
  busy: boolean;
  /** Why the last step failed, in words for the person; null when none did. */
  error: string | null;
}

/** A server of the account, authorized for this installation. */
export interface BridgeAuthorization {
  server: BridgeServer;
  serverId: string;
  pairingToken: string;
}

/** The part of the shared sign-in core the account works with. */
export interface BridgeLoginPort {
  bridgeProfile(bridgeUrl: string): Promise<BridgeLoginProfile | null>;
  profileAccountStatus(profile: BridgeLoginProfile): Promise<{
    state: "signed_out" | "signed_in" | "unavailable";
    name?: string;
  }>;
  beginLogin(
    profile: BridgeLoginProfile,
    options: { redirectUri: string },
  ): Promise<unknown>;
  /**
   * A sign-in the host sees through to its end: it opens the sign-in page,
   * waits for the return, and keeps the credential. A host that can wait
   * supplies it; a page, which leaves and comes back, does not.
   */
  loginAndWait?(
    profile: BridgeLoginProfile,
    options: { redirectUri: string },
  ): Promise<void>;
  /** Opens the sign-in page of a request `beginLogin` built. */
  openAuthorization(request: unknown): Promise<void>;
  completeLogin(
    profile: BridgeLoginProfile,
    returnedAddress: string,
  ): Promise<string>;
  logoutProfile(profile: BridgeLoginProfile): Promise<void>;
  getAccessToken(bridgeUrl: string): Promise<string | null>;
}

/** The bridge's own calls the account makes. `HttpBridgeTransport` has them. */
export interface BridgeControlPort {
  listServers(): Promise<BridgeServer[]>;
  authorizeServer(serverId: string): Promise<void>;
  getPairingToken(): string | null;
}

export interface BridgeControlOptions {
  bridgeUrl: string;
  clientId: string;
  accessTokenProvider: BridgeAccessTokenProvider;
}

export interface BridgeAccountOptions {
  bridgeUrl: string;
  /** This installation as the bridge knows it. */
  clientId: string;
  /** Where the provider returns to on this host. */
  returnAddress: string;
  login: BridgeLoginPort;
  /** The bridge's calls; the shared SDK's HTTP transport when absent. */
  createControl?: (options: BridgeControlOptions) => BridgeControlPort;
}

export interface BridgeAccount {
  readonly bridgeUrl: string;
  readonly clientId: string;
  subscribe(listener: () => void): () => void;
  getState(): BridgeAccountSnapshot;
  /** Asks whether somebody is signed in, and for the servers when so. */
  check(): Promise<void>;
  /**
   * Starts a sign-in. On a page, the request is built and opened, and the
   * page goes to the provider; the return finishes it. Where the host can
   * wait for the return, the sign-in is seen through, and the servers are
   * read.
   */
  signIn(): Promise<boolean>;
  /** Finishes a sign-in on the address the provider returned to. */
  completeSignIn(returnedAddress: string): Promise<boolean>;
  signOut(): Promise<void>;
  /** Authorizes a server of the account for this installation. */
  authorize(serverId: string): Promise<BridgeAuthorization | null>;
  /** The account's token, refreshed as it expires; null when signed out. */
  accessToken(): Promise<string | null>;
}

/**
 * What a failed step is called for the person. A request that never arrived
 * is named for where it was going: the bridge, or the sign-in provider.
 */
export function describeAccountError(
  error: unknown,
  unreachable: "bridge" | "provider" = "bridge",
): string {
  const message = error instanceof Error ? error.message : String(error);
  const known: Record<string, string> = {
    bridge_auth_login_missing:
      "There is no sign-in to finish. Start one again.",
    bridge_auth_browser_expired: "The sign-in took too long. Start it again.",
    bridge_auth_login_canceled: "The sign-in was canceled.",
    bridge_auth_login_in_progress: "A sign-in is already under way.",
    bridge_auth_invalid_callback:
      "The provider came back with something other than this sign-in asked for. Start it again.",
    bridge_auth_invalid_return_address:
      "This page cannot receive the sign-in: its address is not allowed.",
    bridge_auth_oidc_not_enabled: "This bridge signs in with no account.",
    bridge_auth_pkce_unavailable:
      "This bridge does not support the sign-in this app uses.",
    bridge_auth_discovery_failed: "The sign-in provider did not answer.",
    bridge_auth_issuer_mismatch:
      "The sign-in provider is not the one this bridge announced.",
    bridge_auth_invalid_endpoint:
      "The sign-in provider gave an address this app does not accept.",
    bridge_auth_token_exchange_failed:
      "The sign-in provider refused to finish the sign-in.",
    bridge_auth_token_response_incomplete:
      "The sign-in provider came back without what the sign-in needs. Start it again.",
    bridge_auth_invalid_response:
      "The sign-in provider answered in a way this app cannot read.",
    bridge_auth_profile_mismatch:
      "The provider signed in to another account than the bridge announced.",
    bridge_auth_provider_unavailable:
      "The sign-in provider could not be reached.",
    bridge_auth_user_switch_flow_required:
      "The sign-in provider cannot ask which account to use.",
    bridge_auth_no_return_receiver: "This app cannot receive the sign-in.",
    bridge_auth_browser_unavailable: "This app cannot open the sign-in page.",
  };
  if (known[message]) {
    return known[message];
  }
  // A request that never arrived, in the words of a browser, a runtime, or a
  // desktop shell's own `fetch`.
  if (
    error instanceof TypeError ||
    /fetch|network|Failed to fetch|Load failed|net::ERR_/i.test(message)
  ) {
    return unreachable === "provider"
      ? "The sign-in provider could not be reached."
      : "The bridge could not be reached.";
  }
  return message || "The account could not be reached.";
}

/** Creates the account of a bridge over the shared sign-in core. */
export function createBridgeAccount(
  options: BridgeAccountOptions,
): BridgeAccount {
  const { bridgeUrl, clientId, returnAddress, login } = options;
  const loginAndWait = login.loginAndWait?.bind(login);
  const createControl =
    options.createControl ??
    ((control: BridgeControlOptions) => new HttpBridgeTransport(control));
  let state: BridgeAccountSnapshot = {
    status: "unknown",
    servers: [],
    busy: false,
    error: null,
  };
  const listeners = new Set<() => void>();
  let profile: BridgeLoginProfile | null = null;
  let control: BridgeControlPort | null = null;
  let checks = 0;

  const accessTokenProvider: BridgeAccessTokenProvider = () =>
    login.getAccessToken(bridgeUrl);

  function set(patch: Partial<BridgeAccountSnapshot>): void {
    state = { ...state, ...patch };
    for (const listener of [...listeners]) {
      listener();
    }
  }

  function bridgeControl(): BridgeControlPort {
    if (!control) {
      control = createControl({ bridgeUrl, clientId, accessTokenProvider });
    }
    return control;
  }

  async function accountProfile(): Promise<BridgeLoginProfile> {
    if (!profile) {
      profile = await login.bridgeProfile(bridgeUrl);
    }
    if (!profile) {
      throw new Error("bridge_auth_oidc_not_enabled");
    }
    return profile;
  }

  async function check(): Promise<void> {
    const thisCheck = ++checks;
    set({ busy: true, error: null });
    try {
      const current = await accountProfile();
      const status = await login.profileAccountStatus(current);
      if (thisCheck !== checks) {
        return;
      }
      if (status.state !== "signed_in") {
        profile = null;
        set({
          status: status.state,
          name: undefined,
          servers: [],
          busy: false,
        });
        return;
      }
      let servers: BridgeServer[] = [];
      try {
        servers = await bridgeControl().listServers();
      } catch (error) {
        if (thisCheck !== checks) {
          return;
        }
        set({
          status: "signed_in",
          name: status.name,
          servers: [],
          busy: false,
          error: describeAccountError(error),
        });
        return;
      }
      if (thisCheck !== checks) {
        return;
      }
      set({
        status: "signed_in",
        name: status.name,
        servers,
        busy: false,
        error: null,
      });
    } catch (error) {
      if (thisCheck !== checks) {
        return;
      }
      set({
        status: "unavailable",
        busy: false,
        error: describeAccountError(error),
      });
    }
  }

  async function signIn(): Promise<boolean> {
    set({ busy: true, error: null });
    let current: BridgeLoginProfile;
    try {
      current = await accountProfile();
    } catch (error) {
      set({ busy: false, error: describeAccountError(error) });
      return false;
    }
    if (loginAndWait) {
      // The host opens the sign-in page and waits for the return; the account
      // is read again once the credential is kept.
      try {
        await loginAndWait(current, { redirectUri: returnAddress });
      } catch (error) {
        set({ busy: false, error: describeAccountError(error, "provider") });
        return false;
      }
      await check();
      return state.status === "signed_in";
    }
    try {
      const request = await login.beginLogin(current, {
        redirectUri: returnAddress,
      });
      await login.openAuthorization(request);
      // The sign-in page opens; the state is settled by the return.
      return true;
    } catch (error) {
      // The bridge answered; what follows is the provider's.
      set({ busy: false, error: describeAccountError(error, "provider") });
      return false;
    }
  }

  async function completeSignIn(returnedAddress: string): Promise<boolean> {
    set({ busy: true, error: null });
    let current: BridgeLoginProfile;
    try {
      current = await accountProfile();
    } catch (error) {
      set({ busy: false, error: describeAccountError(error) });
      return false;
    }
    try {
      await login.completeLogin(current, returnedAddress);
    } catch (error) {
      // The bridge answered; what follows is the provider's.
      set({ busy: false, error: describeAccountError(error, "provider") });
      return false;
    }
    set({ busy: false });
    await check();
    return state.status === "signed_in";
  }

  async function signOut(): Promise<void> {
    set({ busy: true, error: null });
    try {
      const current = await accountProfile();
      await login.logoutProfile(current);
    } catch (error) {
      set({ busy: false, error: describeAccountError(error) });
      return;
    }
    control = null;
    set({
      status: "signed_out",
      name: undefined,
      servers: [],
      busy: false,
      error: null,
    });
  }

  async function authorize(
    serverId: string,
  ): Promise<BridgeAuthorization | null> {
    const server = state.servers.find((entry) => entry.server_id === serverId);
    if (!server) {
      return null;
    }
    set({ busy: true, error: null });
    let pairingToken: string | null;
    try {
      const bridge = bridgeControl();
      await bridge.authorizeServer(serverId);
      pairingToken = bridge.getPairingToken();
      if (!pairingToken) {
        throw new Error("The bridge gave no authorization for this server.");
      }
    } catch (error) {
      set({ busy: false, error: describeAccountError(error) });
      return null;
    }
    set({ busy: false });
    return { server, serverId, pairingToken };
  }

  return {
    bridgeUrl,
    clientId,
    subscribe(listener) {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    getState: () => state,
    check,
    signIn,
    completeSignIn,
    signOut,
    authorize,
    accessToken: () => login.getAccessToken(bridgeUrl),
  };
}
