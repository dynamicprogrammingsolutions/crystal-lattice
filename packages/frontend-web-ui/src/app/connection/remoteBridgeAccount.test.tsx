import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { AgentBackend, BridgeServer, KeyValueStore } from '@crystal-lattice/frontend-sdk';

import { CrystalLatticeApp } from '../CrystalLatticeApp';
import { offeredConnectionTypes, type PlatformAdapters } from '../../platform/platformAdapters';
import { createRemoteBridgeAccount, type BridgeHostCalls } from './remoteBridgeAccount';

afterEach(cleanup);

const SIGNED_OUT = { status: 'signed_out', servers: [], busy: false, error: null };
const SERVERS: BridgeServer[] = [
  { server_id: 'server-1', display_name: 'Office Mac', computer_name: 'office-mac' },
];
const SIGNED_IN = {
  status: 'signed_in',
  name: 'Local User',
  servers: SERVERS,
  busy: false,
  error: null,
};

/** The host's side of the calls, under the test's hand: what it answers and what it was asked. */
function host(initial: unknown = SIGNED_OUT) {
  let state: unknown = initial;
  const listeners = new Set<(state: unknown) => void>();
  const calls: BridgeHostCalls = {
    state: vi.fn(async () => state),
    signIn: vi.fn(async () => {
      state = { ...(SIGNED_OUT as object), busy: true };
      return { started: true };
    }),
    signOut: vi.fn(async () => {
      state = SIGNED_OUT;
    }),
    authorize: vi.fn(async (serverId: string) => ({
      authorization: {
        server: SERVERS.find((server) => server.server_id === serverId),
        serverId,
        pairingToken: 'pairing-1',
      },
    })),
    onChanged: vi.fn((listener) => {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    }),
  };
  return {
    calls,
    change(next: unknown) {
      state = next;
      act(() => {
        for (const listener of [...listeners]) {
          listener(next);
        }
      });
    },
  };
}

function account(calls: BridgeHostCalls) {
  return createRemoteBridgeAccount({
    bridgeUrl: 'https://bridge.test',
    clientId: 'installation-1',
    returnAddress: 'http://localhost:1455/auth/callback',
    calls,
  });
}

describe('the account of a bridge as a page sees it when the host owns it', () => {
  it('reads its state from the host when asked, and is told when it changes', async () => {
    const remote = host();
    const mirror = account(remote.calls);
    expect(mirror.getState().status).toBe('unknown');
    await mirror.check();
    expect(mirror.getState()).toEqual(SIGNED_OUT);
    remote.change(SIGNED_IN);
    expect(mirror.getState()).toEqual(SIGNED_IN);
  });

  it('says the account is unavailable when what arrived is not a state', async () => {
    const mirror = account(host({ status: 'nonsense' }).calls);
    await mirror.check();
    expect(mirror.getState()).toMatchObject({
      status: 'unavailable',
      error: 'The account could not be read.',
    });
  });

  it('a sign-in starts in the host; the state follows what the host says', async () => {
    const remote = host();
    const mirror = account(remote.calls);
    expect(await mirror.signIn()).toBe(true);
    expect(remote.calls.signIn).toHaveBeenCalledTimes(1);
    remote.change({ ...(SIGNED_IN as object), servers: SERVERS });
    expect(mirror.getState()).toMatchObject({ status: 'signed_in', name: 'Local User' });
    await mirror.signOut();
    expect(remote.calls.signOut).toHaveBeenCalledTimes(1);
    expect(mirror.getState()).toEqual(SIGNED_OUT);
  });

  it('a sign-in the host did not start ends at once, and the state is read again', async () => {
    const remote = host();
    remote.calls.signIn = vi.fn(async () => ({ started: false }));
    const mirror = account(remote.calls);
    expect(await mirror.signIn()).toBe(false);
    expect(mirror.getState()).toEqual(SIGNED_OUT);
  });

  it("a sign-in the host could not start keeps the host's words", async () => {
    const remote = host();
    remote.calls.signIn = vi.fn(async () => {
      throw new Error('The sign-in provider could not be reached.');
    });
    const mirror = account(remote.calls);
    expect(await mirror.signIn()).toBe(false);
    expect(mirror.getState()).toMatchObject({
      busy: false,
      error: 'The sign-in provider could not be reached.',
    });
  });

  it("an authorization is the host's to give, and its refusal is shown", async () => {
    const remote = host(SIGNED_IN);
    const mirror = account(remote.calls);
    expect(await mirror.authorize('server-1')).toMatchObject({
      serverId: 'server-1',
      pairingToken: 'pairing-1',
    });
    remote.calls.authorize = vi.fn(async () => ({
      authorization: null,
      error: 'HTTP 403 Forbidden',
    }));
    expect(await mirror.authorize('server-2')).toBeNull();
    expect(mirror.getState().error).toBe('HTTP 403 Forbidden');
  });

  it('holds no token, and finishes no return', async () => {
    const mirror = account(host(SIGNED_IN).calls);
    expect(await mirror.accessToken()).toBeNull();
    expect(await mirror.completeSignIn('http://localhost:1455/auth/callback?code=a')).toBe(false);
  });
});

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

describe('the app on a host that owns the account', () => {
  it('offers the bridge when the shell hands over an account, and nothing when it hands over neither', () => {
    const storage = memoryStore();
    const createDirectBackend = (): AgentBackend => ({}) as AgentBackend;
    const bare: PlatformAdapters = {
      storage,
      createDirectBackend,
      bridge: {
        bridgeUrl: 'https://bridge.test',
        clientId: 'installation-1',
        returnAddress: 'http://localhost:1455/auth/callback',
        createBackend: createDirectBackend,
      },
    };
    expect(offeredConnectionTypes(bare)).toEqual(['direct']);
    expect(
      offeredConnectionTypes({
        ...bare,
        connectionTypes: ['direct', 'bridge'],
        bridge: { ...bare.bridge!, account: account(host().calls) },
      }),
    ).toEqual(['direct', 'bridge']);
  });

  it("shows the host's account, connects to a server the host authorized, and ends when the host signs out", async () => {
    const remote = host(SIGNED_IN);
    const listAgents = vi.fn(async () => ['default']);
    const backend = {
      listAgents,
      listSessions: vi.fn(async () => []),
      listEvents: vi.fn(async () => ({ events: [], latestEventId: null, cursorExpired: false })),
      getLatestEventId: vi.fn(async () => null),
    } as unknown as AgentBackend;
    const createBackend = vi.fn(() => backend);
    render(
      <CrystalLatticeApp
        adapters={{
          storage: memoryStore(),
          createDirectBackend: () => backend,
          connectionTypes: ['bridge'],
          bridge: {
            bridgeUrl: 'https://bridge.test',
            clientId: 'installation-1',
            returnAddress: 'http://localhost:1455/auth/callback',
            account: account(remote.calls),
            createBackend,
          },
        }}
      />,
    );
    const server = await screen.findByTestId('bridge-server-server-1');
    expect(screen.getByTestId('bridge-account-name').textContent).toContain('Local User');

    fireEvent.click(server);
    await waitFor(() =>
      expect(screen.getByTestId('connection-status').textContent).toBe('Connected'),
    );
    expect(remote.calls.authorize).toHaveBeenCalledWith('server-1');
    expect(createBackend).toHaveBeenCalledWith(
      expect.objectContaining({ serverId: 'server-1', pairingToken: 'pairing-1' }),
    );
    expect(listAgents).toHaveBeenCalled();

    remote.change(SIGNED_OUT);
    await waitFor(() =>
      expect(screen.getByTestId('connection-status').textContent).toBe('Not connected'),
    );
    expect(screen.queryByTestId('bridge-server-server-1')).toBeNull();
  });
});
