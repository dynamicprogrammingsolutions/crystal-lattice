import { describe, expect, it, vi } from 'vitest';
import type {
  MessageTransportOutgoingMessage,
  MessageTransportReplyMessage,
} from '@crystal-lattice/frontend-sdk';

import { createElectronPlatformAdapters } from './adapters';
import type { CrystalLatticeBridge } from './bridge';

/** A bridge whose other side is under the test's control. */
function createFakeBridge(configuration: unknown = null) {
  const sent: MessageTransportOutgoingMessage[] = [];
  const calls: Array<{ kind: unknown; payload: unknown }> = [];
  let deliver: ((reply: MessageTransportReplyMessage) => void) | null = null;
  let changed: ((state: unknown) => void) | null = null;
  const bridge: CrystalLatticeBridge = {
    bridgeConfiguration: configuration,
    send(message) {
      sent.push(message);
    },
    onReply(handler) {
      deliver = handler;
    },
    async openExternalUrl() {
      return true;
    },
    async bridgeCall(kind, payload) {
      calls.push({ kind, payload });
      if (kind === 'bridge.signIn') {
        return { ok: true, started: true };
      }
      if (kind === 'bridge.authorize') {
        return { ok: true, authorization: null, error: 'HTTP 403 Forbidden' };
      }
      return { ok: true, state: { status: 'signed_out', servers: [], busy: false, error: null } };
    },
    onBridgeChanged(handler) {
      changed = handler;
      return () => {
        changed = null;
      };
    },
  };
  return {
    bridge,
    sent,
    calls,
    replyTo(message: MessageTransportOutgoingMessage, body: MessageTransportReplyMessage) {
      deliver!({ ...body, id: message.id } as MessageTransportReplyMessage);
    },
    accountChanged(state: unknown) {
      changed?.(state);
    },
  };
}

describe('Electron platform adapters', () => {
  it('creates a backend whose requests cross the bridge, naming the server they are for', async () => {
    const fake = createFakeBridge();
    const adapters = createElectronPlatformAdapters({ bridge: fake.bridge });

    const backend = adapters.createDirectBackend('http://127.0.0.1:8080');
    const agents = backend.listAgents();

    expect(fake.sent).toEqual([
      { id: 1, baseUrl: 'http://127.0.0.1:8080', method: 'GET', path: '/agents' },
    ]);

    fake.replyTo(fake.sent[0], { id: 0, ok: true, status: 200, data: { agents: ['default'] } });
    await expect(agents).resolves.toEqual(['default']);
  });

  it('gives each reply to the backend it belongs to', async () => {
    const fake = createFakeBridge();
    const adapters = createElectronPlatformAdapters({ bridge: fake.bridge });

    const first = adapters.createDirectBackend('http://127.0.0.1:8080').listAgents();
    const second = adapters.createDirectBackend('http://127.0.0.1:9090').listAgents();

    // Answer the second server first.
    fake.replyTo(fake.sent[1], { id: 0, ok: true, status: 200, data: { agents: ['other'] } });
    await expect(second).resolves.toEqual(['other']);

    let firstSettled = false;
    void first.then(() => {
      firstSettled = true;
    });
    await Promise.resolve();
    expect(firstSettled).toBe(false);

    fake.replyTo(fake.sent[0], { id: 0, ok: true, status: 200, data: { agents: ['default'] } });
    await expect(first).resolves.toEqual(['default']);
  });

  it('works with the storage it is given', () => {
    const values = new Map<string, string>();
    const storage = {
      get: async (key: string) => values.get(key) ?? null,
      set: async (key: string, value: string) => {
        values.set(key, value);
      },
      delete: async (key: string) => {
        values.delete(key);
      },
    };
    const adapters = createElectronPlatformAdapters({ bridge: createFakeBridge().bridge, storage });

    expect(adapters.storage).toBe(storage);
  });
});

describe('Electron platform adapters with a bridge', () => {
  const CONFIGURATION = {
    bridgeUrl: 'ws://localhost:4000/ws/websocket',
    clientId: 'installation-1',
    returnAddress: 'http://localhost:1455/auth/callback',
  };

  it('offers the direct connection alone where the application offers no bridge', () => {
    const adapters = createElectronPlatformAdapters({ bridge: createFakeBridge().bridge });
    expect(adapters.bridge).toBeUndefined();
    expect(adapters.connectionTypes).toBeUndefined();
  });

  it('reads the account from the application process, and is told when it changes', async () => {
    const fake = createFakeBridge(CONFIGURATION);
    const adapters = createElectronPlatformAdapters({ bridge: fake.bridge });
    expect(adapters.connectionTypes).toEqual(['direct', 'bridge']);
    const account = adapters.bridge!.account!;
    await account.check();
    expect(fake.calls).toEqual([{ kind: 'bridge.state', payload: {} }]);
    expect(account.getState().status).toBe('signed_out');
    fake.accountChanged({
      status: 'signed_in',
      name: 'Local User',
      servers: [],
      busy: false,
      error: null,
    });
    expect(account.getState()).toMatchObject({ status: 'signed_in', name: 'Local User' });
    expect(account.bridgeUrl).toBe(CONFIGURATION.bridgeUrl);
    await account.signIn();
    expect(fake.calls.at(-1)).toEqual({ kind: 'bridge.signIn', payload: {} });
    await account.authorize('server-1');
    expect(fake.calls.at(-1)).toEqual({
      kind: 'bridge.authorize',
      payload: { serverId: 'server-1' },
    });
  });

  it("a bridge backend's requests cross the bridge naming the bridge's address, not a server's", async () => {
    const fake = createFakeBridge(CONFIGURATION);
    const adapters = createElectronPlatformAdapters({ bridge: fake.bridge });
    const backend = adapters.bridge!.createBackend({
      bridgeUrl: CONFIGURATION.bridgeUrl,
      serverId: 'server-1',
      pairingToken: 'pairing-1',
      clientId: CONFIGURATION.clientId,
      accessTokenProvider: vi.fn(async () => null),
    });
    const agents = backend.listAgents();
    await vi.waitFor(() => expect(fake.sent).toHaveLength(1));
    expect(fake.sent[0]).toMatchObject({
      baseUrl: 'http://localhost:4000',
      method: 'GET',
      path: '/agents',
    });
    const message = fake.sent[0] as Extract<MessageTransportOutgoingMessage, { method: string }>;
    fake.replyTo(message, { id: 0, ok: true, status: 200, data: { agents: ['default'] } });
    expect(await agents).toEqual(['default']);
  });
});
