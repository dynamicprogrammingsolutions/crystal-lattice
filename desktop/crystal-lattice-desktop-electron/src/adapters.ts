import {
  MessageTransport,
  RestAgentBackend,
  deriveBridgeHttpBaseUrl,
  type AgentBackend,
  type KeyValueStore,
  type MessageTransportChannel,
  type MessageTransportReplyMessage,
} from '@crystal-lattice/frontend-sdk';
import {
  createRemoteBridgeAccount,
  createWebKeyValueStore,
  type BridgeHostCalls,
  type PlatformAdapters,
} from '@crystal-lattice/frontend-web-ui';

import {
  getBridge,
  readBridgeConfiguration,
  type BridgeConfiguration,
  type CrystalLatticeBridge,
} from './bridge';

export interface ElectronPlatformAdaptersOptions {
  /** Replaces the bridge of the preload script, for example with a fake one in tests. */
  bridge?: CrystalLatticeBridge;
  /** Replaces the default storage. */
  storage?: KeyValueStore;
  /** Replaces what the application said about the bridge at start. */
  bridgeConfiguration?: BridgeConfiguration | null;
}

/**
 * The Electron platform for the shared UI.
 *
 * The renderer makes no request of its own: the application process performs
 * every request on its behalf. Storage stays in the renderer, which keeps its
 * data with the application across launches.
 *
 * When the application offers a bridge, the account lives in its process: the
 * page reads the account's state and asks for a sign-in, a sign-out, or a
 * server, and its requests to the bridge take the channel every request takes.
 */
/** Opens the application's answer to a call. A refused call is an error here. */
async function answer(
  bridge: CrystalLatticeBridge,
  kind: string,
  payload: Record<string, unknown>,
): Promise<Record<string, unknown>> {
  const reply: unknown = await bridge.bridgeCall(kind, payload);
  if (typeof reply !== 'object' || reply === null || (reply as { ok?: unknown }).ok !== true) {
    const error =
      typeof reply === 'object' && reply !== null
        ? (reply as { error?: unknown }).error
        : undefined;
    throw new Error(typeof error === 'string' ? error : 'The application did not answer.');
  }
  return reply as Record<string, unknown>;
}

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

  const adapters: PlatformAdapters = {
    storage: options.storage ?? createWebKeyValueStore(),
    createDirectBackend: (baseUrl: string): AgentBackend =>
      new RestAgentBackend({ transport: new MessageTransport({ baseUrl, channel }) }),
  };

  const configuration =
    options.bridgeConfiguration === undefined
      ? readBridgeConfiguration(bridge.bridgeConfiguration)
      : options.bridgeConfiguration;
  if (configuration === null) {
    return adapters;
  }
  const { bridgeUrl, clientId, returnAddress } = configuration;

  // The application answers each call in an envelope; the account wants what
  // it carries, and a refusal as an error.
  const calls: BridgeHostCalls = {
    state: async () => (await answer(bridge, 'bridge.state', {})).state,
    signIn: async () => ({ started: (await answer(bridge, 'bridge.signIn', {})).started === true }),
    signOut: async () => {
      await answer(bridge, 'bridge.signOut', {});
    },
    authorize: async (serverId) => {
      const answer_ = await answer(bridge, 'bridge.authorize', { serverId });
      return { authorization: answer_.authorization, error: answer_.error };
    },
    onChanged: (listener) => bridge.onBridgeChanged(listener),
  };

  return {
    ...adapters,
    connectionTypes: ['direct', 'bridge'],
    bridge: {
      bridgeUrl,
      clientId,
      returnAddress,
      account: createRemoteBridgeAccount({ bridgeUrl, clientId, returnAddress, calls }),
      // The application process performs these under the bridge's address,
      // with what the request needs of the account.
      createBackend: (): AgentBackend =>
        new RestAgentBackend({
          transport: new MessageTransport({ channel, baseUrl: deriveBridgeHttpBaseUrl(bridgeUrl) }),
        }),
    },
  };
}
