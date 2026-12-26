import {
  MessageTransport,
  RestAgentBackend,
  deriveBridgeHttpBaseUrl,
  type AgentBackend,
  type KeyValueStore,
} from '@crystal-lattice/frontend-sdk';
import {
  createRemoteBridgeAccount,
  type BridgeHostCalls,
  type PlatformAdapters,
} from '@crystal-lattice/frontend-web-ui';

import {
  BRIDGE_CHANGED_NOTICE_KIND,
  createWebviewHostBridge,
  readBridgeConfiguration,
  type BridgeConfiguration,
  type HostBridge,
} from './bridge';

export interface VsCodePlatformAdaptersOptions {
  /** Replaces the bridge of the webview, for example with a fake one in tests. */
  bridge?: HostBridge;
  /** Replaces what the extension host wrote into the page about the bridge. */
  bridgeConfiguration?: BridgeConfiguration | null;
}

/**
 * What the shared UI needs from VS Code to function.
 *
 * The page reaches nothing by itself. Every request to a server travels over
 * the bridge to the extension host, which performs it. Saved connections
 * live in the extension's durable state, because a webview's own storage
 * does not outlive it.
 *
 * When the extension offers a bridge, the account lives in the extension
 * host: the page reads the account's state and asks for a sign-in, a
 * sign-out, or a server, and its requests to the bridge take the channel
 * every request takes.
 *
 * What VS Code adds to the UI is not here: it is composed where the app is
 * mounted (`main.tsx`), with the components the shell passes.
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

  const adapters: PlatformAdapters = {
    storage,
    createDirectBackend: (baseUrl: string): AgentBackend =>
      new RestAgentBackend({ transport: new MessageTransport({ baseUrl, channel }) }),
  };

  const configuration =
    options.bridgeConfiguration === undefined
      ? readBridgeConfiguration(globalThis.window?.__CRYSTAL_LATTICE_BRIDGE__)
      : options.bridgeConfiguration;
  if (configuration === null) {
    return adapters;
  }
  const { bridgeUrl, clientId, returnAddress } = configuration;

  const calls: BridgeHostCalls = {
    state: async () => (await bridge.callHost<{ state: unknown }>('bridge.state', {})).state,
    signIn: async () => {
      const reply = await bridge.callHost<{ started?: unknown }>('bridge.signIn', {});
      return { started: reply.started === true };
    },
    signOut: async () => {
      await bridge.callHost('bridge.signOut', {});
    },
    authorize: async (serverId) => {
      const reply = await bridge.callHost<{
        authorization: unknown;
        error?: unknown;
      }>('bridge.authorize', { serverId });
      return { authorization: reply.authorization, error: reply.error };
    },
    // The extension host tells the page whenever the account changed.
    onChanged: (listener) =>
      bridge.onNotice((notice) => {
        // The settings notice shares the channel; the account's is the other kind.
        if (notice.kind === BRIDGE_CHANGED_NOTICE_KIND) {
          listener(notice.state);
        }
      }),
  };

  return {
    ...adapters,
    connectionTypes: ['direct', 'bridge'],
    bridge: {
      bridgeUrl,
      clientId,
      returnAddress,
      account: createRemoteBridgeAccount({ bridgeUrl, clientId, returnAddress, calls }),
      // The extension host performs these under the bridge's address, with
      // what the request needs of the account.
      createBackend: (): AgentBackend =>
        new RestAgentBackend({
          transport: new MessageTransport({ channel, baseUrl: deriveBridgeHttpBaseUrl(bridgeUrl) }),
        }),
    },
  };
}
