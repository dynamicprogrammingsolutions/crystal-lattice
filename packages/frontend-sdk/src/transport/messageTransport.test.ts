import { afterEach, describe, expect, it, vi } from 'vitest';

import { FetchTransport } from './fetchTransport';
import {
  MessageTransport,
  type MessageTransportChannel,
  type MessageTransportReplyMessage,
  type MessageTransportRequestMessage,
} from './messageTransport';

afterEach(() => {
  vi.useRealTimers();
});

/** The part of a reply the test writes; the id of the request is added. */
type ReplyBody =
  | { ok: true; status: number; data: any }
  | { ok: false; error: string; name?: string };

/** A channel whose other side is under the test's control. */
function createRecordedChannel() {
  const requests: MessageTransportRequestMessage[] = [];
  const sent: unknown[] = [];
  // Like a real channel, it delivers every reply to every subscriber.
  const subscribers = new Set<(reply: MessageTransportReplyMessage) => void>();
  const channel: MessageTransportChannel = {
    send(message) {
      sent.push(message);
      if (!('cancel' in message)) {
        requests.push(message);
      }
    },
    onReply(handler) {
      subscribers.add(handler);
      return () => {
        subscribers.delete(handler);
      };
    },
  };
  return {
    channel,
    requests,
    sent,
    replyTo(request: MessageTransportRequestMessage, body: ReplyBody) {
      const reply = { id: request.id, ...body } as MessageTransportReplyMessage;
      for (const handler of subscribers) {
        handler(reply);
      }
    },
    isStopped: () => subscribers.size === 0,
  };
}

/**
 * A channel whose other side is a real `FetchTransport`, which is what the
 * main process of a desktop shell does with a request.
 */
function createLoopbackChannel(options: Omit<ConstructorParameters<typeof FetchTransport>[0], 'baseUrl'>) {
  const transports = new Map<string, FetchTransport>();
  const controllers = new Map<number, AbortController>();
  const handlers = new Set<(reply: MessageTransportReplyMessage) => void>();
  const channel: MessageTransportChannel = {
    send(message) {
      if ('cancel' in message) {
        controllers.get(message.id)?.abort();
        return;
      }
      const controller = new AbortController();
      controllers.set(message.id, controller);
      const baseUrl = message.baseUrl ?? '';
      let performing = transports.get(baseUrl);
      if (!performing) {
        performing = new FetchTransport({ ...options, baseUrl });
        transports.set(baseUrl, performing);
      }
      performing
        .request({
          method: message.method,
          path: message.path,
          headers: message.headers,
          body: message.body,
          timeoutMs: message.timeoutMs,
          signal: controller.signal,
        })
        .then(
          (response) => {
            handlers.forEach((handler) => handler({ id: message.id, ok: true, ...response }));
          },
          (error: Error) => {
            handlers.forEach((handler) =>
              handler({ id: message.id, ok: false, error: error.message, name: error.name }),
            );
          },
        );
    },
    onReply(handler) {
      handlers.add(handler);
      return () => {
        handlers.delete(handler);
      };
    },
  };
  return channel;
}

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

describe('MessageTransport over a recorded channel', () => {
  it('sends a request once and settles on the reply that carries its id', async () => {
    const recorded = createRecordedChannel();
    const transport = new MessageTransport({
      channel: recorded.channel,
      baseUrl: 'http://127.0.0.1:8080/',
    });

    const promise = transport.request({
      method: 'POST',
      path: '/sessions',
      headers: { 'X-Trace': '1' },
      body: { agentId: 'a1' },
    });

    expect(recorded.sent).toEqual([
      {
        id: recorded.requests[0].id,
        baseUrl: 'http://127.0.0.1:8080',
        method: 'POST',
        path: '/sessions',
        headers: { 'X-Trace': '1' },
        body: { agentId: 'a1' },
      },
    ]);

    recorded.replyTo(recorded.requests[0], { ok: true, status: 201, data: { id: 's1' } });

    await expect(promise).resolves.toEqual({ status: 201, data: { id: 's1' } });
  });

  it('keeps concurrent requests apart', async () => {
    const recorded = createRecordedChannel();
    const transport = new MessageTransport({ channel: recorded.channel });

    const first = transport.request({ method: 'GET', path: '/agents' });
    const second = transport.request({ method: 'GET', path: '/sessions' });

    recorded.replyTo(recorded.requests[1], { ok: true, status: 200, data: ['session'] });
    recorded.replyTo(recorded.requests[0], { ok: true, status: 200, data: ['agent'] });

    await expect(first).resolves.toEqual({ status: 200, data: ['agent'] });
    await expect(second).resolves.toEqual({ status: 200, data: ['session'] });
  });

  it('sends a cancel message and rejects when the caller aborts, and ignores the reply that follows', async () => {
    const recorded = createRecordedChannel();
    const transport = new MessageTransport({ channel: recorded.channel });
    const controller = new AbortController();

    const promise = transport.request({ method: 'GET', path: '/sessions', signal: controller.signal });
    controller.abort();

    await expect(promise).rejects.toMatchObject({ name: 'AbortError' });
    expect(recorded.sent).toEqual([
      { id: recorded.requests[0].id, method: 'GET', path: '/sessions' },
      { id: recorded.requests[0].id, cancel: true },
    ]);

    recorded.replyTo(recorded.requests[0], { ok: true, status: 200, data: [] });
  });

  it('sends nothing when the caller has already aborted', async () => {
    const recorded = createRecordedChannel();
    const transport = new MessageTransport({ channel: recorded.channel });
    const controller = new AbortController();
    controller.abort();

    await expect(
      transport.request({ method: 'GET', path: '/sessions', signal: controller.signal }),
    ).rejects.toMatchObject({ name: 'AbortError' });
    expect(recorded.sent).toEqual([]);
  });

  it('carries the timeout resolved by the shared rules, then cancels when it passes', async () => {
    vi.useFakeTimers();
    const recorded = createRecordedChannel();
    const transport = new MessageTransport({
      channel: recorded.channel,
      timeoutMsByPathPrefix: [{ pathPrefix: '/sessions/events', timeoutMs: 3000 }],
    });

    const promise = transport.request({ method: 'GET', path: '/sessions/events' });
    const rejection = expect(promise).rejects.toThrow(
      'Request timeout after 3000ms (HTTP GET /sessions/events)',
    );

    expect(recorded.sent).toEqual([
      { id: recorded.requests[0].id, method: 'GET', path: '/sessions/events', timeoutMs: 3000 },
    ]);

    await vi.advanceTimersByTimeAsync(3000);
    await rejection;

    expect(recorded.sent[1]).toEqual({ id: recorded.requests[0].id, cancel: true });
  });

  it('never names two requests alike when transports share a channel', async () => {
    const recorded = createRecordedChannel();
    const first = new MessageTransport({ channel: recorded.channel, baseUrl: 'http://127.0.0.1:8080' });
    const second = new MessageTransport({ channel: recorded.channel, baseUrl: 'http://127.0.0.1:9090' });

    const fromFirst = first.request({ method: 'GET', path: '/agents' });
    const fromSecond = second.request({ method: 'GET', path: '/agents' });
    const [firstRequest, secondRequest] = recorded.requests;
    expect(firstRequest.id).not.toBe(secondRequest.id);

    // Only the second request is answered; the first is still waiting.
    recorded.replyTo(secondRequest, { ok: true, status: 200, data: ['other'] });
    await expect(fromSecond).resolves.toEqual({ status: 200, data: ['other'] });

    let firstSettled = false;
    void fromFirst.then(() => {
      firstSettled = true;
    });
    await Promise.resolve();
    expect(firstSettled).toBe(false);

    recorded.replyTo(firstRequest, { ok: true, status: 200, data: ['default'] });
    await expect(fromFirst).resolves.toEqual({ status: 200, data: ['default'] });
  });

  it('rejects with the error of the other side', async () => {
    const recorded = createRecordedChannel();
    const transport = new MessageTransport({ channel: recorded.channel });

    const promise = transport.request({ method: 'GET', path: '/sessions' });
    recorded.replyTo(recorded.requests[0], { ok: false, error: 'HTTP 500 GET /sessions: no such agent' });

    await expect(promise).rejects.toThrow('HTTP 500 GET /sessions: no such agent');
  });

  it('rejects when the channel cannot carry the request', async () => {
    const recorded = createRecordedChannel();
    const channel: MessageTransportChannel = {
      ...recorded.channel,
      send() {
        throw new Error('The bridge is closed');
      },
    };
    const transport = new MessageTransport({ channel });

    await expect(transport.request({ method: 'GET', path: '/sessions' })).rejects.toThrow(
      'The bridge is closed',
    );
  });

  it('stops delivering replies after dispose, and cancels and rejects what is in flight', async () => {
    const recorded = createRecordedChannel();
    const transport = new MessageTransport({ channel: recorded.channel });

    const promise = transport.request({ method: 'GET', path: '/sessions' });
    transport.dispose();

    await expect(promise).rejects.toMatchObject({ name: 'AbortError' });
    expect(recorded.sent[1]).toEqual({ id: recorded.requests[0].id, cancel: true });
    expect(recorded.isStopped()).toBe(true);
  });
});

describe('MessageTransport with a FetchTransport on the other side', () => {
  it('reaches a server with the body and headers it was given', async () => {
    const fetchImpl = createJsonFetch(201, { id: 's1' });
    const transport = new MessageTransport({
      channel: createLoopbackChannel({ fetchImpl }),
      baseUrl: 'http://127.0.0.1:8080',
    });

    const response = await transport.request({
      method: 'POST',
      path: '/sessions',
      headers: { 'X-Trace': '1' },
      body: { agentId: 'a1' },
    });

    expect(response).toEqual({ status: 201, data: { id: 's1' } });
    expect(fetchImpl).toHaveBeenCalledWith(
      'http://127.0.0.1:8080/sessions',
      expect.objectContaining({
        method: 'POST',
        headers: { 'X-Trace': '1', 'Content-Type': 'application/json' },
        body: JSON.stringify({ agentId: 'a1' }),
      }),
    );
  });

  it("reports the server's rejection", async () => {
    const transport = new MessageTransport({
      channel: createLoopbackChannel({ fetchImpl: createJsonFetch(500, { detail: 'no such agent' }) }),
      baseUrl: 'http://127.0.0.1:8080',
    });

    await expect(
      transport.request({ method: 'POST', path: '/sessions', body: { agentId: 'gone' } }),
    ).rejects.toThrow('HTTP 500 POST /sessions: no such agent');
  });

  it('stops the request on the other side when the caller aborts', async () => {
    const hanging = createHangingFetch();
    const transport = new MessageTransport({
      channel: createLoopbackChannel({ fetchImpl: hanging.fetchImpl }),
      baseUrl: 'http://127.0.0.1:8080',
    });
    const controller = new AbortController();

    const promise = transport.request({ method: 'GET', path: '/sessions', signal: controller.signal });
    await Promise.resolve();
    controller.abort();

    await expect(promise).rejects.toMatchObject({ name: 'AbortError' });
    expect(hanging.wasAborted()).toBe(true);
  });

  it('gives up at the resolved timeout and stops the other side', async () => {
    vi.useFakeTimers();
    const hanging = createHangingFetch();
    const transport = new MessageTransport({
      channel: createLoopbackChannel({ fetchImpl: hanging.fetchImpl }),
      baseUrl: 'http://127.0.0.1:8080',
      defaultRequestTimeoutMs: 200,
    });

    const promise = transport.request({ method: 'GET', path: '/sessions' });
    const rejection = expect(promise).rejects.toThrow('Request timeout after 200ms (HTTP GET /sessions)');

    await vi.advanceTimersByTimeAsync(200);
    await rejection;

    expect(hanging.wasAborted()).toBe(true);
  });
});
