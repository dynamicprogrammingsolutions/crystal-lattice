import { describe, expect, it, vi } from 'vitest';

import { createHostBridge } from './bridge';
import { createVsCodePlatformAdapters } from './adapters';

/** The extension host's side of the channel, under the test's control. */
function createHostSide() {
  const posted: Array<Record<string, unknown>> = [];
  let deliver: ((message: unknown) => void) | null = null;
  const bridge = createHostBridge({
    post: (message) => {
      posted.push(message as Record<string, unknown>);
    },
    subscribe: (handler) => {
      deliver = handler;
      return () => {
        deliver = null;
      };
    },
  });
  return {
    bridge,
    posted,
    answer: (message: unknown) => deliver!(message),
  };
}

describe('VS Code platform adapters', () => {
  it('creates a backend whose requests cross the bridge, naming the server they are for', async () => {
    const host = createHostSide();
    const adapters = createVsCodePlatformAdapters({ bridge: host.bridge });

    const agents = adapters.createDirectBackend('http://127.0.0.1:8080').listAgents();

    const message = host.posted.find((candidate) => typeof candidate.id === 'number');
    expect(message).toEqual({
      id: expect.any(Number),
      baseUrl: 'http://127.0.0.1:8080',
      method: 'GET',
      path: '/agents',
    });

    host.answer({ id: message!.id, ok: true, status: 200, data: { agents: ['default'] } });
    await expect(agents).resolves.toEqual(['default']);
  });

  it('keeps the storage in the extension host', async () => {
    const host = createHostSide();
    const adapters = createVsCodePlatformAdapters({ bridge: host.bridge });

    const reading = adapters.storage.get('connections');
    const read = host.posted.find((candidate) => candidate.kind === 'storage.get');
    expect(read).toMatchObject({ key: 'connections' });
    host.answer({ kind: 'storage.get', id: read!.id, ok: true, value: '[]' });
    await expect(reading).resolves.toBe('[]');

    const writing = adapters.storage.set('connections', '[1]');
    const written = host.posted.find((candidate) => candidate.kind === 'storage.set');
    expect(written).toMatchObject({ key: 'connections', value: '[1]' });
    host.answer({ kind: 'storage.set', id: written!.id, ok: true });
    await writing;

    const removing = adapters.storage.delete('connections');
    const removed = host.posted.find((candidate) => candidate.kind === 'storage.delete');
    host.answer({ kind: 'storage.delete', id: removed!.id, ok: true });
    await removing;
  });
});

describe('VS Code platform adapters with a bridge', () => {
  const CONFIGURATION = {
    bridgeUrl: 'wss://bridge.test/ws/websocket',
    clientId: 'installation-1',
    returnAddress: 'vscode://dynamicprogrammingsolutions.crystal-lattice/sign-in',
  };
  const SIGNED_OUT = { status: 'signed_out', servers: [], busy: false, error: null };

  it('offers the direct connection alone where the extension wrote no bridge', () => {
    const host = createHostSide();
    const adapters = createVsCodePlatformAdapters({
      bridge: host.bridge,
      bridgeConfiguration: null,
    });
    expect(adapters.bridge).toBeUndefined();
  });

  it('reads the account from the extension host, and is told when it changes', async () => {
    const host = createHostSide();
    const adapters = createVsCodePlatformAdapters({
      bridge: host.bridge,
      bridgeConfiguration: CONFIGURATION,
    });
    expect(adapters.connectionTypes).toEqual(['direct', 'bridge']);
    const account = adapters.bridge!.account!;
    const checking = account.check();
    const read = host.posted.find((candidate) => candidate.kind === 'bridge.state');
    expect(read).toMatchObject({ kind: 'bridge.state' });
    host.answer({ kind: 'bridge.state', id: read!.id, ok: true, state: SIGNED_OUT });
    await checking;
    expect(account.getState()).toEqual(SIGNED_OUT);

    const signingIn = account.signIn();
    const signIn = host.posted.find((candidate) => candidate.kind === 'bridge.signIn');
    host.answer({ kind: 'bridge.signIn', id: signIn!.id, ok: true, started: true });
    expect(await signingIn).toBe(true);

    const signedIn = {
      status: 'signed_in',
      name: 'Local User',
      servers: [],
      busy: false,
      error: null,
    };
    host.answer({ kind: 'bridge.changed', state: signedIn });
    expect(account.getState()).toEqual(signedIn);

    const authorizing = account.authorize('server-1');
    const authorize = host.posted.find((candidate) => candidate.kind === 'bridge.authorize');
    expect(authorize).toMatchObject({ serverId: 'server-1' });
    host.answer({
      kind: 'bridge.authorize',
      id: authorize!.id,
      ok: true,
      authorization: null,
      error: 'HTTP 403',
    });
    expect(await authorizing).toBeNull();
    expect(account.getState().error).toBe('HTTP 403');
  });

  it("sends a bridge backend's requests under the bridge's address, for the extension host to perform", async () => {
    const host = createHostSide();
    const adapters = createVsCodePlatformAdapters({
      bridge: host.bridge,
      bridgeConfiguration: CONFIGURATION,
    });
    const backend = adapters.bridge!.createBackend({
      bridgeUrl: CONFIGURATION.bridgeUrl,
      serverId: 'server-1',
      pairingToken: 'pairing-1',
      clientId: CONFIGURATION.clientId,
      accessTokenProvider: vi.fn(async () => null),
    });
    const agents = backend.listAgents();
    const message = host.posted.find((candidate) => typeof candidate.id === 'number');
    expect(message).toMatchObject({
      baseUrl: 'https://bridge.test',
      method: 'GET',
      path: '/agents',
    });
    host.answer({ id: message!.id, ok: true, status: 200, data: { agents: ['default'] } });
    expect(await agents).toEqual(['default']);
  });
});
