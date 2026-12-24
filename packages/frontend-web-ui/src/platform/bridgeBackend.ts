import {
  HttpBridgeTransport,
  RestAgentBackend,
  type AgentBackend,
} from '@crystal-lattice/frontend-sdk';

import type { BridgeBackendOptions } from './platformAdapters';

/**
 * The default backend over the bridge: the shared SDK's HTTP transport over
 * the bridge and its REST backend. It works wherever `fetch` can reach the
 * bridge, with the account's token supplied as it expires.
 */
export function createHttpBridgeBackend(options: BridgeBackendOptions): AgentBackend {
  return new RestAgentBackend({
    transport: new HttpBridgeTransport({
      bridgeUrl: options.bridgeUrl,
      serverId: options.serverId,
      pairingToken: options.pairingToken,
      clientId: options.clientId,
      accessTokenProvider: options.accessTokenProvider,
    }),
  });
}
