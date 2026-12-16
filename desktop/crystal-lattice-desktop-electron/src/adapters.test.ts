import { describe, expect, it } from 'vitest';
import type {
  MessageTransportOutgoingMessage,
  MessageTransportReplyMessage,
} from '@crystal-lattice/frontend-sdk';

import { createElectronPlatformAdapters } from './adapters';
import type { CrystalLatticeBridge } from './bridge';

/** A bridge whose other side is under the test's control. */
function createFakeBridge() {
  const sent: MessageTransportOutgoingMessage[] = [];
  const opened: string[] = [];
  let deliver: ((reply: MessageTransportReplyMessage) => void) | null = null;
  let acceptsExternalUrl = true;
  const bridge: CrystalLatticeBridge = {
    send(message) {
      sent.push(message);
    },
    onReply(handler) {
      deliver = handler;
    },
    async openExternalUrl(url) {
      opened.push(url);
      return acceptsExternalUrl;
    },
  };
  return {
    bridge,
    sent,
    opened,
    replyTo(message: MessageTransportOutgoingMessage, body: MessageTransportReplyMessage) {
      deliver!({ ...body, id: message.id } as MessageTransportReplyMessage);
    },
    refuseExternalUrls() {
      acceptsExternalUrl = false;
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

  it('opens a web link through the bridge, and reports when the application refuses it', async () => {
    const fake = createFakeBridge();
    const adapters = createElectronPlatformAdapters({ bridge: fake.bridge });

    await adapters.openExternalUrl('https://example.com/docs');
    expect(fake.opened).toEqual(['https://example.com/docs']);

    fake.refuseExternalUrls();
    await expect(adapters.openExternalUrl('file:///Applications')).rejects.toThrow(
      'The desktop application did not open file:///Applications.',
    );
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
