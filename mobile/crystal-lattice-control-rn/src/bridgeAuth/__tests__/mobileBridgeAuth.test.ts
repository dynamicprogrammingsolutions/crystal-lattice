import {
  MobileBridgeAuthManager,
  type BridgeSecureCredentialStore,
} from '../mobileBridgeAuth';

jest.mock('react-native-keychain', () => ({
  ACCESSIBLE: { AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY: 'device-only' },
  getGenericPassword: jest.fn(),
  setGenericPassword: jest.fn(),
  resetGenericPassword: jest.fn(),
}));

function jsonResponse(payload: Record<string, any>, status = 200): Response {
  return new Response(JSON.stringify(payload), {
    status,
    headers: { 'content-type': 'application/json' },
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

test('global bridge login discovers the provider, opens device authorization, and stores tokens securely', async () => {
  const store = new MemoryStore();
  const openUrl = jest.fn(async () => undefined);
  let tokenPollCount = 0;
  const fetchImpl = jest.fn(async (url: string | URL | Request) => {
    const value = String(url);
    if (value.endsWith('/bridge/v1/capabilities')) {
      return jsonResponse({
        protocol_version: 1,
        authentication: {
          version: 1,
          path: '/bridge/v1/authentication',
        },
      });
    }
    if (value.endsWith('/bridge/v1/authentication')) {
      return jsonResponse({
        version: 1,
        authentication: {
          mode: 'oidc',
          provider: 'oidc',
          issuer: 'https://auth.example/application/o/bridge/',
          client_id: 'public-client',
          audience: 'bridge-api',
          scopes: ['openid', 'offline_access'],
          flows: {
            authorization_code_pkce: true,
            device_authorization: true,
          },
        },
        pairing: { mode: 'disabled' },
      });
    }
    if (value.endsWith('/.well-known/openid-configuration')) {
      return jsonResponse({
        device_authorization_endpoint: 'https://auth.example/device',
        token_endpoint: 'https://auth.example/token',
      });
    }
    if (value === 'https://auth.example/device') {
      return jsonResponse({
        device_code: 'device-code',
        verification_uri: 'https://auth.example/activate',
        verification_uri_complete: 'https://auth.example/activate?code=ABCD',
        expires_in: 600,
        interval: 1,
      });
    }
    if (value === 'https://auth.example/token') {
      tokenPollCount += 1;
      if (tokenPollCount === 1) {
        return jsonResponse({ error: 'authorization_pending' }, 400);
      }
      return jsonResponse({
        access_token: 'access-token',
        refresh_token: 'refresh-token',
        expires_in: 600,
      });
    }
    throw new Error(`Unexpected URL ${value}`);
  });
  const manager = new MobileBridgeAuthManager({
    fetchImpl: fetchImpl as unknown as typeof fetch,
    openUrl,
    store,
    sleep: async () => undefined,
  });

  const token = await manager.login('https://bridge.example');

  expect(token).toBe('access-token');
  expect(openUrl).toHaveBeenCalledWith(
    'https://auth.example/activate?code=ABCD',
  );
  expect(await manager.getAccessToken('https://bridge.example')).toBe(
    'access-token',
  );
  expect(store.values.size).toBe(1);
});

test('expired access tokens refresh once and logout removes the profile credential', async () => {
  const store = new MemoryStore();
  const profile =
    'https://auth.example/application/o/bridge/|public-client';
  store.values.set(profile, {
    accessToken: 'expired',
    refreshToken: 'refresh-token',
    expiresAtMs: Date.now() - 1,
    tokenEndpoint: 'https://auth.example/token',
    clientId: 'public-client',
    issuer: 'https://auth.example/application/o/bridge/',
  });
  const fetchImpl = jest.fn(async (url: string | URL | Request) => {
    const value = String(url);
    if (value.endsWith('/bridge/v1/capabilities')) {
      return jsonResponse({
        protocol_version: 1,
        authentication: {
          version: 1,
          path: '/bridge/v1/authentication',
        },
      });
    }
    if (value.endsWith('/bridge/v1/authentication')) {
      return jsonResponse({
        version: 1,
        authentication: {
          mode: 'oidc',
          provider: 'oidc',
          issuer: 'https://auth.example/application/o/bridge/',
          client_id: 'public-client',
          audience: 'bridge-api',
          scopes: ['openid', 'offline_access'],
          flows: {
            authorization_code_pkce: true,
            device_authorization: true,
          },
        },
        pairing: { mode: 'disabled' },
      });
    }
    if (value === 'https://auth.example/token') {
      return jsonResponse({
        access_token: 'refreshed',
        refresh_token: 'rotated-refresh',
        expires_in: 600,
      });
    }
    throw new Error(`Unexpected URL ${value}`);
  });
  const manager = new MobileBridgeAuthManager({
    fetchImpl: fetchImpl as unknown as typeof fetch,
    store,
  });

  expect(await manager.getAccessToken('https://bridge.example')).toBe(
    'refreshed',
  );
  await manager.logout('https://bridge.example');
  expect(store.values.size).toBe(0);
});