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
  const confirm = jest.fn(async () => true);
  const create = () => new MobileBridgeAuthManager({store, fetchImpl: fetchImpl as typeof fetch, browser,
    pkce: async () => ({verifier: 'private', challenge: 'challenge', state: 'attempt'}),
    confirmAccountChange: confirm,
  });
  const entry = () => new URL(browser.mock.calls.at(-1)![0]('crystal-lattice://bridge-auth/callback'));
  const expire = () => { rejectRefresh = true; for (const grant of grants.values()) grant.expiresAtMs = 0; };
  return {create, grants, histories, browser, confirm, entry, expire, setUser: (name: string) => { who = name; }};
}

test('first sign-in, explicit logout and canceled retry use the discovered fresh flow', async () => {
  const s = setup(); const manager = s.create();
  await manager.loginProfile(profile);
  expect(s.entry().pathname).toBe('/if/flow/crystal-bridge-authentication/');
  expect(s.entry().searchParams.get('next')).toMatch(/^\/application\/o\/authorize\/\?/);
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
  expect(s.confirm).not.toHaveBeenCalled();
});

test('different-account recovery is held until accepted and cancel preserves the previous identity', async () => {
  const s = setup(); const manager = s.create(); await manager.loginProfile(profile);
  s.expire(); await manager.getProfileAccessToken(profile); s.setUser('Bob');
  s.confirm.mockResolvedValueOnce(false);
  await expect(manager.loginProfile(profile)).rejects.toThrow('canceled');
  expect(s.grants.size).toBe(0);
  expect([...s.histories.values()][0].subject).toBe('Alice');
  expect(s.confirm).toHaveBeenLastCalledWith('Bob', 'Alice');
  await manager.loginProfile(profile);
  expect([...s.grants.values()][0].subject).toBe('Bob');
});

test('logout during account confirmation prevents a late acceptance from restoring login', async () => {
  const s = setup(); const manager = s.create(); await manager.loginProfile(profile);
  s.expire(); await manager.getProfileAccessToken(profile); s.setUser('Bob');
  let finish!: (value: boolean) => void;
  let started!: () => void;
  const ready = new Promise<void>(resolve => { started = resolve; });
  s.confirm.mockImplementationOnce(() => new Promise(resolve => { finish = resolve; started(); }));
  const pending = manager.loginProfile(profile);
  await ready;
  await manager.logoutProfile(profile); finish(true);
  await expect(pending).rejects.toThrow('canceled');
  expect(s.grants.size).toBe(0); expect(s.histories.size).toBe(0);
});

test('another client profile still starts with fresh login', async () => {
  const s = setup(); const manager = s.create(); await manager.loginProfile(profile);
  await manager.loginProfile({...profile, clientId: 'another-client'});
  expect(s.entry().pathname).toBe('/if/flow/crystal-bridge-authentication/');
});
