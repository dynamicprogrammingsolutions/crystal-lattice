import type { KeyValueStore } from '@crystal-lattice/frontend-sdk';

import { createFetchDirectBackend } from './directBackend';
import type { PlatformAdapters } from './platformAdapters';
import { createWebKeyValueStore } from './webKeyValueStore';

export interface WebPlatformAdaptersOptions {
  /** Replaces the default web storage, for example with an in-memory store in tests. */
  storage?: KeyValueStore;
}

/** The web platform: browser storage, new-tab links, and direct HTTP backends. */
export function createWebPlatformAdapters(
  options: WebPlatformAdaptersOptions = {},
): PlatformAdapters {
  return {
    storage: options.storage ?? createWebKeyValueStore(),
    openExternalUrl: async (url: string) => {
      window.open(url, '_blank', 'noopener,noreferrer');
    },
    createDirectBackend: createFetchDirectBackend,
  };
}
