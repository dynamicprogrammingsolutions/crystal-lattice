import {
  MessageTransport,
  RestAgentBackend,
  type AgentBackend,
  type KeyValueStore,
} from '@crystal-lattice/frontend-sdk';
import type { PlatformAdapters } from '@crystal-lattice/frontend-web-ui';

import { createWebviewHostBridge, type HostBridge } from './bridge';

export interface VsCodePlatformAdaptersOptions {
  /** Replaces the bridge of the webview, for example with a fake one in tests. */
  bridge?: HostBridge;
}

/**
 * The VS Code platform for the shared UI.
 *
 * The page reaches nothing by itself. Every request to a server travels over
 * the bridge to the extension host, which performs it. Saved connections
 * live in the extension's durable state, because a webview's own storage
 * does not outlive it, and web links open in the system browser through VS
 * Code.
 */
export function createVsCodePlatformAdapters(
  options: VsCodePlatformAdaptersOptions = {},
): PlatformAdapters {
  const bridge = options.bridge ?? createWebviewHostBridge();
  const channel = bridge.createTransportChannel();

  const storage: KeyValueStore = {
    get: async (key) => {
      const reply = await bridge.callHost<{ value: string | null }>('storage.get', { key });
      return reply.value ?? null;
    },
    set: async (key, value) => {
      await bridge.callHost('storage.set', { key, value });
    },
    delete: async (key) => {
      await bridge.callHost('storage.delete', { key });
    },
  };

  return {
    storage,
    openExternalUrl: async (url: string) => {
      const reply = await bridge.callHost<{ opened: boolean }>('openExternal', { url });
      if (reply.opened !== true) {
        throw new Error(`VS Code did not open ${url}.`);
      }
    },
    createDirectBackend: (baseUrl: string): AgentBackend =>
      new RestAgentBackend({ transport: new MessageTransport({ baseUrl, channel }) }),
  };
}
