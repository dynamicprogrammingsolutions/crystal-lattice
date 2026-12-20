import type { KeyValueStore } from '@crystal-lattice/frontend-sdk';

import { createFetchDirectBackend } from './directBackend';
import type { PlatformAdapters } from './platformAdapters';
import { createWebKeyValueStore } from './webKeyValueStore';

export interface WebPlatformAdaptersOptions {
  /** Replaces the default web storage, for example with an in-memory store in tests. */
  storage?: KeyValueStore;
}

/** The web platform: browser storage and direct HTTP backends. */
export function createWebPlatformAdapters(
  options: WebPlatformAdaptersOptions = {},
): PlatformAdapters {
  return {
    storage: options.storage ?? createWebKeyValueStore(),
    createDirectBackend: createFetchDirectBackend,
  };
}
