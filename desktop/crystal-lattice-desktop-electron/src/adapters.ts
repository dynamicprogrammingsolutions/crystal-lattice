import {
  MessageTransport,
  RestAgentBackend,
  type AgentBackend,
  type KeyValueStore,
  type MessageTransportChannel,
  type MessageTransportReplyMessage,
} from '@crystal-lattice/frontend-sdk';
import { createWebKeyValueStore, type PlatformAdapters } from '@crystal-lattice/frontend-web-ui';

import { getBridge, type CrystalLatticeBridge } from './bridge';

export interface ElectronPlatformAdaptersOptions {
  /** Replaces the bridge of the preload script, for example with a fake one in tests. */
  bridge?: CrystalLatticeBridge;
  /** Replaces the default storage. */
  storage?: KeyValueStore;
}

/**
 * The Electron platform for the shared UI.
 *
 * The renderer makes no request of its own: the application process performs
 * every request on its behalf. Storage stays in the renderer, which keeps its
 * data with the application across launches, and web links open in the system
 * browser.
 */
export function createElectronPlatformAdapters(
  options: ElectronPlatformAdaptersOptions = {},
): PlatformAdapters {
  const bridge = options.bridge ?? getBridge();

  // One subscription to the bridge serves every backend this page creates.
  const replyHandlers = new Set<(reply: MessageTransportReplyMessage) => void>();
  bridge.onReply((reply) => {
    for (const handler of replyHandlers) {
      handler(reply);
    }
  });

  const channel: MessageTransportChannel = {
    send: (message) => {
      bridge.send(message);
    },
    onReply: (handler) => {
      replyHandlers.add(handler);
      return () => {
        replyHandlers.delete(handler);
      };
    },
  };

  return {
    storage: options.storage ?? createWebKeyValueStore(),
    openExternalUrl: async (url: string) => {
      const opened = await bridge.openExternalUrl(url);
      if (!opened) {
        throw new Error(`The desktop application did not open ${url}.`);
      }
    },
    createDirectBackend: (baseUrl: string): AgentBackend =>
      new RestAgentBackend({ transport: new MessageTransport({ baseUrl, channel }) }),
  };
}
