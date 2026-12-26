import { randomUUID } from 'node:crypto';
import { mkdir, readFile, rename, writeFile } from 'node:fs/promises';
import path from 'node:path';

import type { BridgeCredentialStore, StoredBridgeCredential } from '@crystal-lattice/frontend-sdk';

/**
 * What protects the file's secrets on this system. Electron's `safeStorage`
 * stands behind it in the application; a test gives a stand of its own.
 */
export interface Protector {
  isAvailable(): boolean;
  encrypt(plain: string): Buffer;
  decrypt(sealed: Buffer): string;
}

export interface BridgeStoreOptions {
  /** The file the account is kept in, in the application's user-data directory. */
  file: string;
  protector: Protector;
}

/** The file's shape. `credentials` holds what the protector made of each credential. */
interface BridgeStoreFile {
  version: 1;
  /** This installation as the bridge knows it. Made once, and kept. */
  clientId: string;
  credentials: Record<string, string>;
}

async function readStore(file: string): Promise<BridgeStoreFile | null> {
  let text: string;
  try {
    text = await readFile(file, 'utf8');
  } catch {
    return null;
  }
  try {
    const value = JSON.parse(text) as Partial<BridgeStoreFile>;
    if (
      value.version !== 1 ||
      typeof value.clientId !== 'string' ||
      typeof value.credentials !== 'object' ||
      value.credentials === null
    ) {
      return null;
    }
    const credentials: Record<string, string> = {};
    for (const [profileId, sealed] of Object.entries(value.credentials)) {
      if (typeof sealed === 'string') {
        credentials[profileId] = sealed;
      }
    }
    return { version: 1, clientId: value.clientId, credentials };
  } catch {
    return null;
  }
}

/** Writes the file whole, through a neighbor of its own, so a reader never sees half of it. */
async function writeStore(file: string, store: BridgeStoreFile): Promise<void> {
  await mkdir(path.dirname(file), { recursive: true });
  const temporary = `${file}.${process.pid}.tmp`;
  await writeFile(temporary, JSON.stringify(store), { mode: 0o600 });
  await rename(temporary, file);
}

/**
 * The account's credentials and this installation's id, in one file of the
 * user-data directory, with every credential sealed by the system's
 * protector.
 *
 * Where the protector is not available, nothing is kept: a sign-in lasts for
 * the session, and is not written to disk unprotected.
 */
export function createBridgeStore(options: BridgeStoreOptions): {
  credentials: BridgeCredentialStore;
  clientId: () => Promise<string>;
} {
  const { file, protector } = options;
  let store: Promise<BridgeStoreFile> | null = null;
  const session = new Map<string, StoredBridgeCredential>();
  const clientId = randomUUID();

  function load(): Promise<BridgeStoreFile> {
    store ??= readStore(file).then((current) => {
      if (current) {
        return current;
      }
      // A first launch: the installation's id is written down at once, so the
      // next launch knows it. Where that fails, it lasts for the session.
      const fresh: BridgeStoreFile = { version: 1, clientId, credentials: {} };
      return protector.isAvailable()
        ? writeStore(file, fresh).then(
            () => fresh,
            () => fresh,
          )
        : fresh;
    });
    return store;
  }

  /** Writes the file before anyone is told it was written. A failed write is the caller's to hear. */
  async function save(next: BridgeStoreFile): Promise<void> {
    await writeStore(file, next);
    store = Promise.resolve(next);
  }

  if (!protector.isAvailable()) {
    console.warn(
      'Crystal Lattice: protected storage is not available; the bridge account is kept for this session alone.',
    );
  }

  return {
    clientId: async () => (await load()).clientId,
    credentials: {
      async read(profileId) {
        if (!protector.isAvailable()) {
          return session.get(profileId) ?? null;
        }
        const current = await load();
        const sealed = current.credentials[profileId];
        if (sealed === undefined) {
          return null;
        }
        try {
          return JSON.parse(
            protector.decrypt(Buffer.from(sealed, 'base64')),
          ) as StoredBridgeCredential;
        } catch {
          // What cannot be opened is not a credential: another system sealed it, or the file changed.
          return null;
        }
      },
      async write(profileId, credential) {
        if (!protector.isAvailable()) {
          session.set(profileId, credential);
          return;
        }
        const current = await load();
        const sealed = protector.encrypt(JSON.stringify(credential)).toString('base64');
        await save({ ...current, credentials: { ...current.credentials, [profileId]: sealed } });
      },
      async delete(profileId) {
        if (!protector.isAvailable()) {
          session.delete(profileId);
          return;
        }
        const current = await load();
        const credentials = { ...current.credentials };
        delete credentials[profileId];
        await save({ ...current, credentials });
      },
    },
  };
}

/**
 * Electron's `safeStorage` as the file's protector. Whether it is available
 * is asked once, before, with Electron's asynchronous question: the
 * synchronous one is deprecated.
 */
export function safeStorageProtector(
  safeStorage: {
    encryptString(plain: string): Buffer;
    decryptString(sealed: Buffer): string;
  },
  available: boolean,
): Protector {
  return {
    isAvailable: () => available,
    encrypt: (plain) => safeStorage.encryptString(plain),
    decrypt: (sealed) => safeStorage.decryptString(sealed),
  };
}
