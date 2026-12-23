import { MobileBridgeAuthManager, type BridgeSecureCredentialStore } from '../mobileBridgeAuth';
import type { BridgeLoginProfile } from '../accountProfileSettings';

const profile: BridgeLoginProfile = {
  issuer: 'https://auth.example/application/o/crystal-bridge/',
  clientId: 'public-client', scopes: ['openid', 'profile', 'offline_access'],
};

function setup() {
  const grants = new Map<string, any>();
  const histories = new Map<string, any>();
  const store: BridgeSecureCredentialStore = {
    read: async key => grants.get(key) ?? null,
    write: async (key, value) => { grants.set(key, value); },
    delete: async key => { grants.delete(key); },
    readHistory: async key => histories.get(key) ?? null,
    writeHistory: async (key, value) => { if (value) histories.set(key, value); else histories.delete(key); },
  };
  let who = 'Alice';
  let rejectRefresh = false;
  const json = (body: object, status = 200) => ({ok: status === 200, status, text: async () => JSON.stringify(body)}) as Response;
  const fetchImpl = jest.fn(async (url: any, options?: RequestInit): Promise<Response> => {
    const path = new URL(String(url)).pathname;
    if (path.endsWith('/.well-known/openid-configuration')) return json({
      issuer: profile.issuer, authorization_endpoint: 'https://auth.example/application/o/authorize/',
      token_endpoint: 'https://auth.example/token', userinfo_endpoint: 'https://auth.example/userinfo',
    });
    if (path === '/api/v3/core/brands/current/') return json({flow_user_switch: 'crystal-bridge-authentication'});
    if (path === '/userinfo') return json({sub: who, preferred_username: who});
    if (path === '/token') {
      if (String(options?.body).includes('grant_type=refresh_token') && rejectRefresh) return json({error: 'invalid_grant'}, 400);
      return json({access_token: who + '-access', refresh_token: who + '-refresh', expires_in: 600});
    }
    throw new Error('Unexpected public endpoint');
  });
  const browser = jest.fn(async (build: (redirect: string) => string) => {
    build('crystal-lattice://bridge-auth/callback');
    return {redirect: 'crystal-lattice://bridge-auth/callback', callback: 'crystal-lattice://bridge-auth/callback?state=attempt&code=code'};
  });
  const create = () => new MobileBridgeAuthManager({store, fetchImpl: fetchImpl as typeof fetch, browser,
    pkce: async () => ({verifier: 'private', challenge: 'challenge', state: 'attempt'}),
  });
  const entry = () => new URL(browser.mock.calls.at(-1)![0]('crystal-lattice://bridge-auth/callback'));
  const expire = () => { rejectRefresh = true; for (const grant of grants.values()) grant.expiresAtMs = 0; };
  return {create, grants, histories, browser, entry, expire, setUser: (name: string) => { who = name; }};
}

test('first sign-in, explicit logout and canceled retry use the discovered fresh flow', async () => {
  const s = setup(); const manager = s.create();
  await manager.loginProfile(profile);
  expect(s.entry().pathname).toBe('/if/flow/crystal-bridge-authentication/');
  const next = new URL(s.entry().searchParams.get('next')!, s.entry().origin);
  expect(next.pathname).toBe('/application/o/authorize/');
  expect(next.searchParams.has('prompt')).toBe(false);
  await manager.logoutProfile(profile);
  s.browser.mockRejectedValueOnce(new Error('bridge_auth_login_canceled'));
  await expect(manager.loginProfile(profile)).rejects.toThrow('canceled');
  await manager.loginProfile(profile);
  expect(s.entry().pathname).toBe('/if/flow/crystal-bridge-authentication/');
});

test('grant loss and app restart preserve sign-in history for SSO recovery', async () => {
  const s = setup(); const manager = s.create(); await manager.loginProfile(profile);
  s.expire(); expect(await manager.getProfileAccessToken(profile)).toBeNull();
  expect(s.grants.size).toBe(0); expect(s.histories.size).toBe(1);
  await s.create().loginProfile(profile);
  expect(s.entry().pathname).toBe('/application/o/authorize/');
  expect(s.entry().searchParams.has('prompt')).toBe(false);
});

test('a provider-authorized account is saved without an app confirmation dialog', async () => {
  const s = setup(); const manager = s.create(); await manager.loginProfile(profile);
  s.expire(); await manager.getProfileAccessToken(profile); s.setUser('Bob');
  await manager.loginProfile(profile);
  expect([...s.grants.values()][0].subject).toBe('Bob');
  expect(s.entry().searchParams.has('prompt')).toBe(false);
});

test('canceling the browser leaves the previous account intact', async () => {
  const s = setup(); const manager = s.create(); await manager.loginProfile(profile);
  s.setUser('Bob');
  s.browser.mockRejectedValueOnce(new Error('bridge_auth_login_canceled'));
  await expect(manager.loginProfile(profile)).rejects.toThrow('canceled');
  expect([...s.grants.values()][0].subject).toBe('Alice');
});

test('another client profile still starts with fresh login', async () => {
  const s = setup(); const manager = s.create(); await manager.loginProfile(profile);
  await manager.loginProfile({...profile, clientId: 'another-client'});
  expect(s.entry().pathname).toBe('/if/flow/crystal-bridge-authentication/');
});


test('switch account forces the chooser and keeps the original login on cancellation', async () => {
  const s = setup(); const manager = s.create(); await manager.loginProfile(profile);
  s.browser.mockRejectedValueOnce(new Error('bridge_auth_login_canceled'));
  await expect(manager.loginProfile(profile, true)).rejects.toThrow('canceled');
  expect(s.entry().pathname).toBe('/if/flow/crystal-bridge-authentication/');
  expect(await manager.getProfileAccessToken(profile)).toBe('Alice-access');
});
