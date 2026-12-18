import type { KeyValueStore } from '@crystal-lattice/frontend-sdk';

/** The state of the extension that outlives VS Code. Only the two methods the store uses. */
export interface DurableState {
  get<T>(key: string): T | undefined;
  update(key: string, value: unknown): Thenable<void>;
}

/** Keys of the shared UI's storage sit under this prefix, apart from anything else the extension keeps. */
const KEY_PREFIX = 'keyValue.';

/**
 * The shared UI's key-value storage, kept by the extension host. A webview's
 * own storage does not outlive it, so saved connections live here instead.
 */
export function createHostStore(state: DurableState): KeyValueStore {
  return {
    get: async (key) => state.get<string>(KEY_PREFIX + key) ?? null,
    set: async (key, value) => {
      await state.update(KEY_PREFIX + key, value);
    },
    delete: async (key) => {
      await state.update(KEY_PREFIX + key, undefined);
    },
  };
}
