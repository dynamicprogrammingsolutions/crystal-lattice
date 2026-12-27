import { bridgeBrowser, createBridgePkce } from "./bridgeBrowser";
import * as Keychain from "react-native-keychain";
import {
  discoverBridgeAuthentication,
  type BridgeAuthenticationDescriptor,
  type BridgeConnectionRecord,
} from "@crystal-lattice/frontend-sdk";
import { bridgeTokenClaims, loginProfileId, tokenMatchesBridgeProfile, type BridgeLoginProfile } from "./accountProfileSettings";

export const DEFAULT_BRIDGE_URL =
  "https://bridgedemo.crystallattice.dev";

interface StoredBridgeCredential {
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

interface LoginHistory { subject?: string; name?: string }

export interface BridgeSecureCredentialStore {
  read(profileId: string): Promise<StoredBridgeCredential | null>;
  write(profileId: string, credential: StoredBridgeCredential): Promise<void>;
  delete(profileId: string): Promise<void>;
  readHistory?(profileId: string): Promise<LoginHistory | null>;
  writeHistory?(profileId: string, value: LoginHistory | null): Promise<void>;
}

interface MobileBridgeAuthOptions {
  fetchImpl?: typeof fetch;
  browser?: typeof bridgeBrowser;
  pkce?: typeof createBridgePkce;
  store?: BridgeSecureCredentialStore;
}

function descriptorProfile(descriptor: BridgeAuthenticationDescriptor): BridgeLoginProfile {
  const authentication = descriptor.authentication;
  if (authentication.mode !== "oidc") throw new Error("bridge_auth_oidc_not_enabled");
  if (!authentication.flows.authorization_code_pkce) throw new Error("bridge_auth_pkce_unavailable");
  return {
    issuer: authentication.issuer, clientId: authentication.client_id,
    scopes: authentication.scopes, audience: authentication.audience,
  };
}

function profileService(profile: string): string {
  let hash = 2166136261;
  for (let index = 0; index < profile.length; index += 1) {
    hash ^= profile.charCodeAt(index);
    hash = Math.imul(hash, 16777619);
  }
  return `com.dynamicprogrammingsolutions.crystallattice.bridge.${(
    hash >>> 0
  ).toString(16)}`;
}

class KeychainBridgeCredentialStore implements BridgeSecureCredentialStore {
  async read(profile: string): Promise<StoredBridgeCredential | null> {
    const result = await Keychain.getGenericPassword({
      service: profileService(profile),
    });
    if (!result) return null;
    if (result.username !== profile) return null;
    try {
      const parsed = JSON.parse(result.password);
      return parsed && typeof parsed === "object"
        ? (parsed as StoredBridgeCredential)
        : null;
    } catch {
      return null;
    }
  }

  async write(
    profile: string,
    credential: StoredBridgeCredential
  ): Promise<void> {
    await Keychain.setGenericPassword(profile, JSON.stringify(credential), {
      service: profileService(profile),
      accessible: Keychain.ACCESSIBLE.AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY,
    });
  }

  async readHistory(profile: string): Promise<LoginHistory | null> {
    const result = await Keychain.getGenericPassword({service: profileService(profile + ":history")});
    if (!result || result.username !== profile) return null;
    try { return JSON.parse(result.password); } catch { return null; }
  }
  async writeHistory(profile: string, history: LoginHistory | null): Promise<void> {
    const service = profileService(profile + ":history");
    if (!history) { await Keychain.resetGenericPassword({service}); return; }
    await Keychain.setGenericPassword(profile, JSON.stringify(history), {
      service, accessible: Keychain.ACCESSIBLE.AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY,
    });
  }

  async delete(profile: string): Promise<void> {
    await Keychain.resetGenericPassword({ service: profileService(profile) });
  }
}

function formBody(values: Record<string, string>): string {
  return Object.entries(values)
    .map(
      ([key, value]) =>
        `${encodeURIComponent(key)}=${encodeURIComponent(value)}`
    )
    .join("&");
}

async function readJson(response: Response): Promise<Record<string, any>> {
  const text = await response.text();
  let payload: Record<string, any>;
  try { payload = text ? JSON.parse(text) : {}; }
  catch { throw new Error("bridge_auth_invalid_response"); }
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    throw new Error("bridge_auth_invalid_response");
  }
  return payload;
}

export class MobileBridgeAuthManager {
  private readonly fetchImpl: typeof fetch;
  private readonly browser: typeof bridgeBrowser;
  private readonly pkce: typeof createBridgePkce;
  private loginActive = false;
  private readonly mismatches = new Map<string, { profile: string; subject?: string }>();
  private readonly histories = new Map<string, LoginHistory | null>();
  private readonly store: BridgeSecureCredentialStore;
  private readonly descriptors = new Map<
    string,
    BridgeAuthenticationDescriptor
  >();
  private readonly refreshes = new Map<string, Promise<string | null>>();
  private readonly generations = new Map<string, number>();
  private readonly listeners = new Set<() => void>();
  private readonly mutations = new Map<string, Promise<void>>();

  constructor(options: MobileBridgeAuthOptions = {}) {
    this.fetchImpl = options.fetchImpl ?? fetch;
    this.browser = options.browser ?? bridgeBrowser;
    this.pkce = options.pkce ?? createBridgePkce;
    this.store = options.store ?? new KeychainBridgeCredentialStore();
  }

  private async history(profile: string): Promise<LoginHistory | null> {
    const saved = await this.store.read(profile);
    if (saved) {
      const claims = bridgeTokenClaims(saved.accessToken);
      return {subject: saved.subject ?? (claims?.iss === saved.issuer ? claims.sub : undefined), name: saved.name ?? claims?.preferred_username ?? claims?.name};
    }
    return this.store.readHistory ? this.store.readHistory(profile) : this.histories.get(profile) ?? null;
  }

  private async saveHistory(profile: string, value: LoginHistory | null): Promise<void> {
    this.histories.set(profile, value);
    await this.store.writeHistory?.(profile, value);
  }

  private async freshUrl(target: URL): Promise<string> {
    if (target.pathname !== "/application/o/authorize/") {
      target.searchParams.set("prompt", "login consent");
      return target.href;
    }
    const response = await this.fetchImpl(target.origin + "/api/v3/core/brands/current/");
    if (!response.ok) throw new Error("bridge_auth_user_switch_flow_required");
    const brand = await readJson(response);
    if (typeof brand.flow_user_switch !== "string" || !/^[a-zA-Z0-9_-]+$/.test(brand.flow_user_switch)) {
      throw new Error("bridge_auth_user_switch_flow_required");
    }
    const entry = new URL(`/if/flow/${brand.flow_user_switch}/`, target.origin);
    entry.searchParams.set("next", target.pathname + target.search);
    return entry.href;
  }

  subscribe(listener: () => void): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  private changed() {
    for (const listener of this.listeners) listener();
  }

  private async mutate(profile: string, operation: () => Promise<void>): Promise<void> {
    const pending = (this.mutations.get(profile) ?? Promise.resolve())
      .catch(() => {}).then(operation);
    this.mutations.set(profile, pending);
    try { await pending; }
    finally {
      if (this.mutations.get(profile) === pending) this.mutations.delete(profile);
    }
  }

  async bridgeProfile(bridgeUrl: string): Promise<BridgeLoginProfile | null> {
    const descriptor = this.descriptors.get(bridgeUrl) ?? await this.discover(bridgeUrl);
    return descriptor.authentication.mode === "oidc" ? descriptorProfile(descriptor) : null;
  }

  async discover(bridgeUrl: string): Promise<BridgeAuthenticationDescriptor> {
    const descriptor = await discoverBridgeAuthentication({
      bridgeUrl,
      fetchImpl: this.fetchImpl,
    });
    this.descriptors.set(bridgeUrl, descriptor);
    return descriptor;
  }

  async getAccessToken(bridgeUrl: string): Promise<string | null> {
    const descriptor =
      this.descriptors.get(bridgeUrl) ?? (await this.discover(bridgeUrl));
    if (descriptor.authentication.mode !== "oidc") return null;
    return this.getProfileAccessToken(descriptorProfile(descriptor));
  }

  // The issuer and subject are routing hints only. The bridge verifies
  // the grant and pairing before we save ownership on a legacy record.
  async connectionAccess(url: string, record?: BridgeConnectionRecord) {
    const profile = await this.bridgeProfile(url);
    if (!profile) {
      if (record?.authenticationSubject) throw new Error("account_mismatch");
      return { token: null, owner: undefined };
    }
    const key = loginProfileId(profile);
    const token = await this.getProfileAccessToken(profile);
    if (!token) throw new Error("bridge_auth_login_required");
    const claims = bridgeTokenClaims(token);
    const saved = claims?.sub ? null : await this.store.read(key);
    const subject = claims?.iss === profile.issuer && typeof claims.sub === "string"
      ? claims.sub : saved?.accessToken === token ? saved.subject : undefined;
    const owner = { authenticationProfileId: key, authenticationSubject: subject };
    if (record) {
      const denied = this.mismatches.get(record.id);
      if ((record.authenticationSubject && (record.authenticationProfileId !== key || record.authenticationSubject !== subject)) ||
          (denied && denied.profile === key && denied.subject === subject)) {
        throw new Error("account_mismatch");
      }
    }
    return { token, owner };
  }

  rememberMismatch(id: string, owner?: Pick<BridgeConnectionRecord, "authenticationProfileId" | "authenticationSubject">) {
    if (owner?.authenticationProfileId) {
      this.mismatches.set(id, {profile: owner.authenticationProfileId, subject: owner.authenticationSubject});
    }
  }

  async switchAccount(url: string) {
    const profile = await this.bridgeProfile(url);
    if (!profile) throw new Error("bridge_auth_oidc_not_enabled");
    return this.loginProfile(profile, true);
  }

  async getProfileAccessToken(settings: BridgeLoginProfile): Promise<string | null> {
    const profile = loginProfileId(settings);
    const readGeneration = this.generations.get(profile) ?? 0;
    await this.mutations.get(profile);
    const credential = await this.store.read(profile);
    if ((this.generations.get(profile) ?? 0) !== readGeneration) return null;
    if (!credential) return null;
    if (credential.issuer !== settings.issuer || credential.clientId !== settings.clientId) return null;
    const margin = credential.obtainedAtMs == null ? 60_000 :
      Math.min(60_000, Math.max(1000, (credential.expiresAtMs - credential.obtainedAtMs) / 5));
    if (credential.expiresAtMs > Date.now() + margin) {
      return tokenMatchesBridgeProfile(credential.accessToken, settings, credential.scope)
        ? credential.accessToken : null;
    }
    const inFlight = this.refreshes.get(profile);
    const refresh = inFlight ?? this.refresh(profile, credential, readGeneration);
    if (!inFlight) this.refreshes.set(profile, refresh);
    try {
      const token = await refresh;
      if (!token) return null;
      const current = await this.store.read(profile);
      if (current?.accessToken !== token || (this.generations.get(profile) ?? 0) !== readGeneration) return null;
      return tokenMatchesBridgeProfile(token, settings, current.scope) ? token : null;
    } finally {
      if (this.refreshes.get(profile) === refresh) this.refreshes.delete(profile);
    }
  }

  async login(bridgeUrl: string): Promise<string> {
    const profile = await this.bridgeProfile(bridgeUrl);
    if (!profile) throw new Error("bridge_auth_oidc_not_enabled");
    return this.loginProfile(profile);
  }

  async loginProfile(settings: BridgeLoginProfile, switchAccount = false): Promise<string> {
    if (this.loginActive) throw new Error("bridge_auth_login_in_progress");
    this.loginActive = true;
    try {
      return await this.browserLogin(settings, switchAccount);
    } finally {
      this.loginActive = false;
    }
  }

  private async browserLogin(settings: BridgeLoginProfile, switchAccount: boolean): Promise<string> {
    const authentication = {
      issuer: settings.issuer, client_id: settings.clientId, scopes: settings.scopes,
    };
    const profile = loginProfileId(settings);
    const generation = (this.generations.get(profile) ?? 0) + 1;
    this.generations.set(profile, generation);
    await this.mutations.get(profile);
    const previous = switchAccount ? null : await this.history(profile);
    if (this.generations.get(profile) !== generation) throw new Error("bridge_auth_login_canceled");
    const httpsEndpoint = (value: unknown) => {
      if (typeof value !== "string")
        throw new Error("bridge_auth_invalid_endpoint");
      const url = new URL(value);
      if (url.protocol !== "https:" || url.username || url.password || url.hash)
        throw new Error("bridge_auth_invalid_endpoint");
      return url;
    };
    httpsEndpoint(authentication.issuer);
    const discoveryResponse = await this.fetchImpl(
      `${authentication.issuer.replace(
        /\/$/,
        ""
      )}/.well-known/openid-configuration`
    );
    if (!discoveryResponse.ok) throw new Error("bridge_auth_discovery_failed");
    const discovery = await readJson(discoveryResponse);
    if (discovery.issuer !== authentication.issuer)
      throw new Error("bridge_auth_issuer_mismatch");
    const authorizationUrl = httpsEndpoint(discovery.authorization_endpoint);
    const tokenEndpoint = httpsEndpoint(discovery.token_endpoint).href;
    const { verifier, challenge, state } = await this.pkce();
    // Build the provider entry point before presenting the native browser.
    for (const [key, value] of Object.entries({
      client_id: authentication.client_id, scope: authentication.scopes.join(" "),
      response_type: "code", state, code_challenge: challenge, code_challenge_method: "S256",
      redirect_uri: "crystal-lattice://bridge-auth/callback",
    })) authorizationUrl.searchParams.set(key, value);
    // Authentik decides whether this request reused a browser session.
    if (authorizationUrl.pathname !== "/application/o/authorize/") {
      authorizationUrl.searchParams.set("prompt", "consent");
    }
    const entry = previous ? authorizationUrl.href : await this.freshUrl(authorizationUrl);
    const { redirect, callback } = await this.browser(redirectUri => {
      if (redirectUri !== authorizationUrl.searchParams.get("redirect_uri")) throw new Error("bridge_auth_invalid_callback");
      return entry;
    });
    const url = new URL(callback);
    const params = url.searchParams;
    if (
      callback.split("?")[0] !== redirect ||
      callback.includes("#") ||
      params.getAll("state").length !== 1 ||
      params.get("state") !== state ||
      (params.has("iss") &&
        (params.getAll("iss").length !== 1 ||
          params.get("iss") !== authentication.issuer))
    )
      throw new Error("bridge_auth_invalid_callback");
    if (this.generations.get(profile) !== generation) throw new Error("bridge_auth_login_canceled");
    if (params.getAll("error").length === 1 && params.get("error") && !params.has("code")) {
      throw new Error(params.get("error") === "access_denied" ? "bridge_auth_access_denied" : "bridge_auth_login_failed");
    }
    if (params.has("error") || params.getAll("code").length !== 1 || !params.get("code")) {
      throw new Error("bridge_auth_invalid_callback");
    }
    const response = await this.fetchImpl(tokenEndpoint, {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/x-www-form-urlencoded",
      },
      body: formBody({
        grant_type: "authorization_code",
        code: params.get("code")!,
        redirect_uri: redirect,
        client_id: authentication.client_id,
        code_verifier: verifier,
      }),
    });
    if (!response.ok) throw new Error("bridge_auth_token_exchange_failed");
    const credential = this.credentialFromResponse(
      await readJson(response),
      tokenEndpoint,
      authentication.client_id,
      authentication.issuer
    );
    if (this.generations.get(profile) !== generation) throw new Error("bridge_auth_login_canceled");
    credential.scope ??= settings.scopes.join(" ");
    if (!tokenMatchesBridgeProfile(credential.accessToken, settings, credential.scope)) {
      throw new Error("bridge_auth_profile_mismatch");
    }
    if (typeof discovery.userinfo_endpoint === "string") {
      const endpoint = httpsEndpoint(discovery.userinfo_endpoint).href;
      try {
        const infoResponse = await this.fetchImpl(endpoint, {
          headers: { Authorization: `Bearer ${credential.accessToken}` },
        });
        if (infoResponse.ok) {
          const info = await readJson(infoResponse);
          credential.subject = typeof info.sub === "string" ? info.sub : undefined;
          credential.name = [info.name, info.preferred_username, info.email]
            .find(value => typeof value === "string" && value.length > 0);
        }
      } catch {}
    }
    if (this.generations.get(profile) !== generation) throw new Error("bridge_auth_login_canceled");
    await this.mutate(profile, async () => {
      if (this.generations.get(profile) === generation) {
        await this.store.write(profile, credential);
        await this.saveHistory(profile, {subject: credential.subject, name: credential.name});
      }
    });
    if (this.generations.get(profile) !== generation) throw new Error("bridge_auth_login_canceled");
    for (const [id, rejected] of this.mismatches) {
      if (rejected.profile === profile && !rejected.subject) this.mismatches.delete(id);
    }
    this.changed();
    return credential.accessToken;
  }

  async logout(bridgeUrl: string): Promise<void> {
    const descriptor =
      this.descriptors.get(bridgeUrl) ?? (await this.discover(bridgeUrl));
    if (descriptor.authentication.mode === "oidc") await this.logoutProfile(descriptorProfile(descriptor));
  }

  async logoutProfile(settings: BridgeLoginProfile): Promise<void> {
    const profile = loginProfileId(settings);
    this.generations.set(profile, (this.generations.get(profile) ?? 0) + 1);
    await this.mutate(profile, async () => {
      await this.store.delete(profile);
      await this.saveHistory(profile, null);
    });
    this.changed();
  }

  async accountStatus(settings: BridgeLoginProfile): Promise<{
    state: "signed_out" | "signed_in" | "unavailable"; name?: string;
  }> {
    try {
      const token = await this.getProfileAccessToken(settings);
      if (!token) return { state: "signed_out" };
      return { state: "signed_in", name: (await this.store.read(loginProfileId(settings)))?.name };
    } catch {
      return { state: "unavailable" };
    }
  }

  private async refresh(
    profile: string,
    credential: StoredBridgeCredential,
    generation: number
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
      if (credential.expiresAtMs > Date.now()) return credential.accessToken;
      throw new Error("bridge_auth_provider_unavailable");
    }
    if (!response.ok) {
      const payload: Record<string, any> = await readJson(response).catch(() => ({}));
      if (response.status === 400 && payload.error === "invalid_grant") {
        if ((this.generations.get(profile) ?? 0) === generation) {
          await this.mutate(profile, async () => {
            if ((this.generations.get(profile) ?? 0) === generation) {
              await this.saveHistory(profile, (await this.history(profile)) ?? {});
              await this.store.delete(profile);
            }
          });
          this.changed();
        }
        return null;
      }
      if (credential.expiresAtMs > Date.now()) return credential.accessToken;
      throw new Error("bridge_auth_provider_unavailable");
    }
    const payload = await readJson(response);
    const refreshed = this.credentialFromResponse(
      payload,
      credential.tokenEndpoint,
      credential.clientId,
      credential.issuer,
      credential.refreshToken
    );
    if ((this.generations.get(profile) ?? 0) !== generation) return null;
    await this.mutate(profile, async () => {
      if ((this.generations.get(profile) ?? 0) === generation) {
        await this.store.write(profile, {
          ...refreshed, name: credential.name, subject: credential.subject, scope: refreshed.scope ?? credential.scope,
        });
      }
    });
    if ((this.generations.get(profile) ?? 0) !== generation) return null;
    this.changed();
    return refreshed.accessToken;
  }

  private credentialFromResponse(
    payload: Record<string, any>,
    tokenEndpoint: string,
    clientId: string,
    issuer: string,
    previousRefreshToken?: string
  ): StoredBridgeCredential {
    const accessToken = payload.access_token;
    const refreshToken = payload.refresh_token ?? previousRefreshToken;
    if (typeof accessToken !== "string" || typeof refreshToken !== "string") {
      throw new Error("bridge_auth_token_response_incomplete");
    }
    return {
      accessToken,
      refreshToken,
      obtainedAtMs: Date.now(),
      expiresAtMs:
        Date.now() +
        (typeof payload.expires_in === "number" ? payload.expires_in : 600) *
          1000,
      tokenEndpoint,
      clientId,
      issuer,
      scope: typeof payload.scope === "string" ? payload.scope : undefined,
    };
  }
}
