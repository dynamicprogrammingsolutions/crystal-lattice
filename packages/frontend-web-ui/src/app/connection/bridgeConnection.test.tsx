import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import {
  loadConnections,
  type AgentBackend,
  type BridgeLoginManager,
  type BridgeServer,
  type KeyValueStore,
} from '@crystal-lattice/frontend-sdk';

import { CrystalLatticeApp } from '../CrystalLatticeApp';
import type {
  BridgeBackendOptions,
  BridgePlatform,
  PlatformAdapters,
} from '../../platform/platformAdapters';
import { ConnectionView } from './ConnectionView';
import {
  useConnection,
  type UseConnectionOptions,
  type UseConnectionResult,
} from './useConnection';

afterEach(cleanup);

function memoryStore(): KeyValueStore {
  const values = new Map<string, string>();
  return {
    get: async (key) => values.get(key) ?? null,
    set: async (key, value) => {
      values.set(key, value);
    },
    delete: async (key) => {
      values.delete(key);
    },
  };
}

const PROFILE = {
  issuer: 'https://issuer.test/',
  clientId: 'client',
  scopes: ['openid'],
  audience: 'audience',
};
const SERVERS: BridgeServer[] = [
  { server_id: 'server-1', display_name: 'Office Mac', computer_name: 'office-mac' },
  { server_id: 'server-2', display_name: 'Home PC', computer_name: 'home-pc' },
];

/** A host that offers the bridge alone, with an account that is signed in. */
function bridgeWorld(script: { signedIn?: boolean } = {}) {
  let signedIn = script.signedIn ?? true;
  const login = {
    bridgeProfile: vi.fn(async () => PROFILE),
    profileAccountStatus: vi.fn(async () =>
      signedIn
        ? { state: 'signed_in' as const, name: 'Local User' }
        : { state: 'signed_out' as const },
    ),
    beginLogin: vi.fn(async () => ({
      authorizationUrl: 'https://issuer.test/authorize',
      redirectUri: 'https://app.test/sign-in/callback',
      state: 'state-1',
    })),
    openAuthorization: vi.fn(async () => undefined),
    completeLogin: vi.fn(async () => {
      signedIn = true;
      return 'token';
    }),
    logoutProfile: vi.fn(async () => {
      signedIn = false;
    }),
    getAccessToken: vi.fn(async () => (signedIn ? 'token-1' : null)),
  };
  const control = {
    listServers: vi.fn(async () => SERVERS),
    authorizeServer: vi.fn(async () => undefined),
    getPairingToken: vi.fn(() => 'pairing-1'),
  };
  const created: BridgeBackendOptions[] = [];
  const answers: Record<string, Promise<unknown[]>> = {};
  const platform: BridgePlatform = {
    bridgeUrl: 'https://bridge.test',
    clientId: 'client-1',
    returnAddress: 'https://app.test/sign-in/callback',
    login: login as unknown as BridgeLoginManager,
    createControl: () => control,
    createBackend: (options) => {
      created.push(options);
      return {
        listAgents: vi.fn(() => answers[options.serverId] ?? Promise.resolve([])),
      } as unknown as AgentBackend;
    },
  };
  const adapters: PlatformAdapters = {
    storage: memoryStore(),
    createDirectBackend: () => {
      throw new Error('The direct connection is not offered here.');
    },
    bridge: platform,
    connectionTypes: ['bridge'],
  };
  return { adapters, login, control, created, answers };
}

/** The connection, with its page, in one tree. */
function mount(adapters: PlatformAdapters, options?: UseConnectionOptions) {
  let latest!: UseConnectionResult;
  function Probe() {
    latest = useConnection(adapters, options);
    return <ConnectionView connection={latest} />;
  }
  render(<Probe />);
  return () => latest;
}

const settled = (read: () => UseConnectionResult) =>
  waitFor(() => expect(read().bridge?.getState().status).toBe('signed_in'));

describe('an app that connects through the bridge', () => {
  it('offers the bridge alone, finds the account, and lists its servers', async () => {
    const world = bridgeWorld();
    const connection = mount(world.adapters);
    expect(connection().connectionTypes).toEqual(['bridge']);
    expect(connection().bridge?.getState().status).toBe('unknown');
    await settled(connection);
    expect(connection().bridge?.getState()).toMatchObject({
      status: 'signed_in',
      name: 'Local User',
    });
    expect(connection().bridge?.getState().servers).toEqual(SERVERS);
    expect(world.control.listServers).toHaveBeenCalledTimes(1);
  });

  it('shows the account and its servers, says how it connects, and shows no direct form', async () => {
    const world = bridgeWorld();
    mount(world.adapters);
    await screen.findByText('Local User');
    expect(screen.getByTestId('connection-how').textContent).toContain(
      'through your bridge account',
    );
    expect(screen.queryByTestId('connection-form')).toBeNull();
    expect(screen.getByTestId('bridge-account-status').textContent).toContain('Signed in');
    expect(screen.getByTestId('bridge-server-server-1').textContent).toContain('Office Mac');
    expect(screen.getByTestId('bridge-server-server-2').textContent).toContain('Home PC');
  });

  it('connects to a server of the account through the bridge', async () => {
    const world = bridgeWorld();
    const connection = mount(world.adapters);
    await settled(connection);
    act(() => {
      fireEvent.click(screen.getByTestId('bridge-server-server-1'));
    });
    await waitFor(() => expect(connection().activeConnection).not.toBeNull());
    expect(connection().activeConnection).toMatchObject({
      id: 'bridge-server-1',
      kind: 'bridge',
      name: 'Office Mac',
    });
    expect(connection().connecting).toBe(false);
    expect(connection().error).toBeNull();
    expect(world.control.authorizeServer).toHaveBeenCalledWith('server-1');
    // The backend speaks with this installation's authorization and the account's token.
    expect(world.created).toHaveLength(1);
    expect(world.created[0]).toMatchObject({
      bridgeUrl: 'https://bridge.test',
      serverId: 'server-1',
      pairingToken: 'pairing-1',
      clientId: 'client-1',
    });
    await expect(world.created[0]!.accessTokenProvider()).resolves.toBe('token-1');
    expect(screen.getByTestId('connection-status').textContent?.trim()).toBe('Connected');
    expect(screen.getByTestId('connection-active-bridge-server-1')).not.toBeNull();
    expect(screen.getByTestId('bridge-server-server-1').getAttribute('aria-pressed')).toBe('true');
  });

  it('saves the bridge connection beside the direct ones, without listing it as saved', async () => {
    const world = bridgeWorld();
    const connection = mount(world.adapters);
    await settled(connection);
    act(() => {
      fireEvent.click(screen.getByTestId('bridge-server-server-2'));
    });
    await waitFor(() => expect(connection().activeConnection?.id).toBe('bridge-server-2'));
    const saved = await loadConnections(world.adapters.storage);
    expect(saved).toEqual([
      expect.objectContaining({
        kind: 'bridge',
        id: 'bridge-server-2',
        serverId: 'server-2',
        serverName: 'Home PC',
        bridgeUrl: 'https://bridge.test',
        pairingToken: 'pairing-1',
      }),
    ]);
    // The servers are the account's, listed live; the saved list is the direct ones'.
    expect(screen.queryByTestId('connection-saved-bridge-server-2')).toBeNull();
  });

  it('lets the account say why an authorization was refused, and connects nothing', async () => {
    const world = bridgeWorld();
    world.control.authorizeServer.mockRejectedValueOnce(new Error('HTTP 403 Forbidden'));
    const connection = mount(world.adapters);
    await settled(connection);
    act(() => {
      fireEvent.click(screen.getByTestId('bridge-server-server-1'));
    });
    await waitFor(() => expect(connection().connecting).toBe(false));
    expect(connection().activeConnection).toBeNull();
    expect(connection().error).toBeNull();
    expect(connection().bridge?.getState()).toMatchObject({
      error: 'HTTP 403 Forbidden',
      busy: false,
    });
    expect(screen.getByTestId('bridge-account-error').textContent).toContain('HTTP 403 Forbidden');
    expect(world.created).toHaveLength(0);
  });

  it('ends an attempt on a server that does not answer, and keeps the connection in place', async () => {
    const world = bridgeWorld();
    const connection = mount(world.adapters, { connectTimeoutMs: 200 });
    await settled(connection);
    act(() => {
      fireEvent.click(screen.getByTestId('bridge-server-server-1'));
    });
    await waitFor(() => expect(connection().activeConnection?.id).toBe('bridge-server-1'));
    world.answers['server-2'] = new Promise<[]>(() => {});
    act(() => {
      fireEvent.click(screen.getByTestId('bridge-server-server-2'));
    });
    expect(connection().connecting).toBe(true);
    expect(screen.getByTestId('bridge-connecting')).not.toBeNull();
    await waitFor(() => expect(connection().connecting).toBe(false));
    expect(connection().error).toMatch(/did not answer within 1 second/);
    expect(connection().activeConnection?.id).toBe('bridge-server-1');
  });

  it('ends the connection when the account signs out', async () => {
    const world = bridgeWorld();
    const connection = mount(world.adapters);
    await settled(connection);
    act(() => {
      fireEvent.click(screen.getByTestId('bridge-server-server-1'));
    });
    await waitFor(() => expect(connection().activeConnection?.id).toBe('bridge-server-1'));
    act(() => {
      fireEvent.click(screen.getByTestId('bridge-sign-out'));
    });
    await waitFor(() => expect(connection().bridge?.getState().status).toBe('signed_out'));
    expect(connection().activeConnection).toBeNull();
    expect(screen.queryByTestId('bridge-server-server-1')).toBeNull();
    expect(screen.getByTestId('bridge-sign-in')).not.toBeNull();
  });

  it('signs in with the return route of the host, opening the request', async () => {
    const world = bridgeWorld({ signedIn: false });
    const connection = mount(world.adapters);
    await waitFor(() => expect(connection().bridge?.getState().status).toBe('signed_out'));
    act(() => {
      fireEvent.click(screen.getByTestId('bridge-sign-in'));
    });
    await waitFor(() => expect(world.login.openAuthorization).toHaveBeenCalled());
    expect(world.login.beginLogin).toHaveBeenCalledWith(PROFILE, {
      redirectUri: 'https://app.test/sign-in/callback',
    });
    expect(world.login.openAuthorization).toHaveBeenCalledWith({
      authorizationUrl: 'https://issuer.test/authorize',
      redirectUri: 'https://app.test/sign-in/callback',
      state: 'state-1',
    });
  });

  it('shows why a return was refused, and stays signed out', async () => {
    const world = bridgeWorld({ signedIn: false });
    world.login.completeLogin.mockRejectedValueOnce(new Error('bridge_auth_login_missing'));
    render(
      <CrystalLatticeApp
        adapters={world.adapters}
        bridgeReturn="https://app.test/sign-in/callback?code=a"
      />,
    );
    await screen.findByTestId('bridge-account-error');
    expect(screen.getByTestId('bridge-account-error').textContent).toContain(
      'There is no sign-in to finish.',
    );
    await waitFor(() => expect(screen.getByTestId('bridge-sign-in')).not.toBeNull());
  });

  it('finishes a return the page loaded with, once', async () => {
    const world = bridgeWorld({ signedIn: false });
    const returned = 'https://app.test/sign-in/callback?code=a&state=state-1';
    const tree = render(<CrystalLatticeApp adapters={world.adapters} bridgeReturn={returned} />);
    await screen.findByText('Local User');
    expect(world.login.completeLogin).toHaveBeenCalledTimes(1);
    expect(world.login.completeLogin).toHaveBeenCalledWith(PROFILE, returned);
    // A second render with the same address is not a second return.
    tree.rerender(<CrystalLatticeApp adapters={world.adapters} bridgeReturn={returned} />);
    expect(world.login.completeLogin).toHaveBeenCalledTimes(1);
    expect(screen.getByTestId('bridge-server-server-1')).not.toBeNull();
  });

  it('offers nothing when the host names the bridge without supplying it', async () => {
    const adapters: PlatformAdapters = {
      storage: memoryStore(),
      createDirectBackend: () => {
        throw new Error('not used');
      },
      connectionTypes: ['bridge'],
    };
    const connection = mount(adapters);
    expect(connection().connectionTypes).toEqual([]);
    expect(connection().bridge).toBeNull();
    expect(screen.queryByTestId('connection-form')).toBeNull();
    expect(screen.queryByTestId('bridge-account-status')).toBeNull();
  });
});
