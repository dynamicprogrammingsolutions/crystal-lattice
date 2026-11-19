import { Linking } from 'react-native';
import * as Keychain from 'react-native-keychain';
import {
  discoverBridgeAuthentication,
  type BridgeAuthenticationDescriptor,
} from '@crystal-lattice/frontend-sdk';

export const DEFAULT_BRIDGE_URL =
  'https://crystal-bridge.dynamicprogrammingsolutions.com';

interface StoredBridgeCredential {
  accessToken: string;
  refreshToken: string;
  expiresAtMs: number;
  tokenEndpoint: string;
  clientId: string;
  issuer: string;
}

export interface BridgeSecureCredentialStore {
  read(profileId: string): Promise<StoredBridgeCredential | null>;
  write(profileId: string, credential: StoredBridgeCredential): Promise<void>;
  delete(profileId: string): Promise<void>;
}

interface MobileBridgeAuthOptions {
  fetchImpl?: typeof fetch;
  openUrl?: (url: string) => Promise<unknown>;
  store?: BridgeSecureCredentialStore;
  sleep?: (milliseconds: number) => Promise<void>;
}

function profileId(descriptor: BridgeAuthenticationDescriptor): string {
  const authentication = descriptor.authentication;
  return authentication.mode === 'oidc'
    ? `${authentication.issuer}|${authentication.client_id}`
    : authentication.mode;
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
    try {
      const parsed = JSON.parse(result.password);
      return parsed && typeof parsed === 'object'
        ? (parsed as StoredBridgeCredential)
        : null;
    } catch {
      return null;
    }
  }

  async write(
    profile: string,
    credential: StoredBridgeCredential,
  ): Promise<void> {
    await Keychain.setGenericPassword(profile, JSON.stringify(credential), {
      service: profileService(profile),
      accessible: Keychain.ACCESSIBLE.AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY,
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
        `${encodeURIComponent(key)}=${encodeURIComponent(value)}`,
    )
    .join('&');
}

async function readJson(response: Response): Promise<Record<string, any>> {
  const text = await response.text();
  const payload = text ? JSON.parse(text) : {};
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) {
    throw new Error('bridge_auth_invalid_response');
  }
  return payload;
}

export class MobileBridgeAuthManager {
  private readonly fetchImpl: typeof fetch;
  private readonly openUrl: (url: string) => Promise<unknown>;
  private readonly store: BridgeSecureCredentialStore;
  private readonly sleep: (milliseconds: number) => Promise<void>;
  private readonly descriptors = new Map<
    string,
    BridgeAuthenticationDescriptor
  >();
  private readonly refreshes = new Map<string, Promise<string | null>>();

  constructor(options: MobileBridgeAuthOptions = {}) {
    this.fetchImpl = options.fetchImpl ?? fetch;
    this.openUrl = options.openUrl ?? Linking.openURL;
    this.store = options.store ?? new KeychainBridgeCredentialStore();
    this.sleep =
      options.sleep ??
      ((milliseconds) =>
        new Promise((resolve) => setTimeout(resolve, milliseconds)));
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
    if (descriptor.authentication.mode !== 'oidc') return null;
    const profile = profileId(descriptor);
    const credential = await this.store.read(profile);
    if (!credential) return null;
    if (credential.expiresAtMs > Date.now() + 60_000) {
      return credential.accessToken;
    }
    const inFlight = this.refreshes.get(profile);
    if (inFlight) return await inFlight;
    const refresh = this.refresh(profile, credential);
    this.refreshes.set(profile, refresh);
    try {
      return await refresh;
    } finally {
      this.refreshes.delete(profile);
    }
  }

  async login(bridgeUrl: string): Promise<string> {
    const descriptor =
      this.descriptors.get(bridgeUrl) ?? (await this.discover(bridgeUrl));
    const authentication = descriptor.authentication;
    if (authentication.mode !== 'oidc') {
      throw new Error('bridge_auth_oidc_not_enabled');
    }
    if (!authentication.flows.device_authorization) {
      throw new Error('bridge_auth_device_flow_unavailable');
    }
    const discoveryResponse = await this.fetchImpl(
      `${authentication.issuer.replace(/\/$/, '')}/.well-known/openid-configuration`,
      { headers: { Accept: 'application/json' } },
    );
    if (!discoveryResponse.ok) throw new Error('bridge_auth_discovery_failed');
    const discovery = await readJson(discoveryResponse);
    const deviceEndpoint = discovery.device_authorization_endpoint;
    const tokenEndpoint = discovery.token_endpoint;
    if (
      typeof deviceEndpoint !== 'string' ||
      typeof tokenEndpoint !== 'string'
    ) {
      throw new Error('bridge_auth_device_flow_unavailable');
    }
    const deviceResponse = await this.fetchImpl(deviceEndpoint, {
      method: 'POST',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/x-www-form-urlencoded',
      },
      body: formBody({
        client_id: authentication.client_id,
        scope: authentication.scopes.join(' '),
      }),
    });
    if (!deviceResponse.ok) throw new Error('bridge_auth_device_start_failed');
    const device = await readJson(deviceResponse);
    if (
      typeof device.device_code !== 'string' ||
      typeof device.verification_uri !== 'string'
    ) {
      throw new Error('bridge_auth_invalid_device_response');
    }
    const verificationUrl =
      typeof device.verification_uri_complete === 'string'
        ? device.verification_uri_complete
        : device.verification_uri;
    await this.openUrl(verificationUrl);
    const expiresAtMs =
      Date.now() +
      (typeof device.expires_in === 'number' ? device.expires_in : 600) * 1000;
    let intervalMs =
      (typeof device.interval === 'number' ? device.interval : 5) * 1000;

    while (Date.now() < expiresAtMs) {
      await this.sleep(intervalMs);
      const tokenResponse = await this.fetchImpl(tokenEndpoint, {
        method: 'POST',
        headers: {
          Accept: 'application/json',
          'Content-Type': 'application/x-www-form-urlencoded',
        },
        body: formBody({
          grant_type: 'urn:ietf:params:oauth:grant-type:device_code',
          device_code: device.device_code,
          client_id: authentication.client_id,
        }),
      });
      const payload = await readJson(tokenResponse);
      if (!tokenResponse.ok) {
        if (payload.error === 'authorization_pending') continue;
        if (payload.error === 'slow_down') {
          intervalMs += 5_000;
          continue;
        }
        throw new Error(
          typeof payload.error === 'string'
            ? `bridge_auth_${payload.error}`
            : 'bridge_auth_token_exchange_failed',
        );
      }
      const credential = this.credentialFromResponse(
        payload,
        tokenEndpoint,
        authentication.client_id,
        authentication.issuer,
      );
      await this.store.write(profileId(descriptor), credential);
      return credential.accessToken;
    }
    throw new Error('bridge_auth_device_code_expired');
  }

  async logout(bridgeUrl: string): Promise<void> {
    const descriptor =
      this.descriptors.get(bridgeUrl) ?? (await this.discover(bridgeUrl));
    await this.store.delete(profileId(descriptor));
  }

  private async refresh(
    profile: string,
    credential: StoredBridgeCredential,
  ): Promise<string | null> {
    const response = await this.fetchImpl(credential.tokenEndpoint, {
      method: 'POST',
      headers: {
        Accept: 'application/json',
        'Content-Type': 'application/x-www-form-urlencoded',
      },
      body: formBody({
        grant_type: 'refresh_token',
        refresh_token: credential.refreshToken,
        client_id: credential.clientId,
      }),
    });
    if (!response.ok) {
      await this.store.delete(profile);
      return null;
    }
    const payload = await readJson(response);
    const refreshed = this.credentialFromResponse(
      payload,
      credential.tokenEndpoint,
      credential.clientId,
      credential.issuer,
      credential.refreshToken,
    );
    await this.store.write(profile, refreshed);
    return refreshed.accessToken;
  }

  private credentialFromResponse(
    payload: Record<string, any>,
    tokenEndpoint: string,
    clientId: string,
    issuer: string,
    previousRefreshToken?: string,
  ): StoredBridgeCredential {
    const accessToken = payload.access_token;
    const refreshToken = payload.refresh_token ?? previousRefreshToken;
    if (
      typeof accessToken !== 'string' ||
      typeof refreshToken !== 'string'
    ) {
      throw new Error('bridge_auth_token_response_incomplete');
    }
    return {
      accessToken,
      refreshToken,
      expiresAtMs:
        Date.now() +
        (typeof payload.expires_in === 'number' ? payload.expires_in : 600) *
          1000,
      tokenEndpoint,
      clientId,
      issuer,
    };
  }
}