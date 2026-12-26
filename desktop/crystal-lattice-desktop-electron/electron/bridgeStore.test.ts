import { mkdtemp, readFile, rm, stat } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import path from 'node:path';

import { afterEach, describe, expect, it } from 'vitest';

import { createBridgeStore, type Protector } from './bridgeStore';

const directories: string[] = [];

afterEach(async () => {
  await Promise.all(
    directories.splice(0).map((directory) => rm(directory, { recursive: true, force: true })),
  );
});

async function storeFile(): Promise<string> {
  const directory = await mkdtemp(path.join(tmpdir(), 'crystal-lattice-store-'));
  directories.push(directory);
  return path.join(directory, 'nested', 'bridge-account.json');
}

/** Seals by reversal: enough to tell sealed from plain, and to model another key. */
function reverser(key: string): Protector {
  return {
    isAvailable: () => true,
    encrypt: (plain) => Buffer.from(`${key}:${[...plain].reverse().join('')}`),
    decrypt: (sealed) => {
      const text = sealed.toString();
      if (!text.startsWith(`${key}:`)) {
        throw new Error('sealed by another key');
      }
      return [...text.slice(key.length + 1)].reverse().join('');
    },
  };
}

const CREDENTIAL = {
  accessToken: 'access-token-plain',
  refreshToken: 'refresh-token-plain',
  expiresAtMs: 1_800_000_000_000,
  tokenEndpoint: 'https://issuer.test/token',
  clientId: 'client',
  issuer: 'https://issuer.test/',
};

describe('the protected store of the bridge account', () => {
  it('keeps a credential sealed, and gives it back', async () => {
    const file = await storeFile();
    const store = createBridgeStore({ file, protector: reverser('key-1') });
    expect(await store.credentials.read('profile-1')).toBeNull();
    await store.credentials.write('profile-1', CREDENTIAL);
    const stored = await readFile(file, 'utf8');
    expect(stored).not.toContain('access-token-plain');
    expect(stored).not.toContain('refresh-token-plain');
    // Reopened, as after a launch.
    const reopened = createBridgeStore({ file, protector: reverser('key-1') });
    expect(await reopened.credentials.read('profile-1')).toEqual(CREDENTIAL);
    await reopened.credentials.delete('profile-1');
    expect(
      await createBridgeStore({ file, protector: reverser('key-1') }).credentials.read('profile-1'),
    ).toBeNull();
  });

  it('gives this installation its id once, and keeps it', async () => {
    const file = await storeFile();
    const first = createBridgeStore({ file, protector: reverser('key-1') });
    const clientId = await first.clientId();
    expect(clientId).toMatch(/^[0-9a-f-]{36}$/);
    const again = createBridgeStore({ file, protector: reverser('key-1') });
    expect(await again.clientId()).toBe(clientId);
  });

  it('a credential another key sealed is not a credential here, and the file is its owner alone to read', async () => {
    const file = await storeFile();
    await createBridgeStore({ file, protector: reverser('key-1') }).credentials.write(
      'profile-1',
      CREDENTIAL,
    );
    expect((await stat(file)).mode & 0o077).toBe(0);
    expect(
      await createBridgeStore({ file, protector: reverser('key-2') }).credentials.read('profile-1'),
    ).toBeNull();
  });

  it('keeps nothing on disk where the protector is not available', async () => {
    const file = await storeFile();
    const unavailable: Protector = { ...reverser('key-1'), isAvailable: () => false };
    const store = createBridgeStore({ file, protector: unavailable });
    await store.credentials.write('profile-1', CREDENTIAL);
    expect(await store.credentials.read('profile-1')).toEqual(CREDENTIAL);
    await expect(stat(file)).rejects.toThrow();
  });

  it('starts over when the file is not what it wrote', async () => {
    const file = await storeFile();
    const store = createBridgeStore({ file, protector: reverser('key-1') });
    await store.credentials.write('profile-1', CREDENTIAL);
    const before = JSON.parse(await readFile(file, 'utf8')) as { clientId: string };
    const again = createBridgeStore({ file, protector: reverser('key-1') });
    await again.credentials.delete('profile-1');
    const after = JSON.parse(await readFile(file, 'utf8')) as {
      clientId: string;
      credentials: unknown;
    };
    expect(after.clientId).toBe(before.clientId);
    expect(after.credentials).toEqual({});
  });
});
