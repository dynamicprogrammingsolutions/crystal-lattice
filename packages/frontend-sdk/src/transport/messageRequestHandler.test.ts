import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { parseHttpUrl } from './httpUrl';
import { MessageRequestHandler, REFUSED_MESSAGE_ERROR } from './messageRequestHandler';

afterEach(() => {
  vi.useRealTimers();
});

function createJsonFetch(status: number, data: unknown) {
  return vi.fn(async () =>
    Response.json(data, {
      status,
      headers: { 'content-type': 'application/json' },
    }),
  ) as unknown as typeof fetch;
}

function createHangingFetch() {
  let aborted = false;
  const fetchImpl = vi.fn((_url: string, init?: RequestInit) => {
    return new Promise<Response>((_resolve, reject) => {
      init?.signal?.addEventListener('abort', () => {
        aborted = true;
        reject(new Error('aborted'));
      });
    });
  });
  return {
    fetchImpl: fetchImpl as unknown as typeof fetch,
    wasAborted: () => aborted,
  };
}

const LIST_AGENTS = {
  id: 1,
  baseUrl: 'http://127.0.0.1:8080',
  method: 'GET',
  path: '/agents',
};

describe('MessageRequestHandler', () => {
  it('performs a request for the server named in the message, with its body and headers', async () => {
    const fetchImpl = createJsonFetch(201, { id: 's1' });
    const handler = new MessageRequestHandler({ fetchImpl });

    const reply = await handler.handle({
      id: 7,
      baseUrl: 'http://192.168.8.10:9000',
      method: 'POST',
      path: '/sessions',
      headers: { 'X-Trace': '1' },
      body: { agentId: 'a1' },
    });

    expect(reply).toEqual({ id: 7, ok: true, status: 201, data: { id: 's1' } });
    expect(fetchImpl).toHaveBeenCalledWith(
      'http://192.168.8.10:9000/sessions',
      expect.objectContaining({
        method: 'POST',
        headers: { 'X-Trace': '1', 'Content-Type': 'application/json' },
        body: JSON.stringify({ agentId: 'a1' }),
      }),
    );
  });

  it("reports the server's rejection and the transport's error", async () => {
    const handler = new MessageRequestHandler({
      fetchImpl: createJsonFetch(500, { detail: 'no such agent' }),
    });

    const reply = await handler.handle({ ...LIST_AGENTS, method: 'POST', path: '/sessions' });

    expect(reply).toEqual({
      id: 1,
      ok: false,
      error: 'HTTP 500 POST /sessions: no such agent',
      name: undefined,
    });
  });

  it('refuses what is not a request it will perform, and sends nothing', async () => {
    const fetchImpl = createJsonFetch(200, {});
    const handler = new MessageRequestHandler({ fetchImpl });

    const refused = [
      { ...LIST_AGENTS, baseUrl: 'file:///Applications' },
      { ...LIST_AGENTS, baseUrl: 'ftp://127.0.0.1:8080' },
      { ...LIST_AGENTS, baseUrl: 'http://user:secret@127.0.0.1:8080' },
      { ...LIST_AGENTS, baseUrl: 'http://127.0.0.1:8080?x=1' },
      { ...LIST_AGENTS, baseUrl: 'not an address' },
      { ...LIST_AGENTS, baseUrl: undefined },
      { ...LIST_AGENTS, path: 'agents' },
      { ...LIST_AGENTS, path: '//other.example/agents' },
      { ...LIST_AGENTS, path: '/agents\nX-Injected: 1' },
      { ...LIST_AGENTS, method: 'TRACE' },
      { ...LIST_AGENTS, headers: { 'X-Trace': '1\r\nX-Injected: 1' } },
      { ...LIST_AGENTS, headers: ['X-Trace'] },
      { ...LIST_AGENTS, timeoutMs: -1 },
    ];

    for (const message of refused) {
      expect(await handler.handle(message)).toEqual({
        id: 1,
        ok: false,
        error: REFUSED_MESSAGE_ERROR,
      });
    }
    expect(fetchImpl).not.toHaveBeenCalled();
  });

  it('returns no reply for a message that is not shaped like a request', async () => {
    const handler = new MessageRequestHandler();

    expect(await handler.handle(null)).toBeNull();
    expect(await handler.handle('hello')).toBeNull();
    expect(await handler.handle({ method: 'GET', path: '/agents' })).toBeNull();
    // Nothing could match a reply to a request whose id is not a number.
    expect(await handler.handle({ ...LIST_AGENTS, id: '1' })).toBeNull();
  });

  it('stops a request when a cancel names it', async () => {
    const hanging = createHangingFetch();
    const handler = new MessageRequestHandler({ fetchImpl: hanging.fetchImpl });

    const pending = handler.handle(LIST_AGENTS);
    expect(await handler.handle({ id: 1, cancel: true })).toBeNull();

    expect(hanging.wasAborted()).toBe(true);
    expect(await pending).toMatchObject({ id: 1, ok: false });
  });

  it('applies the timeout the message carries', async () => {
    vi.useFakeTimers();
    const hanging = createHangingFetch();
    const handler = new MessageRequestHandler({ fetchImpl: hanging.fetchImpl });

    const pending = handler.handle({ ...LIST_AGENTS, path: '/slow', timeoutMs: 100 });
    await vi.advanceTimersByTimeAsync(100);

    expect(await pending).toEqual({
      id: 1,
      ok: false,
      error: 'Request timeout after 100ms (HTTP GET /slow)',
    });
    expect(hanging.wasAborted()).toBe(true);
  });

  it('stops every request in flight when it is disposed', async () => {
    const hanging = createHangingFetch();
    const handler = new MessageRequestHandler({ fetchImpl: hanging.fetchImpl });

    const pending = handler.handle(LIST_AGENTS);
    handler.dispose();

    expect(hanging.wasAborted()).toBe(true);
    expect(await pending).toMatchObject({ id: 1, ok: false });
  });
});

describe('parseHttpUrl', () => {
  it('normalizes a server address and keeps the parts of a link', () => {
    expect(parseHttpUrl('http://127.0.0.1:8080')).toBe('http://127.0.0.1:8080');
    expect(parseHttpUrl('http://127.0.0.1:8080/')).toBe('http://127.0.0.1:8080');
    expect(parseHttpUrl('https://example.com/docs?a=1#part')).toBe('https://example.com/docs?a=1#part');
    expect(parseHttpUrl('HTTPS://example.com/a/')).toBe('https://example.com/a/');
  });

  it('refuses anything that is not a plain web address', () => {
    for (const value of [
      'file:///Applications',
      'ftp://127.0.0.1/',
      'mailto:a@example.com',
      'vscode://x/y',
      'http://user:secret@example.com/',
      'not an address',
      '',
      42,
      null,
      undefined,
      'https://example.com/' + 'a'.repeat(2100),
    ]) {
      expect(parseHttpUrl(value)).toBeNull();
    }
  });
});

describe('transports named by address', () => {
  const bridgeRequest = vi.fn(async () => ({
    status: 200,
    data: { via: 'bridge' },
  }));
  const bridge = {
    baseUrl: 'https://bridge.test/',
    transport: { request: bridgeRequest },
  };
  beforeEach(() => {
    bridgeRequest.mockClear();
  });

  it('goes to the transport named for an address, and over fetch to any other', async () => {
    const fetchImpl = createJsonFetch(200, { via: 'fetch' });
    const handler = new MessageRequestHandler({
      fetchImpl,
      transports: [bridge],
    });
    const throughBridge = await handler.handle({
      ...LIST_AGENTS,
      baseUrl: 'https://bridge.test',
    });
    expect(throughBridge).toEqual({
      id: 1,
      ok: true,
      status: 200,
      data: { via: 'bridge' },
    });
    expect(fetchImpl).not.toHaveBeenCalled();
    const overFetch = await handler.handle({ ...LIST_AGENTS, id: 2 });
    expect(overFetch).toEqual({
      id: 2,
      ok: true,
      status: 200,
      data: { via: 'fetch' },
    });
    expect(fetchImpl).toHaveBeenCalledTimes(1);
  });

  it('names an address written with or without its trailing slash alike', async () => {
    const handler = new MessageRequestHandler({
      fetchImpl: createJsonFetch(500, {}),
      transports: [
        { baseUrl: 'http://localhost:4000', transport: bridge.transport },
      ],
    });
    const reply = await handler.handle({
      ...LIST_AGENTS,
      baseUrl: 'http://localhost:4000',
    });
    expect(reply).toMatchObject({ ok: true, data: { via: 'bridge' } });
  });

  it('an entry whose address is not an http address names nothing, and breaks nothing', async () => {
    const fetchImpl = createJsonFetch(200, { via: 'fetch' });
    const handler = new MessageRequestHandler({
      fetchImpl,
      transports: [
        { baseUrl: 'ftp://bridge.test', transport: bridge.transport },
      ],
    });
    const refused = await handler.handle({
      ...LIST_AGENTS,
      baseUrl: 'ftp://bridge.test',
    });
    expect(refused).toEqual({ id: 1, ok: false, error: REFUSED_MESSAGE_ERROR });
    expect(bridgeRequest).not.toHaveBeenCalledWith(
      expect.objectContaining({ path: '/agents' }),
    );
  });
});
