import { describe, expect, it, vi } from 'vitest';
import type { BridgeCredentialStore, StoredBridgeCredential } from '@crystal-lattice/frontend-sdk';

import {
  createExtensionBridgeService,
  createReturnReceiver,
  createSecretCredentialStore,
  installationId,
  type DurableState,
  type SecretStore,
} from '../../src/bridgeAccount';

const ISSUER = 'https://issuer.test/application/o/crystal-bridge/';
const ORIGIN = 'https://issuer.test';
const BRIDGE = 'https://bridge.test';
const RETURN = 'vscode://dynamicprogrammingsolutions.crystal-lattice/sign-in';
const SCOPES = ['openid', 'profile', 'email', 'offline_access'];

function token(payload: Record<string, unknown>): string {
  const part = (value: string) => Buffer.from(value).toString('base64url');
  return `${part(JSON.stringify({ alg: 'RS256' }))}.${part(JSON.stringify(payload))}.signature`;
}

const CLAIMS = {
  iss: ISSUER,
  sub: 'user-1',
  aud: 'crystal-bridge-public',
  scope: SCOPES.join(' '),
  preferred_username: 'local',
};

/** The extension's secret storage and durable state, in memory. */
function storage() {
  const secrets = new Map<string, string>();
  const state = new Map<string, unknown>();
  const secretStore: SecretStore = {
    get: async (key) => secrets.get(key),
    store: async (key, value) => {
      secrets.set(key, value);
    },
    delete: async (key) => {
      secrets.delete(key);
    },
  };
  const durable: DurableState = {
    get: <T>(key: string) => state.get(key) as T | undefined,
    update: async (key, value) => {
      state.set(key, value);
    },
  };
  return { secrets, state, secretStore, durable };
}

/** A bridge and its provider, as the extension host's `fetch` reaches them. */
function bridgeAndProvider() {
  const calls: Array<{ url: string; headers: Record<string, string> }> = [];
  const json = (body: unknown, status = 200) =>
    new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
  const fetchImpl: typeof fetch = async (input, init) => {
    const url = new URL(String(input));
    const headers = Object.fromEntries(
      Object.entries((init?.headers as Record<string, string> | undefined) ?? {}),
    );
    calls.push({ url: url.href, headers });
    if (url.href === `${BRIDGE}/bridge/v1/capabilities`) {
      return json({
        protocol_version: 1,
        authentication: { version: 1, path: '/bridge/v1/authentication' },
      });
    }
    if (url.href === `${BRIDGE}/bridge/v1/authentication`) {
      return json({
        version: 1,
        authentication: {
          mode: 'oidc',
          provider: 'oidc',
          issuer: ISSUER,
          client_id: 'crystal-bridge-public',
          audience: 'crystal-bridge-public',
          scopes: SCOPES,
          flows: { authorization_code_pkce: true, device_authorization: false },
        },
        pairing: { mode: 'disabled' },
      });
    }
    if (url.href === `${BRIDGE}/bridge/v1/servers`) {
      return json({
        servers: [{ server_id: 'server-1', display_name: 'Office Mac', computer_name: 'office' }],
      });
    }
    if (url.href === `${BRIDGE}/bridge/v1/servers/authorize`) {
      return json({ server_id: 'server-1', pairing_token: 'account-bound-token' });
    }
    if (url.href === `${BRIDGE}/bridge/v1/proxy/api/hello`) {
      return json({ message: 'hello' });
    }
    if (url.pathname.endsWith('/.well-known/openid-configuration')) {
      return json({
        issuer: ISSUER,
        authorization_endpoint: `${ORIGIN}/application/o/authorize/`,
        token_endpoint: `${ORIGIN}/application/o/token/`,
        userinfo_endpoint: `${ORIGIN}/application/o/userinfo/`,
      });
    }
    if (url.href === `${ORIGIN}/api/v3/core/brands/current/`) {
      return json({ flow_user_switch: 'crystal-account-switch' });
    }
    if (url.pathname === '/application/o/token/') {
      return json({ access_token: token(CLAIMS), refresh_token: 'refresh-1', expires_in: 600 });
    }
    if (url.pathname === '/application/o/userinfo/') {
      return json({ sub: 'user-1', name: 'Local User', preferred_username: 'local' });
    }
    throw new Error(`Unexpected call ${url.href}`);
  };
  return { fetchImpl, calls };
}

/** The state a sign-in page asked for, inside the account chooser's address or directly. */
function stateOf(url: string): string | null {
  const page = new URL(url);
  const direct = page.searchParams.get('state');
  if (direct !== null) {
    return direct;
  }
  const next = page.searchParams.get('next');
  return next === null ? null : new URL(next, page.origin).searchParams.get('state');
}

const CREDENTIAL: StoredBridgeCredential = {
  accessToken: 'access',
  refreshToken: 'refresh',
  expiresAtMs: 1_800_000_000_000,
  tokenEndpoint: 'https://issuer.test/token',
  clientId: 'client',
  issuer: ISSUER,
};

describe('the credentials in the secret storage', () => {
  it('are kept one entry each, and given back; what is not a credential is not shown as one', async () => {
    const { secrets, secretStore } = storage();
    const store: BridgeCredentialStore = createSecretCredentialStore(secretStore);
    expect(await store.read('profile-1')).toBeNull();
    await store.write('profile-1', CREDENTIAL);
    expect([...secrets.keys()]).toEqual(['bridgeAccount.credential.profile-1']);
    expect(await createSecretCredentialStore(secretStore).read('profile-1')).toEqual(CREDENTIAL);
    secrets.set('bridgeAccount.credential.profile-2', 'not json');
    expect(await store.read('profile-2')).toBeNull();
    await store.delete('profile-1');
    expect(await store.read('profile-1')).toBeNull();
  });

  it('give this installation its id once, and keep it', async () => {
    const { durable } = storage();
    const first = await installationId(durable);
    expect(first).toMatch(/^[0-9a-f-]{36}$/);
    expect(await installationId(durable)).toBe(first);
  });
});

describe('the receiver of the return', () => {
  it("is the extension's own address, and takes the return it waited for", async () => {
    const receiver = createReturnReceiver('vscode', 'dynamicprogrammingsolutions.crystal-lattice');
    expect(receiver.returnAddress).toBe(RETURN);
    const waiting = receiver.waitForReturn(RETURN, new AbortController().signal);
    expect(
      receiver.handleUri('vscode://dynamicprogrammingsolutions.crystal-lattice/elsewhere?x=1'),
    ).toBe(false);
    expect(receiver.handleUri(`${RETURN}?code=the-code&state=the-state`)).toBe(true);
    expect(await waiting).toBe(`${RETURN}?code=the-code&state=the-state`);
    // The return came: another is not awaited.
    expect(receiver.handleUri(`${RETURN}?code=again&state=the-state`)).toBe(false);
  });

  it('stops waiting when the sign-in is given up', async () => {
    const receiver = createReturnReceiver('vscode', 'dynamicprogrammingsolutions.crystal-lattice');
    const controller = new AbortController();
    const waiting = receiver.waitForReturn(RETURN, controller.signal);
    controller.abort();
    await expect(waiting).rejects.toThrow('aborted');
    expect(receiver.handleUri(`${RETURN}?code=late&state=the-state`)).toBe(false);
  });
});

describe('the account of a bridge in the extension host', () => {
  async function service() {
    const { secrets, secretStore, durable } = storage();
    const remote = bridgeAndProvider();
    const opened: string[] = [];
    const changes: unknown[] = [];
    const host = await createExtensionBridgeService({
      bridgeUrl: BRIDGE,
      secrets: secretStore,
      state: durable,
      openExternal: async (url) => {
        opened.push(url);
      },
      uriScheme: 'vscode',
      extensionId: 'dynamicprogrammingsolutions.crystal-lattice',
      fetchImpl: remote.fetchImpl,
    });
    const stop = host.onChanged((state) => changes.push(state));
    const page = host.openPage();
    return { host, page, opened, changes, remote, secrets, stop: () => stop() };
  }

  it('names the bridge, the installation, and the return address for a page', async () => {
    const world = await service();
    expect(world.host.configuration).toMatchObject({
      bridgeUrl: BRIDGE,
      returnAddress: RETURN,
    });
    expect(world.host.configuration.clientId).toMatch(/^[0-9a-f-]{36}$/);
    expect(world.host.httpBaseUrl).toBe('https://bridge.test');
    world.page.dispose();
    world.stop();
  });

  it('a sign-in opens outside the editor, waits for the return the editor hands over, and reads the servers', async () => {
    const world = await service();
    // The account is read when the service is made; it is asked for here.
    await vi.waitFor(async () =>
      expect(await world.host.call({ kind: 'bridge.state' }, world.page)).toMatchObject({
        ok: true,
        state: { status: 'signed_out' },
      }),
    );
    expect(await world.host.call({ kind: 'bridge.signIn' }, world.page)).toEqual({
      ok: true,
      started: true,
    });
    await vi.waitFor(() => expect(world.opened).toHaveLength(1));
    // The sign-in page opened outside the editor, and names the extension's own address.
    expect(world.opened[0]).toContain(encodeURIComponent(encodeURIComponent(RETURN)));
    expect(world.host.handleUri(`${RETURN}?code=the-code&state=${stateOf(world.opened[0])}`)).toBe(
      true,
    );

    await vi.waitFor(() =>
      expect(world.host.call({ kind: 'bridge.state' }, world.page)).resolves.toMatchObject({
        ok: true,
        state: { status: 'signed_in', name: 'Local User', servers: [{ server_id: 'server-1' }] },
      }),
    );
    // The page was told, and the credential is in the secret storage alone.
    expect(world.changes.at(-1)).toMatchObject({ status: 'signed_in' });
    // One entry, under the profile's key, holding the refresh credential.
    expect([...world.secrets.keys()]).toEqual([
      'bridgeAccount.credential.https://issuer.test/application/o/crystal-bridge/|crystal-bridge-public',
    ]);
    expect(JSON.parse([...world.secrets.values()][0])).toMatchObject({ refreshToken: 'refresh-1' });
    world.page.dispose();
    world.stop();
  });

  it("lets a page's requests reach the server it was authorized for, and no other", async () => {
    const world = await service();
    const page = world.host.openPage();
    await expect(page.requests.request({ method: 'GET', path: '/api/hello' })).rejects.toThrow(
      'This page reaches no server through the bridge.',
    );
    void world.host.call({ kind: 'bridge.signIn' }, page);
    await vi.waitFor(() => expect(world.opened).toHaveLength(1));
    world.host.handleUri(`${RETURN}?code=the-code&state=${stateOf(world.opened[0])}`);
    await vi.waitFor(async () =>
      expect(
        await world.host.call(
          { kind: 'bridge.authorize', payload: { serverId: 'server-1' } },
          page,
        ),
      ).toMatchObject({
        ok: true,
        authorization: { serverId: 'server-1', pairingToken: 'account-bound-token' },
      }),
    );
    expect(
      await page.requests.request<{ message: string }>({ method: 'GET', path: '/api/hello' }),
    ).toEqual({
      status: 200,
      data: { message: 'hello' },
    });
    const proxy = world.remote.calls.find((call) =>
      call.url.endsWith('/bridge/v1/proxy/api/hello'),
    );
    expect(proxy?.headers['X-Crystal-Bridge-Token']).toBe('account-bound-token');
    expect(proxy?.headers['X-Crystal-Bridge-Access-Token']).toBeTruthy();
    page.dispose();
    world.stop();
  });

  it('answers a call that is not one of the known calls with nothing done', async () => {
    const world = await service();
    expect(await world.host.call({ kind: 'shell.exec' }, world.page)).toEqual({
      ok: false,
      error: 'Unknown call.',
    });
    expect(
      await world.host.call({ kind: 'bridge.authorize', payload: { serverId: '' } }, world.page),
    ).toEqual({
      ok: false,
      error: 'Unknown call.',
    });
    world.page.dispose();
    world.stop();
  });
});
