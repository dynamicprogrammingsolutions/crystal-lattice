/**
 * Sign-in to a bridge account, for any frontend.
 *
 * The core holds what is the same on every host: the request to the provider,
 * the checks on the return, the exchange and the refresh of the tokens, and
 * the status of the account. What differs from host to host is injected:
 * where the tokens are kept, where a sign-in under way is kept, how the
 * sign-in page opens and how its return is received, `fetch`, the clock, and
 * the PKCE pair.
 *
 * A sign-in has two steps, because a browser navigates away and no promise
 * spans that: `beginLogin` builds the request and keeps what the return is
 * checked against; `completeLogin` finishes on the returned address. A host
 * whose receiver can wait calls `login`, which does both.
 */

import { discoverBridgeAuthentication } from "../transport/httpBridgeTransport";
import type { BridgeAuthenticationDescriptor } from "../transport/bridgeConnectionTransport";
import {
  bridgeTokenClaims,
  isLoopbackHost,
  loginProfileId,
  tokenMatchesBridgeProfile,
} from "./bridgeLoginProfile";
import type { BridgeLoginProfile } from "./bridgeLoginProfile";

/** A saved sign-in. */
export interface StoredBridgeCredential {
  accessToken: string;
  refreshToken: string;
  expiresAtMs: number;
  obtainedAtMs?: number;
  tokenEndpoint: string;
  clientId: string;
  issuer: string;
  name?: string;
  subject?: string;
  scope?: string;
}

/** The account that signed in before, shown to switch accounts. */
export interface BridgeLoginHistory {
  subject?: string;
  name?: string;
}

/** Where the tokens are kept. The platform's own protected storage. */
export interface BridgeCredentialStore {
  read(profileId: string): Promise<StoredBridgeCredential | null>;
  write(profileId: string, credential: StoredBridgeCredential): Promise<void>;
  delete(profileId: string): Promise<void>;
  readHistory?(profileId: string): Promise<BridgeLoginHistory | null>;
  writeHistory?(
    profileId: string,
    value: BridgeLoginHistory | null,
  ): Promise<void>;
}

/** A sign-in under way: what the return is checked against. */
export interface BridgeLoginAttempt {
  verifier: string;
  state: string;
  redirectUri: string;
  issuer: string;
  clientId: string;
  scopes: string[];
  audience?: string;
  tokenEndpoint: string;
  /** Where the account's name and subject are asked for, when the provider has one. */
  userinfoEndpoint?: string;
  generation: number;
  startedAtMs: number;
}

/** Where a sign-in under way is kept until the provider returns. */
export interface BridgeLoginAttemptStore {
  read(profileId: string): Promise<BridgeLoginAttempt | null>;
  write(profileId: string, attempt: BridgeLoginAttempt): Promise<void>;
  delete(profileId: string): Promise<void>;
}

/** How a host opens the sign-in page, and waits for the return when it can. */
export interface BridgeRedirectHandler {
  /** Opens the sign-in page. Resolves when the page is on its way. */
  open(authorizationUrl: string): Promise<void>;
  /**
   * Resolves with the address the provider returned to, when a receiver of
   * the host can wait for it. Absent where the page navigates away: the page
   * that loads on return calls `completeLogin` instead.
   */
  waitForCallback?(redirectUri: string, signal: AbortSignal): Promise<string>;
}

/** A PKCE pair and a state, as the platform's generators make them. */
export interface BridgePkce {
  verifier: string;
  challenge: string;
  state: string;
}

export interface BridgeLoginOptions {
  fetchImpl?: typeof fetch;
  now?: () => number;
  pkce?: () => Promise<BridgePkce>;
  credentials?: BridgeCredentialStore;
  attempts?: BridgeLoginAttemptStore;
  redirect?: BridgeRedirectHandler;
  /**
   * How the provider is asked to let the person choose the account, when no
   * account signed in before. It is given the authorization address and
   * gives the address to open. The default asks the provider's own account
   * API, which a page cannot: a browser supplies this with `prompt=login`.
   */
  accountSwitch?: (authorizationUrl: URL) => Promise<string>;
}

/** What a host opens, and what the return is checked against. */
export interface BridgeLoginRequest {
  authorizationUrl: string;
  redirectUri: string;
  state: string;
}

export interface BeginLoginOptions {
  /** The address the provider returns to. Registered with it for this host. */
  redirectUri: string;
}

export interface LoginOptions extends BeginLoginOptions {
  /** How long the host waits for the return. */
  timeoutMs?: number;
}

export type BridgeAccountState = "signed_out" | "signed_in" | "unavailable";

export interface BridgeAccountStatus {
  state: BridgeAccountState;
  name?: string;
  subject?: string;
}

/** How long a host waits for the provider to return. */
export const LOGIN_TIMEOUT_MS = 5 * 60_000;
/** A sign-in under way is dropped when it is older than this. */
export const ATTEMPT_LIFETIME_MS = 15 * 60_000;

function formBody(values: Record<string, string>): string {
  return Object.entries(values)
    .map(
      ([key, value]) =>
        `${encodeURIComponent(key)}=${encodeURIComponent(value)}`,
    )
    .join("&");
}

async function readJson(response: Response): Promise<Record<string, unknown>> {
  const text = await response.text();
  let payload: unknown;
  try {
    payload = text ? JSON.parse(text) : {};
  } catch {
    throw new Error("bridge_auth_invalid_response");
  }
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    throw new Error("bridge_auth_invalid_response");
  }
  return payload as Record<string, unknown>;
}

function text(value: unknown): string | undefined {
  return typeof value === "string" && value.length > 0 ? value : undefined;
}

/**
 * An address of the provider: `https`, or plain `http` on loopback for an
 * environment on the same machine.
 */
export function checkedProviderEndpoint(value: unknown): URL {
  if (typeof value !== "string")
    throw new Error("bridge_auth_invalid_endpoint");
  let url: URL;
  try {
    url = new URL(value);
  } catch {
    throw new Error("bridge_auth_invalid_endpoint");
  }
  if (url.username || url.password || url.hash) {
    throw new Error("bridge_auth_invalid_endpoint");
  }
  if (
    url.protocol !== "https:" &&
    !(url.protocol === "http:" && isLoopbackHost(url.hostname))
  ) {
    throw new Error("bridge_auth_invalid_endpoint");
  }
  return url;
}

/**
 * The address a provider returns to: `https`, the custom scheme of an
 * application, or plain `http` on loopback for an environment on the same
 * machine.
 */
export function checkedReturnAddress(value: string): string {
  let url: URL;
  try {
    url = new URL(value);
  } catch {
    throw new Error("bridge_auth_invalid_return_address");
  }
  if (url.username || url.password || url.hash) {
    throw new Error("bridge_auth_invalid_return_address");
  }
  if (url.protocol === "http:" && !isLoopbackHost(url.hostname)) {
    throw new Error("bridge_auth_invalid_return_address");
  }
  return url.href;
}

/** The profile a bridge advertises, when it signs in with OIDC and PKCE. */
export function bridgeLoginProfile(
  descriptor: BridgeAuthenticationDescriptor,
): BridgeLoginProfile {
  const authentication = descriptor.authentication;
  if (authentication.mode !== "oidc")
    throw new Error("bridge_auth_oidc_not_enabled");
  if (!authentication.flows.authorization_code_pkce) {
    throw new Error("bridge_auth_pkce_unavailable");
  }
  return {
    issuer: authentication.issuer,
    clientId: authentication.client_id,
    scopes: authentication.scopes,
    audience: authentication.audience,
  };
}

function base64url(bytes: Uint8Array): string {
  let text = "";
  for (const byte of bytes) text += String.fromCharCode(byte);
  return btoa(text).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

/** The PKCE pair and the state, with the Web Crypto of the host. */
async function webPkce(): Promise<BridgePkce> {
  const source = globalThis.crypto;
  if (!source?.getRandomValues || !source?.subtle) {
    throw new Error("bridge_auth_pkce_unavailable");
  }
  const verifier = base64url(source.getRandomValues(new Uint8Array(32)));
  const digest = await source.subtle.digest(
    "SHA-256",
    new TextEncoder().encode(verifier),
  );
  return {
    verifier,
    challenge: base64url(new Uint8Array(digest)),
    state: base64url(source.getRandomValues(new Uint8Array(16))),
  };
}

/** A credential store in memory, for a host that keeps nothing, and for tests. */
export function createMemoryCredentialStore(): BridgeCredentialStore {
  const credentials = new Map<string, StoredBridgeCredential>();
  const history = new Map<string, BridgeLoginHistory | null>();
  return {
    async read(profileId) {
      return credentials.get(profileId) ?? null;
    },
    async write(profileId, credential) {
      credentials.set(profileId, credential);
    },
    async delete(profileId) {
      credentials.delete(profileId);
    },
    async readHistory(profileId) {
      return history.get(profileId) ?? null;
    },
    async writeHistory(profileId, value) {
      if (value === null) history.delete(profileId);
      else history.set(profileId, value);
    },
  };
}

/** An attempt store in memory, for a host that waits for the return in the same run. */
export function createMemoryAttemptStore(): BridgeLoginAttemptStore {
  const attempts = new Map<string, BridgeLoginAttempt>();
  return {
    async read(profileId) {
      return attempts.get(profileId) ?? null;
    },
    async write(profileId, attempt) {
      attempts.set(profileId, attempt);
    },
    async delete(profileId) {
      attempts.delete(profileId);
    },
  };
}

/** A redirect handler that opens nothing and receives nothing. */
export const noRedirect: BridgeRedirectHandler = {
  async open() {
    throw new Error("bridge_auth_browser_unavailable");
  },
};

export class BridgeLoginManager {
  private readonly fetchImpl: typeof fetch;
  private readonly now: () => number;
  private readonly pkce: () => Promise<BridgePkce>;
  private readonly credentials: BridgeCredentialStore;
  private readonly attempts: BridgeLoginAttemptStore;
  private readonly redirectHandler: BridgeRedirectHandler;
  private readonly accountSwitch: (authorizationUrl: URL) => Promise<string>;
  private loginActive = false;
  private readonly histories = new Map<string, BridgeLoginHistory | null>();
  private readonly descriptors = new Map<
    string,
    BridgeAuthenticationDescriptor
  >();
  private readonly refreshes = new Map<string, Promise<string | null>>();
  private readonly generations = new Map<string, number>();
  private readonly listeners = new Set<() => void>();
  private readonly mutations = new Map<string, Promise<void>>();

  constructor(options: BridgeLoginOptions = {}) {
    // The global `fetch` is called through a wrapper: a browser refuses it
    // when it is called as a method of something else.
    this.fetchImpl =
      options.fetchImpl ?? ((input, init) => globalThis.fetch(input, init));
    this.now = options.now ?? Date.now;
    this.pkce = options.pkce ?? webPkce;
    this.credentials = options.credentials ?? createMemoryCredentialStore();
    this.attempts = options.attempts ?? createMemoryAttemptStore();
    this.redirectHandler = options.redirect ?? noRedirect;
    this.accountSwitch =
      options.accountSwitch ?? ((target) => this.freshUrl(target));
  }

  /** Whether this host can wait for the return in the same run. */
  canAwaitReturn(): boolean {
    return this.redirectHandler.waitForCallback !== undefined;
  }

  subscribe(listener: () => void): () => void {
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  private changed(): void {
    for (const listener of this.listeners) listener();
  }

  private async mutate(
    profileId: string,
    operation: () => Promise<void>,
  ): Promise<void> {
    const pending = (this.mutations.get(profileId) ?? Promise.resolve())
      .catch(() => {})
      .then(operation);
    this.mutations.set(profileId, pending);
    try {
      await pending;
    } finally {
      if (this.mutations.get(profileId) === pending)
        this.mutations.delete(profileId);
    }
  }

  private async history(profileId: string): Promise<BridgeLoginHistory | null> {
    const saved = await this.credentials.read(profileId);
    if (saved) {
      const claims = bridgeTokenClaims(saved.accessToken);
      return {
        subject:
          saved.subject ??
          (claims?.iss === saved.issuer ? claims.sub : undefined),
        name: saved.name ?? claims?.preferred_username ?? claims?.name,
      };
    }
    return this.credentials.readHistory
      ? this.credentials.readHistory(profileId)
      : (this.histories.get(profileId) ?? null);
  }

  private async saveHistory(
    profileId: string,
    value: BridgeLoginHistory | null,
  ): Promise<void> {
    this.histories.set(profileId, value);
    await this.credentials.writeHistory?.(profileId, value);
  }

  /** The bridge's sign-in settings, asked for once per address. */
  async discover(bridgeUrl: string): Promise<BridgeAuthenticationDescriptor> {
    const known = this.descriptors.get(bridgeUrl);
    if (known) return known;
    const descriptor = await discoverBridgeAuthentication({
      bridgeUrl,
      fetchImpl: this.fetchImpl,
    });
    this.descriptors.set(bridgeUrl, descriptor);
    return descriptor;
  }

  /** The account a bridge signs in with, or null when it signs in with no provider. */
  async bridgeProfile(bridgeUrl: string): Promise<BridgeLoginProfile | null> {
    const descriptor = await this.discover(bridgeUrl);
    return descriptor.authentication.mode === "oidc"
      ? bridgeLoginProfile(descriptor)
      : null;
  }

  /** A token for the bridge's account, or null when nobody is signed in. */
  async getAccessToken(bridgeUrl: string): Promise<string | null> {
    const descriptor = await this.discover(bridgeUrl);
    if (descriptor.authentication.mode !== "oidc") return null;
    return this.getProfileAccessToken(bridgeLoginProfile(descriptor));
  }

  /** A token for an account: the saved one while it lasts, then a refreshed one. */
  async getProfileAccessToken(
    profile: BridgeLoginProfile,
  ): Promise<string | null> {
    const profileId = loginProfileId(profile);
    const readGeneration = this.generations.get(profileId) ?? 0;
    await this.mutations.get(profileId);
    const credential = await this.credentials.read(profileId);
    if ((this.generations.get(profileId) ?? 0) !== readGeneration) return null;
    if (!credential) return null;
    if (
      credential.issuer !== profile.issuer ||
      credential.clientId !== profile.clientId
    ) {
      return null;
    }
    const now = this.now();
    const margin =
      credential.obtainedAtMs == null
        ? 60_000
        : Math.min(
            60_000,
            Math.max(
              1000,
              (credential.expiresAtMs - credential.obtainedAtMs) / 5,
            ),
          );
    if (credential.expiresAtMs > now + margin) {
      return tokenMatchesBridgeProfile(
        credential.accessToken,
        profile,
        credential.scope,
      )
        ? credential.accessToken
        : null;
    }
    const inFlight = this.refreshes.get(profileId);
    const refresh =
      inFlight ?? this.refresh(profileId, credential, readGeneration);
    if (!inFlight) this.refreshes.set(profileId, refresh);
    try {
      const token = await refresh;
      if (!token) return null;
      const current = await this.credentials.read(profileId);
      if (
        current?.accessToken !== token ||
        (this.generations.get(profileId) ?? 0) !== readGeneration
      ) {
        return null;
      }
      return tokenMatchesBridgeProfile(token, profile, current.scope)
        ? token
        : null;
    } finally {
      if (this.refreshes.get(profileId) === refresh)
        this.refreshes.delete(profileId);
    }
  }

  /**
   * The provider's account-switch entry, so that a browser that is already
   * signed in is asked which account to use.
   */
  private async freshUrl(target: URL): Promise<string> {
    if (target.pathname !== "/application/o/authorize/") {
      target.searchParams.set("prompt", "login consent");
      return target.href;
    }
    const response = await this.fetchImpl(
      `${target.origin}/api/v3/core/brands/current/`,
    );
    if (!response.ok) throw new Error("bridge_auth_user_switch_flow_required");
    const brand = await readJson(response);
    const flow = brand.flow_user_switch;
    if (typeof flow !== "string" || !/^[a-zA-Z0-9_-]+$/.test(flow)) {
      throw new Error("bridge_auth_user_switch_flow_required");
    }
    const entry = new URL(`/if/flow/${flow}/`, target.origin);
    entry.searchParams.set("next", target.pathname + target.search);
    return entry.href;
  }

  /**
   * Builds the sign-in request and keeps what the return is checked against.
   * The host opens `authorizationUrl`; the page or receiver it returns to
   * calls `completeLogin`.
   */
  async beginLogin(
    profile: BridgeLoginProfile,
    options: BeginLoginOptions,
  ): Promise<BridgeLoginRequest> {
    const profileId = loginProfileId(profile);
    const redirectUri = checkedReturnAddress(options.redirectUri);
    const generation = (this.generations.get(profileId) ?? 0) + 1;
    this.generations.set(profileId, generation);
    await this.mutations.get(profileId);
    const previous = await this.history(profileId);
    if (this.generations.get(profileId) !== generation) {
      throw new Error("bridge_auth_login_canceled");
    }
    const issuer = checkedProviderEndpoint(profile.issuer);
    const discoveryResponse = await this.fetchImpl(
      `${issuer.href.replace(/\/$/, "")}/.well-known/openid-configuration`,
    );
    if (!discoveryResponse.ok) throw new Error("bridge_auth_discovery_failed");
    const discovery = await readJson(discoveryResponse);
    if (discovery.issuer !== profile.issuer)
      throw new Error("bridge_auth_issuer_mismatch");
    const authorizationUrl = checkedProviderEndpoint(
      discovery.authorization_endpoint,
    );
    const tokenEndpoint = checkedProviderEndpoint(
      discovery.token_endpoint,
    ).href;
    const { verifier, challenge, state } = await this.pkce();
    for (const [key, value] of Object.entries({
      client_id: profile.clientId,
      scope: profile.scopes.join(" "),
      response_type: "code",
      state,
      code_challenge: challenge,
      code_challenge_method: "S256",
      redirect_uri: redirectUri,
    })) {
      authorizationUrl.searchParams.set(key, value);
    }
    // The provider decides whether this request found a browser session.
    if (authorizationUrl.pathname !== "/application/o/authorize/") {
      authorizationUrl.searchParams.set("prompt", "consent");
    }
    const entry = previous
      ? authorizationUrl.href
      : await this.accountSwitch(authorizationUrl);
    if (this.generations.get(profileId) !== generation) {
      throw new Error("bridge_auth_login_canceled");
    }
    await this.attempts.write(profileId, {
      verifier,
      state,
      redirectUri,
      issuer: profile.issuer,
      clientId: profile.clientId,
      scopes: [...profile.scopes],
      audience: profile.audience,
      tokenEndpoint,
      userinfoEndpoint:
        typeof discovery.userinfo_endpoint === "string"
          ? checkedProviderEndpoint(discovery.userinfo_endpoint).href
          : undefined,
      generation,
      startedAtMs: this.now(),
    });
    return { authorizationUrl: entry, redirectUri, state };
  }

  /**
   * Finishes a sign-in on the address the provider returned to: the checks,
   * the exchange, the saved credential, and the access token.
   */
  async completeLogin(
    profile: BridgeLoginProfile,
    returnedAddress: string,
  ): Promise<string> {
    const profileId = loginProfileId(profile);
    const attempt = await this.attempts.read(profileId);
    if (!attempt) throw new Error("bridge_auth_login_missing");
    const currentGeneration = this.generations.get(profileId);
    if (
      currentGeneration !== undefined &&
      currentGeneration !== attempt.generation
    ) {
      throw new Error("bridge_auth_login_canceled");
    }
    if (this.now() - attempt.startedAtMs > ATTEMPT_LIFETIME_MS) {
      await this.attempts.delete(profileId);
      throw new Error("bridge_auth_browser_expired");
    }
    if (
      attempt.issuer !== profile.issuer ||
      attempt.clientId !== profile.clientId
    ) {
      throw new Error("bridge_auth_invalid_callback");
    }
    const returned = new URL(returnedAddress);
    const params = returned.searchParams;
    if (
      returnedAddress.split("?")[0] !== attempt.redirectUri ||
      returned.hash ||
      params.getAll("state").length !== 1 ||
      params.get("state") !== attempt.state ||
      params.has("error") ||
      params.getAll("code").length !== 1 ||
      !params.get("code") ||
      (params.has("iss") &&
        (params.getAll("iss").length !== 1 ||
          params.get("iss") !== attempt.issuer))
    ) {
      throw new Error("bridge_auth_invalid_callback");
    }
    const generation = attempt.generation;
    const response = await this.fetchImpl(attempt.tokenEndpoint, {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/x-www-form-urlencoded",
      },
      body: formBody({
        grant_type: "authorization_code",
        code: params.get("code") ?? "",
        redirect_uri: attempt.redirectUri,
        client_id: attempt.clientId,
        code_verifier: attempt.verifier,
      }),
    });
    if (!response.ok) throw new Error("bridge_auth_token_exchange_failed");
    const credential = this.credentialFromResponse(
      await readJson(response),
      attempt.tokenEndpoint,
      attempt.clientId,
      attempt.issuer,
    );
    if ((this.generations.get(profileId) ?? generation) !== generation) {
      throw new Error("bridge_auth_login_canceled");
    }
    credential.scope ??= attempt.scopes.join(" ");
    if (
      !tokenMatchesBridgeProfile(
        credential.accessToken,
        profile,
        credential.scope,
      )
    ) {
      throw new Error("bridge_auth_profile_mismatch");
    }
    // The account's name and subject, when the provider tells them.
    if (attempt.userinfoEndpoint) {
      try {
        const info = await this.fetchImpl(attempt.userinfoEndpoint, {
          headers: { Authorization: `Bearer ${credential.accessToken}` },
        });
        if (info.ok) {
          const claims = await readJson(info);
          credential.subject = text(claims.sub);
          credential.name = [
            claims.name,
            claims.preferred_username,
            claims.email,
          ]
            .map(text)
            .find((value): value is string => value !== undefined);
        }
      } catch {
        // Not needed to sign in.
      }
    }
    await this.mutate(profileId, async () => {
      if ((this.generations.get(profileId) ?? generation) === generation) {
        await this.credentials.write(profileId, credential);
        await this.saveHistory(profileId, {
          subject: credential.subject,
          name: credential.name,
        });
        await this.attempts.delete(profileId);
      }
    });
    if ((this.generations.get(profileId) ?? generation) !== generation) {
      throw new Error("bridge_auth_login_canceled");
    }
    this.changed();
    return credential.accessToken;
  }

  /**
   * Opens the sign-in page of a request that `beginLogin` built. The host's
   * redirect decides how it opens; nothing waits here.
   */
  async openAuthorization(request: BridgeLoginRequest): Promise<void> {
    await this.redirectHandler.open(request.authorizationUrl);
  }

  /**
   * A sign-in in one call, for a host whose receiver waits for the return.
   */
  async login(
    profile: BridgeLoginProfile,
    options: LoginOptions,
  ): Promise<string> {
    const waitForCallback = this.redirectHandler.waitForCallback;
    if (!waitForCallback) throw new Error("bridge_auth_no_return_receiver");
    if (this.loginActive) throw new Error("bridge_auth_login_in_progress");
    this.loginActive = true;
    try {
      const request = await this.beginLogin(profile, options);
      const controller = new AbortController();
      const timer = setTimeout(
        () => controller.abort(),
        options.timeoutMs ?? LOGIN_TIMEOUT_MS,
      );
      try {
        await this.openAuthorization(request);
        const returned = await waitForCallback.call(
          this.redirectHandler,
          request.redirectUri,
          controller.signal,
        );
        return await this.completeLogin(profile, returned);
      } catch (error) {
        if (controller.signal.aborted)
          throw new Error("bridge_auth_browser_expired");
        throw error;
      } finally {
        clearTimeout(timer);
      }
    } finally {
      this.loginActive = false;
    }
  }

  /** Drops a sign-in under way: a return that comes afterwards is refused. */
  async cancelLogin(profile: BridgeLoginProfile): Promise<void> {
    const profileId = loginProfileId(profile);
    this.generations.set(profileId, (this.generations.get(profileId) ?? 0) + 1);
    await this.mutate(profileId, () => this.attempts.delete(profileId));
  }

  /** Forgets the bridge's account. */
  async logout(bridgeUrl: string): Promise<void> {
    const descriptor = await this.discover(bridgeUrl);
    if (descriptor.authentication.mode === "oidc") {
      await this.logoutProfile(bridgeLoginProfile(descriptor));
    }
  }

  /** Forgets an account. */
  async logoutProfile(profile: BridgeLoginProfile): Promise<void> {
    const profileId = loginProfileId(profile);
    this.generations.set(profileId, (this.generations.get(profileId) ?? 0) + 1);
    await this.mutate(profileId, async () => {
      await this.credentials.delete(profileId);
      // The sign-in under way stays: its generation now differs, so a return
      // that comes is refused as canceled, until it is replaced or expires.
      await this.saveHistory(profileId, null);
    });
    this.changed();
  }

  /** Whether an account is signed in, as the last check found it. */
  async accountStatus(bridgeUrl: string): Promise<BridgeAccountStatus> {
    const descriptor = await this.discover(bridgeUrl);
    if (descriptor.authentication.mode !== "oidc")
      return { state: "signed_out" };
    return this.profileAccountStatus(bridgeLoginProfile(descriptor));
  }

  async profileAccountStatus(
    profile: BridgeLoginProfile,
  ): Promise<BridgeAccountStatus> {
    try {
      const token = await this.getProfileAccessToken(profile);
      if (!token) return { state: "signed_out" };
      const saved = await this.credentials.read(loginProfileId(profile));
      return {
        state: "signed_in",
        name: saved?.name,
        subject: saved?.subject,
      };
    } catch {
      return { state: "unavailable" };
    }
  }

  private credentialFromResponse(
    payload: Record<string, unknown>,
    tokenEndpoint: string,
    clientId: string,
    issuer: string,
    previousRefreshToken?: string,
  ): StoredBridgeCredential {
    const accessToken = payload.access_token;
    const refreshToken = payload.refresh_token ?? previousRefreshToken;
    if (typeof accessToken !== "string" || typeof refreshToken !== "string") {
      throw new Error("bridge_auth_token_response_incomplete");
    }
    const now = this.now();
    return {
      accessToken,
      refreshToken,
      obtainedAtMs: now,
      expiresAtMs:
        now +
        (typeof payload.expires_in === "number" ? payload.expires_in : 600) *
          1000,
      tokenEndpoint,
      clientId,
      issuer,
      scope: text(payload.scope),
    };
  }

  private async refresh(
    profileId: string,
    credential: StoredBridgeCredential,
    generation: number,
  ): Promise<string | null> {
    let response: Response;
    try {
      response = await this.fetchImpl(credential.tokenEndpoint, {
        method: "POST",
        headers: {
          Accept: "application/json",
          "Content-Type": "application/x-www-form-urlencoded",
        },
        body: formBody({
          grant_type: "refresh_token",
          refresh_token: credential.refreshToken,
          client_id: credential.clientId,
        }),
      });
    } catch {
      if (credential.expiresAtMs > this.now()) return credential.accessToken;
      throw new Error("bridge_auth_provider_unavailable");
    }
    if (!response.ok) {
      const payload: Record<string, unknown> = await readJson(response).catch(
        () => ({}),
      );
      if (response.status === 400 && payload.error === "invalid_grant") {
        if ((this.generations.get(profileId) ?? 0) === generation) {
          await this.mutate(profileId, async () => {
            if ((this.generations.get(profileId) ?? 0) === generation) {
              await this.saveHistory(
                profileId,
                (await this.history(profileId)) ?? {},
              );
              await this.credentials.delete(profileId);
            }
          });
          this.changed();
        }
        return null;
      }
      if (credential.expiresAtMs > this.now()) return credential.accessToken;
      throw new Error("bridge_auth_provider_unavailable");
    }
    const payload = await readJson(response);
    const refreshed = this.credentialFromResponse(
      payload,
      credential.tokenEndpoint,
      credential.clientId,
      credential.issuer,
      credential.refreshToken,
    );
    if ((this.generations.get(profileId) ?? 0) !== generation) return null;
    await this.mutate(profileId, async () => {
      if ((this.generations.get(profileId) ?? 0) === generation) {
        await this.credentials.write(profileId, {
          ...refreshed,
          name: credential.name,
          subject: credential.subject,
          scope: refreshed.scope ?? credential.scope,
        });
      }
    });
    if ((this.generations.get(profileId) ?? 0) !== generation) return null;
    this.changed();
    return refreshed.accessToken;
  }
}
