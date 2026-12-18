import { MessageRequestHandler } from '@crystal-lattice/frontend-sdk';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { handleWebviewMessage, type HostBridgeDependencies } from '../../src/hostBridge';

afterEach(() => {
  vi.restoreAllMocks();
});

function createJsonFetch(status: number, data: unknown) {
  return vi.fn(async () =>
    Response.json(data, {
      status,
      headers: { 'content-type': 'application/json' },
    }),
  ) as unknown as typeof fetch;
}

function createDependencies(options: { fetchImpl?: typeof fetch } = {}) {
  const values = new Map<string, string>();
  const opened: string[] = [];
  const dependencies: HostBridgeDependencies = {
    requests: new MessageRequestHandler({ fetchImpl: options.fetchImpl }),
    store: {
      get: async (key) => values.get(key) ?? null,
      set: async (key, value) => {
        values.set(key, value);
      },
      delete: async (key) => {
        values.delete(key);
      },
    },
    openExternal: (url) => {
      opened.push(url);
    },
  };
  return { dependencies, values, opened, store: dependencies.store };
}

const LIST_AGENTS = { id: 4, baseUrl: 'http://127.0.0.1:8080', method: 'GET', path: '/agents' };

describe('the bridge behind the webview', () => {
  it('performs a request to a server and returns its reply', async () => {
    const fetchImpl = createJsonFetch(200, { agents: ['default'] });
    const { dependencies } = createDependencies({ fetchImpl });

    const reply = await handleWebviewMessage(LIST_AGENTS, dependencies);

    expect(reply).toEqual({ id: 4, ok: true, status: 200, data: { agents: ['default'] } });
    expect(fetchImpl).toHaveBeenCalledWith(
      'http://127.0.0.1:8080/agents',
      expect.objectContaining({ method: 'GET' }),
    );
  });

  it("answers a request it will not perform, so the page doesn't wait", async () => {
    const { dependencies } = createDependencies();

    const reply = await handleWebviewMessage(
      { ...LIST_AGENTS, baseUrl: 'file:///etc' },
      dependencies,
    );

    expect(reply).toMatchObject({ id: 4, ok: false });
  });

  it('reads and writes the storage that outlives the webview', async () => {
    const { dependencies, values } = createDependencies();

    expect(
      await handleWebviewMessage(
        { kind: 'storage.set', id: 'c1', key: 'k', value: 'v' },
        dependencies,
      ),
    ).toEqual({ kind: 'storage.set', id: 'c1', ok: true });
    expect(values.get('k')).toBe('v');
    expect(
      await handleWebviewMessage({ kind: 'storage.get', id: 'c2', key: 'k' }, dependencies),
    ).toEqual({
      kind: 'storage.get',
      id: 'c2',
      ok: true,
      value: 'v',
    });
    expect(
      await handleWebviewMessage({ kind: 'storage.delete', id: 'c3', key: 'k' }, dependencies),
    ).toEqual({ kind: 'storage.delete', id: 'c3', ok: true });
    expect(
      await handleWebviewMessage({ kind: 'storage.get', id: 'c4', key: 'k' }, dependencies),
    ).toMatchObject({ value: null });
  });

  it('opens a web link, and refuses to open anything else', async () => {
    const { dependencies, opened } = createDependencies();

    expect(
      await handleWebviewMessage(
        { kind: 'openExternal', id: 'c1', url: 'https://example.com/docs' },
        dependencies,
      ),
    ).toEqual({ kind: 'openExternal', id: 'c1', ok: true, opened: true });
    expect(
      await handleWebviewMessage(
        { kind: 'openExternal', id: 'c2', url: 'file:///Applications' },
        dependencies,
      ),
    ).toEqual({ kind: 'openExternal', id: 'c2', ok: true, opened: false });
    expect(opened).toEqual(['https://example.com/docs']);
  });

  it('answers a malformed or unknown call with an error, and does nothing', async () => {
    const { dependencies, opened } = createDependencies();

    expect(
      await handleWebviewMessage({ kind: 'storage.set', id: 'c1', key: 'k' }, dependencies),
    ).toMatchObject({
      kind: 'storage.set',
      id: 'c1',
      ok: false,
    });
    expect(
      await handleWebviewMessage({ kind: 'runCommand', id: 'c2', command: 'x' }, dependencies),
    ).toEqual({
      kind: 'runCommand',
      id: 'c2',
      ok: false,
      error: 'Unknown call.',
    });
    expect(opened).toEqual([]);
  });

  it('returns no reply for a message that is not shaped like anything it knows', async () => {
    const { dependencies } = createDependencies();

    expect(await handleWebviewMessage(null, dependencies)).toBeNull();
    expect(await handleWebviewMessage('hello', dependencies)).toBeNull();
    expect(await handleWebviewMessage({ id: 4, cancel: true }, dependencies)).toBeNull();
  });

  it('stops a request when a cancel names it', async () => {
    let aborted = false;
    const fetchImpl = vi.fn((_url: string, init?: RequestInit) => {
      return new Promise<Response>((_resolve, reject) => {
        init?.signal?.addEventListener('abort', () => {
          aborted = true;
          reject(new Error('aborted'));
        });
      });
    }) as unknown as typeof fetch;
    const { dependencies } = createDependencies({ fetchImpl });

    const pending = handleWebviewMessage(LIST_AGENTS, dependencies);
    expect(await handleWebviewMessage({ id: 4, cancel: true }, dependencies)).toBeNull();

    expect(aborted).toBe(true);
    expect(await pending).toMatchObject({ id: 4, ok: false });
  });
});
