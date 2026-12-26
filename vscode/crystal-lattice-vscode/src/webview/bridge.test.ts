import { afterEach, describe, expect, it, vi } from 'vitest';

import {
  createHostBridge,
  HOST_CALL_TIMEOUT_MS,
  readBridgeConfiguration,
  type HostBridgeOptions,
} from './bridge';

afterEach(() => {
  vi.useRealTimers();
});

/** The extension host's side of the channel, under the test's control. */
function createChannel() {
  const posted: unknown[] = [];
  let deliver: ((message: unknown) => void) | null = null;
  const options: HostBridgeOptions = {
    post: (message) => {
      posted.push(message);
    },
    subscribe: (handler) => {
      deliver = handler;
      return () => {
        deliver = null;
      };
    },
  };
  return {
    options,
    posted,
    answer: (message: unknown) => deliver!(message),
  };
}

describe('the page side of the bridge', () => {
  it('carries transport messages, and gives transport replies only to the transport', async () => {
    const channel = createChannel();
    const bridge = createHostBridge(channel.options);

    const transport = bridge.createTransportChannel();
    const replies: unknown[] = [];
    const stop = transport.onReply((reply) => replies.push(reply));

    transport.send({ id: 1, method: 'GET', path: '/agents' });
    expect(channel.posted).toEqual([{ id: 1, method: 'GET', path: '/agents' }]);

    channel.answer({ id: 1, ok: true, status: 200, data: { agents: [] } });
    // A host call's reply is not a transport reply, not even while that call is the one waiting.
    const call = bridge.callHost('storage.get', { key: 'connections' });
    channel.answer({ kind: 'storage.get', id: 'call-1', ok: true, value: '[]' });
    await expect(call).resolves.toEqual({ value: '[]' });
    expect(replies).toEqual([{ id: 1, ok: true, status: 200, data: { agents: [] } }]);

    stop();
    channel.answer({ id: 2, ok: true, status: 200, data: null });
    expect(replies).toHaveLength(1);
  });

  it('tells a notice from the host to the page, and keeps it from every waiter', async () => {
    const channel = createChannel();
    const bridge = createHostBridge(channel.options);
    const transport = vi.fn();
    const notices = vi.fn();
    bridge.createTransportChannel().onReply(transport);
    const stop = bridge.onNotice(notices);
    const notice = { kind: 'settings', uiFontSize: 16, editorFontSize: 18 };

    channel.answer(notice);

    expect(notices).toHaveBeenCalledTimes(1);
    expect(notices).toHaveBeenCalledWith(notice);
    expect(transport).not.toHaveBeenCalled();
    expect(channel.posted).toEqual([]);

    // The answer to a host call carries its kind too, but it is no notice.
    const call = bridge.callHost('storage.get', { key: 'k' });
    channel.answer({ kind: 'storage.get', id: 'call-1', ok: true, value: null });
    await expect(call).resolves.toEqual({ value: null });
    expect(notices).toHaveBeenCalledTimes(1);

    stop();
    channel.answer(notice);
    expect(notices).toHaveBeenCalledTimes(1);
  });

  it('makes a host call and resolves with its result', async () => {
    const channel = createChannel();
    const bridge = createHostBridge(channel.options);

    const call = bridge.callHost<{ value: string | null }>('storage.get', { key: 'connections' });
    expect(channel.posted).toEqual([{ kind: 'storage.get', id: 'call-1', key: 'connections' }]);

    channel.answer({ kind: 'storage.get', id: 'call-1', ok: true, value: '[]' });
    await expect(call).resolves.toEqual({ value: '[]' });
  });

  it('keeps the calls apart, and rejects the one the host could not perform', async () => {
    const channel = createChannel();
    const bridge = createHostBridge(channel.options);

    const first = bridge.callHost('storage.get', { key: 'a' });
    const second = bridge.callHost('storage.set', { key: 'b', value: '1' });

    channel.answer({ kind: 'storage.set', id: 'call-2', ok: true });
    await expect(second).resolves.toEqual({});
    channel.answer({
      kind: 'storage.get',
      id: 'call-1',
      ok: false,
      error: 'A storage call names its key.',
    });
    await expect(first).rejects.toThrow('A storage call names its key.');
  });

  it('rejects a call that the extension host does not answer in time', async () => {
    vi.useFakeTimers();
    const channel = createChannel();
    const bridge = createHostBridge(channel.options);

    const call = bridge.callHost('storage.get', { key: 'a' });
    const rejection = expect(call).rejects.toThrow(
      'The extension host did not answer storage.get.',
    );
    await vi.advanceTimersByTimeAsync(HOST_CALL_TIMEOUT_MS);
    await rejection;

    // A late answer finds no one waiting, and settles nothing.
    channel.answer({ kind: 'storage.get', id: 'call-1', ok: true, value: 'late' });
  });

  it('fails clearly outside a webview', async () => {
    const { createWebviewHostBridge } = await import('./bridge');
    expect(() => createWebviewHostBridge()).toThrow('The VS Code bridge is missing');
  });
});

describe('the account of a bridge, as the page reads it', () => {
  it('is a notice of its own kind, told to the page and kept from every waiter', () => {
    const channel = createChannel();
    const notices: unknown[] = [];
    const bridge = createHostBridge(channel.options);
    bridge.onNotice((notice) => notices.push(notice));
    const account = {
      kind: 'bridge.changed',
      state: { status: 'signed_in', servers: [], busy: false },
    };
    channel.answer(account);
    expect(notices).toEqual([account]);
  });

  it('reads what was written about the bridge, and refuses what is not a configuration', () => {
    const configuration = {
      bridgeUrl: 'wss://bridge.test/ws/websocket',
      clientId: 'installation-1',
      returnAddress: 'vscode://dynamicprogrammingsolutions.crystal-lattice/sign-in',
    };
    expect(readBridgeConfiguration(configuration)).toEqual(configuration);
    expect(readBridgeConfiguration({ ...configuration, clientId: '' })).toBeNull();
    expect(readBridgeConfiguration('wss://bridge.test')).toBeNull();
    expect(readBridgeConfiguration(undefined)).toBeNull();
  });
});
