import type { KeyValueStore } from '@crystal-lattice/frontend-sdk';

const DATABASE_NAME = 'crystal-lattice-web-ui';
const DATABASE_VERSION = 1;
const STORE_NAME = 'key-value';

function openDatabase(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    if (typeof indexedDB === 'undefined') {
      reject(new Error('IndexedDB is not available.'));
      return;
    }
    const request = indexedDB.open(DATABASE_NAME, DATABASE_VERSION);
    request.onupgradeneeded = () => {
      const database = request.result;
      if (!database.objectStoreNames.contains(STORE_NAME)) {
        database.createObjectStore(STORE_NAME);
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error('Opening IndexedDB failed.'));
    request.onblocked = () => reject(new Error('Opening IndexedDB was blocked.'));
  });
}

class IndexedDbKeyValueStore implements KeyValueStore {
  private readonly database: Promise<IDBDatabase>;

  constructor() {
    this.database = openDatabase();
  }

  /** Resolves when the database is usable and rejects when it is not. */
  verify(): Promise<void> {
    return this.database.then(() => undefined);
  }

  private run<T>(
    mode: IDBTransactionMode,
    operation: (store: IDBObjectStore) => IDBRequest<T>,
  ): Promise<T> {
    return this.database.then(
      (database) =>
        new Promise<T>((resolve, reject) => {
          const transaction = database.transaction(STORE_NAME, mode);
          const request = operation(transaction.objectStore(STORE_NAME));
          let result: T | undefined;
          request.onsuccess = () => {
            result = request.result;
          };
          // Resolve on transaction completion so a write is durable when the caller continues.
          transaction.oncomplete = () => resolve(result as T);
          transaction.onabort = () =>
            reject(transaction.error ?? new Error('The IndexedDB transaction was aborted.'));
          transaction.onerror = () =>
            reject(transaction.error ?? new Error('The IndexedDB transaction failed.'));
        }),
    );
  }

  async get(key: string): Promise<string | null> {
    const value = await this.run<unknown>('readonly', (store) => store.get(key));
    return typeof value === 'string' ? value : null;
  }

  async set(key: string, value: string): Promise<void> {
    await this.run('readwrite', (store) => store.put(value, key));
  }

  async delete(key: string): Promise<void> {
    await this.run('readwrite', (store) => store.delete(key));
  }
}

class MemoryKeyValueStore implements KeyValueStore {
  private readonly values = new Map<string, string>();

  async get(key: string): Promise<string | null> {
    return this.values.get(key) ?? null;
  }

  async set(key: string, value: string): Promise<void> {
    this.values.set(key, value);
  }

  async delete(key: string): Promise<void> {
    this.values.delete(key);
  }
}

function createLocalStorageKeyValueStore(): KeyValueStore | null {
  let storage: Storage;
  try {
    if (typeof localStorage === 'undefined') {
      return null;
    }
    storage = localStorage;
    // Access can throw when storage is disabled; probe before relying on it.
    const probeKey = '__crystal_lattice_probe__';
    storage.setItem(probeKey, '1');
    storage.removeItem(probeKey);
  } catch {
    return null;
  }
  return {
    async get(key: string): Promise<string | null> {
      return storage.getItem(key);
    },
    async set(key: string, value: string): Promise<void> {
      storage.setItem(key, value);
    },
    async delete(key: string): Promise<void> {
      storage.removeItem(key);
    },
  };
}

function createFallbackKeyValueStore(): KeyValueStore {
  return createLocalStorageKeyValueStore() ?? new MemoryKeyValueStore();
}

/**
 * Durable key-value storage for the web platform: IndexedDB when it is
 * available, otherwise localStorage, otherwise memory for the lifetime of the
 * page. The choice is made once, on first use.
 */
export function createWebKeyValueStore(): KeyValueStore {
  const indexedDb = new IndexedDbKeyValueStore();
  const store = indexedDb.verify().then(
    () => indexedDb as KeyValueStore,
    () => createFallbackKeyValueStore(),
  );
  return {
    get: (key: string) => store.then((resolved) => resolved.get(key)),
    set: (key: string, value: string) => store.then((resolved) => resolved.set(key, value)),
    delete: (key: string) => store.then((resolved) => resolved.delete(key)),
  };
}
