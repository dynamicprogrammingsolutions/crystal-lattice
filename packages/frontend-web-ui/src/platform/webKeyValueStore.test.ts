import { afterEach, expect, it, vi } from 'vitest';

import { createWebPlatformAdapters } from './webPlatformAdapters';
import { createWebKeyValueStore } from './webKeyValueStore';

afterEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
});

it('falls back to localStorage where IndexedDB is unavailable, and persists there', async () => {
  // The test environment has no IndexedDB, which is the fallback condition.
  expect(typeof globalThis.indexedDB).toBe('undefined');

  const store = createWebKeyValueStore();

  await store.set('saved', JSON.stringify({ id: 'connection-1' }));

  expect(await store.get('saved')).toBe('{"id":"connection-1"}');
  expect(localStorage.getItem('saved')).toBe('{"id":"connection-1"}');
  expect(await store.get('missing')).toBeNull();

  await store.delete('saved');

  expect(await store.get('saved')).toBeNull();
});

it('keeps working in memory when neither IndexedDB nor localStorage is usable', async () => {
  const setItem = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
    throw new Error('Storage is disabled');
  });
  const getItem = vi.spyOn(Storage.prototype, 'getItem').mockImplementation(() => {
    throw new Error('Storage is disabled');
  });

  const store = createWebKeyValueStore();

  await store.set('key', 'value');

  expect(await store.get('key')).toBe('value');
  await store.delete('key');
  expect(await store.get('key')).toBeNull();
  expect(setItem).toHaveBeenCalled();
  expect(getItem).not.toHaveBeenCalled();
});

it('resolves a write only after it is durable, and reports a failed write', async () => {
  const failing = vi.spyOn(Storage.prototype, 'setItem').mockImplementation(() => {
    throw new Error('QuotaExceededError');
  });
  // Make the probe succeed but the real write fail.
  failing.mockImplementationOnce(() => undefined);

  const store = createWebKeyValueStore();

  await expect(store.set('too-large', 'x'.repeat(10))).rejects.toThrow('QuotaExceededError');
});

it('the web adapters use the storage the host provides', async () => {
  const values = new Map<string, string>();
  const adapters = createWebPlatformAdapters({
    storage: {
      get: async (key) => values.get(key) ?? null,
      set: async (key, value) => {
        values.set(key, value);
      },
      delete: async (key) => {
        values.delete(key);
      },
    },
  });

  await adapters.storage.set('key', 'value');

  expect(values.get('key')).toBe('value');
  expect(adapters.createDirectBackend('http://127.0.0.1:1/').kind).toBe('rest');
});
