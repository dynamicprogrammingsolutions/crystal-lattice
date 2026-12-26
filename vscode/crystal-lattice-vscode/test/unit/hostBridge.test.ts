import { MessageRequestHandler, type BridgeReply } from '@crystal-lattice/frontend-sdk';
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

it('answers a request for the settings with the two font sizes, and falls back to the defaults', async () => {
  const custom = createDependencies();
  custom.dependencies.readSettings = () => ({
    kind: 'settings',
    uiFontSize: 16,
    editorFontSize: 18,
  });
  expect(
    await handleWebviewMessage({ kind: 'settings.get', id: 's1' }, custom.dependencies),
  ).toEqual({ kind: 'settings.get', id: 's1', ok: true, uiFontSize: 16, editorFontSize: 18 });

  expect(
    await handleWebviewMessage(
      { kind: 'settings.get', id: 's2' },
      createDependencies().dependencies,
    ),
  ).toEqual({ kind: 'settings.get', id: 's2', ok: true, uiFontSize: 13, editorFontSize: 14 });
});

it('opens a file reference as the page asks, with what the host allows, or says that nothing can', async () => {
  const withOpener = createDependencies();
  const opened: unknown[] = [];
  withOpener.dependencies.openReference = async (reference) => {
    opened.push(reference);
    return 'opened';
  };
  expect(
    await handleWebviewMessage(
      { kind: 'reference.open', id: 'r1', path: 'README.md', line: 3, column: 0, byNameOnly: true },
      withOpener.dependencies,
    ),
  ).toEqual({ kind: 'reference.open', id: 'r1', ok: true, outcome: 'opened' });
  // A position that is not a whole positive number is dropped, not passed on.
  expect(opened).toEqual([{ path: 'README.md', byNameOnly: true, line: 3 }]);

  expect(
    await handleWebviewMessage(
      { kind: 'reference.open', id: 'r2', path: 'a.ts' },
      createDependencies().dependencies,
    ),
  ).toEqual({ kind: 'reference.open', id: 'r2', ok: true, outcome: 'not-opened' });
});

it('puts text on the clipboard of the host, and refuses without one', async () => {
  const copied: string[] = [];
  const custom = createDependencies();
  custom.dependencies.copyText = async (text) => {
    copied.push(text);
  };
  expect(
    await handleWebviewMessage(
      { kind: 'clipboard.write', id: 'c1', text: 'x' },
      custom.dependencies,
    ),
  ).toEqual({
    kind: 'clipboard.write',
    id: 'c1',
    ok: true,
  });
  expect(copied).toEqual(['x']);

  expect(
    await handleWebviewMessage(
      { kind: 'clipboard.write', id: 'c2', text: 'x' },
      createDependencies().dependencies,
    ),
  ).toEqual({
    kind: 'clipboard.write',
    id: 'c2',
    ok: false,
    error: 'A clipboard call carries its text, and the host has a clipboard.',
  });
});

it('shows a web page inside VS Code only for a web address, and only where VS Code can', async () => {
  const shown: string[] = [];
  const custom = createDependencies();
  custom.dependencies.openInEditor = async (url) => {
    shown.push(url);
  };
  expect(
    await handleWebviewMessage(
      { kind: 'openInEditor', id: 'p1', url: 'https://example.com' },
      custom.dependencies,
    ),
  ).toEqual({
    kind: 'openInEditor',
    id: 'p1',
    ok: true,
  });
  expect(shown).toEqual(['https://example.com']);

  // Not a web address, or no browser inside: the call fails, and nothing is shown.
  expect(
    await handleWebviewMessage(
      { kind: 'openInEditor', id: 'p2', url: 'file:///etc/hosts' },
      custom.dependencies,
    ),
  ).toMatchObject({
    ok: false,
  });
  expect(
    await handleWebviewMessage(
      { kind: 'openInEditor', id: 'p3', url: 'https://example.com' },
      createDependencies().dependencies,
    ),
  ).toMatchObject({
    ok: false,
  });
  expect(shown).toEqual(['https://example.com']);
});

describe('the account of a bridge behind the webview', () => {
  it('asks the account for this page, from the closed list, and gives the page the answer', async () => {
    const { dependencies } = createDependencies();
    const calls: unknown[] = [];
    const page = {
      accept: vi.fn(),
      release: vi.fn(),
      dispose: vi.fn(),
      requests: { request: vi.fn() },
    };
    dependencies.bridge = {
      call: vi.fn(async (value: unknown, forPage: unknown): Promise<BridgeReply> => {
        calls.push({ value, page: forPage });
        return {
          ok: true,
          authorization: {
            server: { server_id: 'server-1', display_name: 'Office Mac', computer_name: 'office' },
            serverId: 'server-1',
            pairingToken: 'pairing-1',
          },
        };
      }),
    };
    dependencies.bridgePage = page as never;

    const reply = await handleWebviewMessage(
      { kind: 'bridge.authorize', id: 'call-1', serverId: 'server-1' },
      dependencies,
    );
    expect(reply).toMatchObject({
      kind: 'bridge.authorize',
      id: 'call-1',
      ok: true,
      authorization: { serverId: 'server-1' },
    });
    // The page's call is read again in the service, in the shape it reads.
    expect(calls).toEqual([
      {
        value: { kind: 'bridge.authorize', payload: { serverId: 'server-1' } },
        page,
      },
    ]);
  });

  it('answers a call of the account with an error where the extension offers no bridge', async () => {
    const { dependencies } = createDependencies();
    expect(
      await handleWebviewMessage({ kind: 'bridge.state', id: 'call-2' }, dependencies),
    ).toEqual({
      kind: 'bridge.state',
      id: 'call-2',
      ok: false,
      error: 'This extension offers no bridge.',
    });
  });

  it("gives the page the service's refusal as the call's error", async () => {
    const { dependencies } = createDependencies();
    dependencies.bridge = { call: async () => ({ ok: false, error: 'Unknown call.' }) };
    dependencies.bridgePage = {} as never;
    expect(
      await handleWebviewMessage({ kind: 'bridge.signIn', id: 'call-3' }, dependencies),
    ).toEqual({
      kind: 'bridge.signIn',
      id: 'call-3',
      ok: false,
      error: 'Unknown call.',
    });
  });
});
