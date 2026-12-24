import type { KeyValueStore } from '@crystal-lattice/frontend-sdk';

import { createFetchDirectBackend } from './directBackend';
import type { BridgePlatform, ConnectionType, PlatformAdapters } from './platformAdapters';
import { createWebBridgePlatform } from './webBridge';
import { createWebKeyValueStore } from './webKeyValueStore';

export interface WebPlatformAdaptersOptions {
  /** Replaces the default web storage, for example with an in-memory store in tests. */
  storage?: KeyValueStore;
  /**
   * The bridge the app connects through, with the account that signs in to
   * it. Absent, the app offers the direct connection alone.
   */
  bridge?: { bridgeUrl: string; returnAddress?: string } | BridgePlatform;
  /** The connection types the app offers; both when a bridge is given. */
  connectionTypes?: readonly ConnectionType[];
}

/** The web platform: browser storage, direct HTTP backends, and the bridge's account. */
export function createWebPlatformAdapters(
  options: WebPlatformAdaptersOptions = {},
): PlatformAdapters {
  const bridge =
    options.bridge === undefined
      ? undefined
      : 'createBackend' in options.bridge
        ? options.bridge
        : createWebBridgePlatform(options.bridge.bridgeUrl, {
            returnAddress: options.bridge.returnAddress,
          });
  const connectionTypes = options.connectionTypes ?? (bridge ? ['direct', 'bridge'] : ['direct']);
  return {
    storage: options.storage ?? createWebKeyValueStore(),
    createDirectBackend: createFetchDirectBackend,
    bridge,
    connectionTypes,
  };
}
