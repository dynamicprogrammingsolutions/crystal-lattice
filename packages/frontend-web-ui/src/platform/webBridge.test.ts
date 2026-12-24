import { describe, expect, it, vi } from 'vitest';

import {
  SIGN_IN_RETURN_PATH,
  browserStorage,
  createMemoryKeyValueStorage,
  createWebAttemptStore,
  createWebBridgePlatform,
  createWebCredentialStore,
  createWebRedirect,
  resolveClientId,
  useProviderSession,
} from './webBridge';

const ATTEMPT = {
  verifier: 'v'.repeat(43),
  state: 'state-1',
  redirectUri: 'https://app.test/sign-in/callback',
  issuer: 'https://issuer.test/',
  clientId: 'client',
  scopes: ['openid'],
  audience: 'audience',
  tokenEndpoint: 'https://issuer.test/token',
  userinfoEndpoint: 'https://issuer.test/userinfo',
  generation: 1,
  startedAtMs: 1_700_000_000_000,
};

describe('how a page asks for a first sign-in', () => {
  it("goes straight to the authorization address, without the provider's account API", async () => {
    const calls: string[] = [];
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      calls.push(String(input));
      return new Response(
        JSON.stringify({
          issuer: 'https://issuer.test/',
          authorization_endpoint: 'https://issuer.test/application/o/authorize/',
          token_endpoint: 'https://issuer.test/application/o/token/',
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      );
    });
    try {
      const platform = createWebBridgePlatform('https://bridge.test', {
        durable: createMemoryKeyValueStorage(),
        perTab: createMemoryKeyValueStorage(),
        pkce: async () => ({ verifier: 'v'.repeat(43), challenge: 'c', state: 'state-1' }),
      });
      const request = await platform.login.beginLogin(
        { issuer: 'https://issuer.test/', clientId: 'client', scopes: ['openid'] },
        { redirectUri: platform.returnAddress },
      );
      // The provider's settings document alone: its account API is not asked.
      expect(calls).toEqual(['https://issuer.test/.well-known/openid-configuration']);
      const address = new URL(request.authorizationUrl);
      expect(address.pathname).toBe('/application/o/authorize/');
      expect(address.searchParams.has('prompt')).toBe(false);
      expect(address.searchParams.get('redirect_uri')).toBe(platform.returnAddress);
    } finally {
      fetchMock.mockRestore();
    }
    // The function itself changes nothing.
    const untouched = new URL('https://issuer.test/application/o/authorize/?client_id=c');
    expect(await useProviderSession(untouched)).toBe(untouched.href);
  });
});

describe('the browser stores of a bridge account', () => {
  it('keep a credential per account, and give it back as it was', async () => {
    const storage = createMemoryKeyValueStorage();
    const store = createWebCredentialStore(storage);
    const credential = {
      accessToken: 'access',
      refreshToken: 'refresh',
      expiresAtMs: 2,
      obtainedAtMs: 1,
      tokenEndpoint: 'https://issuer.test/token',
      clientId: 'client',
      issuer: 'https://issuer.test/',
      name: 'Local User',
      subject: 'sub',
      scope: 'openid',
    };
    expect(await store.read('issuer|client')).toBeNull();
    await store.write('issuer|client', credential);
    expect(await store.read('issuer|client')).toEqual(credential);
    expect([...storage.entries.keys()]).toEqual([
      'crystal-lattice:bridge:credential:issuer|client',
    ]);
    await store.delete('issuer|client');
    expect(await store.read('issuer|client')).toBeNull();
  });

  it('forget a credential that is not one any more', async () => {
    const storage = createMemoryKeyValueStorage();
    const store = createWebCredentialStore(storage);
    for (const raw of [
      '{not json',
      'null',
      '[1,2]',
      '{"accessToken":"a"}',
      '{"accessToken":"a","refreshToken":"r"}',
    ]) {
      storage.entries.set('crystal-lattice:bridge:credential:issuer|client', raw);
      expect(await store.read('issuer|client')).toBeNull();
    }
  });

  it('keep the account that signed in before, and let it go', async () => {
    const store = createWebCredentialStore(createMemoryKeyValueStorage());
    await store.writeHistory('issuer|client', { name: 'Local User', subject: 'sub' });
    expect(await store.readHistory('issuer|client')).toEqual({
      name: 'Local User',
      subject: 'sub',
    });
    await store.writeHistory('issuer|client', null);
    expect(await store.readHistory('issuer|client')).toBeNull();
  });

  it('keep a sign-in under way per account, in the storage of the tab', async () => {
    const storage = createMemoryKeyValueStorage();
    const store = createWebAttemptStore(storage);
    expect(await store.read('issuer|client')).toBeNull();
    await store.write('issuer|client', ATTEMPT);
    expect(await store.read('issuer|client')).toEqual(ATTEMPT);
    expect([...storage.entries.keys()]).toEqual(['crystal-lattice:bridge:attempt:issuer|client']);
    storage.entries.set('crystal-lattice:bridge:attempt:issuer|client', '{"verifier":"v"}');
    expect(await store.read('issuer|client')).toBeNull();
    await store.write('issuer|client', ATTEMPT);
    await store.delete('issuer|client');
    expect(await store.read('issuer|client')).toBeNull();
  });

  it('refuse nothing when the storage refuses: nothing is kept, and nothing is thrown', async () => {
    const storage = browserStorage(() => undefined);
    const credentials = createWebCredentialStore(storage);
    await expect(
      credentials.write('issuer|client', {
        accessToken: 'a',
        refreshToken: 'r',
        expiresAtMs: 2,
        tokenEndpoint: 'https://issuer.test/token',
        clientId: 'client',
        issuer: 'https://issuer.test/',
      }),
    ).resolves.toBeUndefined();
    expect(await credentials.read('issuer|client')).toBeNull();
    const throwing = {
      getItem: () => {
        throw new Error('disabled');
      },
      setItem: () => {
        throw new Error('disabled');
      },
      removeItem: () => {
        throw new Error('disabled');
      },
    };
    const attempts = createWebAttemptStore(throwing);
    await expect(attempts.write('issuer|client', ATTEMPT)).resolves.toBeUndefined();
    expect(await attempts.read('issuer|client')).toBeNull();
    await expect(attempts.delete('issuer|client')).resolves.toBeUndefined();
  });
});

describe('opening the sign-in page', () => {
  it('navigates to the address, and nothing waits', async () => {
    const navigate = vi.fn();
    const redirect = createWebRedirect(navigate);
    await redirect.open('https://issuer.test/authorize');
    expect(navigate).toHaveBeenCalledWith('https://issuer.test/authorize');
    expect(redirect.waitForCallback).toBeUndefined();
  });
});

describe('this installation as the bridge knows it', () => {
  it('is kept once made, and is the same next time', () => {
    const storage = createMemoryKeyValueStorage();
    const first = resolveClientId(storage, () => 'client-1');
    const second = resolveClientId(storage, () => 'client-2');
    expect(first).toBe('client-1');
    expect(second).toBe('client-1');
    // A saved blank is no id.
    storage.entries.set('crystal-lattice:bridge:client-id', '  ');
    expect(resolveClientId(storage, () => 'client-3')).toBe('client-3');
  });
});

describe('the bridge platform of a browser', () => {
  it('carries the address, the return route, and the parts above', () => {
    const platform = createWebBridgePlatform('https://bridge.test/', {
      durable: createMemoryKeyValueStorage(),
      perTab: createMemoryKeyValueStorage(),
      returnAddress: 'https://app.test' + SIGN_IN_RETURN_PATH,
    });
    expect(platform.bridgeUrl).toBe('https://bridge.test/');
    expect(platform.returnAddress).toBe('https://app.test/sign-in/callback');
    expect(platform.clientId).toMatch(/[0-9a-f-]{36}/);
    expect(platform.login.canAwaitReturn()).toBe(false);
    expect(typeof platform.createBackend).toBe('function');
    expect(platform.createControl).toBeUndefined();
  });

  it('returns to the sign-in route of its own origin when told nothing', () => {
    const platform = createWebBridgePlatform('http://localhost:4000', {
      durable: createMemoryKeyValueStorage(),
      perTab: createMemoryKeyValueStorage(),
    });
    expect(platform.returnAddress).toBe(window.location.origin + '/sign-in/callback');
  });
});
