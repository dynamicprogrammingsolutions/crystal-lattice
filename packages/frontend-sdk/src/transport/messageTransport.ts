import type {
  HttpMethod,
  PathPrefixTimeoutRule,
  Transport,
  TransportTimeoutRule,
} from './transport';
import { resolveTransportTimeoutMs } from './transport';

/** A request on its way to the side that performs it. The reply carries the same id. */
export interface MessageTransportRequestMessage {
  id: number;
  /** The server to call. It names the server when the performing side serves more than one. */
  baseUrl?: string;
  method: HttpMethod;
  path: string;
  headers?: Record<string, string>;
  body?: any;
  /** The timeout this side resolved. The performing side applies it. */
  timeoutMs?: number;
}

/** Stops the request with this id. */
export interface MessageTransportCancelMessage {
  id: number;
  cancel: true;
}

export type MessageTransportOutgoingMessage =
  | MessageTransportRequestMessage
  | MessageTransportCancelMessage;

/**
 * What the performing side reports for one request. It applies the request
 * with a transport of its own and reports that transport's result, or the
 * message of the error that transport threw.
 */
export type MessageTransportReplyMessage =
  | { id: number; ok: true; status: number; data: any }
  | { id: number; ok: false; error: string; name?: string };

/**
 * The two functions a host provides to carry messages between its sides.
 * Nothing here names a host: the same channel shape serves an inter-process
 * bridge and a webview message port.
 */
export interface MessageTransportChannel {
  /** Carries one message to the side that performs the request. */
  send(message: MessageTransportOutgoingMessage): void;
  /** Delivers the replies. Returns a function that stops the delivery. */
  onReply(handler: (reply: MessageTransportReplyMessage) => void): () => void;
}

interface PendingRequest {
  method: HttpMethod;
  path: string;
  resolve: (response: { status: number; data: any }) => void;
  reject: (error: Error) => void;
  signal: AbortSignal | null;
  timer: ReturnType<typeof setTimeout> | null;
  onAbort: (() => void) | null;
}

/**
 * The next request id. Ids come from one counter for every transport of this
 * module, so transports that share a channel never name two requests alike:
 * a reply is matched to its request by id alone.
 */
let nextMessageId = 1;

function createAbortError(method: HttpMethod, path: string): Error {
  const error = new Error(`Request aborted (HTTP ${method} ${path})`);
  error.name = 'AbortError';
  return error;
}

/**
 * A `Transport` for a renderer that cannot reach the network itself, such as
 * a desktop shell whose main process performs the requests.
 *
 * The backend logic stays on this side. Only the request travels: the
 * transport resolves the timeout with the shared rules, sends the request
 * once, and settles when the reply with the same id arrives. When the caller
 * aborts or the timeout passes, it sends a cancel message so the other side
 * can stop the request.
 *
 * Several transports may share one channel, each for its own server. They
 * draw their request ids from one counter, so a reply always names exactly
 * one request.
 */
export class MessageTransport implements Transport {
  private readonly channel: MessageTransportChannel;
  private readonly baseUrl: string;
  private readonly defaultRequestTimeoutMs?: number;
  private readonly timeoutRules: TransportTimeoutRule[];
  private readonly timeoutMsByPathPrefix: PathPrefixTimeoutRule[];
  private readonly pending = new Map<number, PendingRequest>();
  private readonly stopReplies: () => void;

  constructor(options: {
    channel: MessageTransportChannel;
    baseUrl?: string;
    defaultRequestTimeoutMs?: number;
    timeoutRules?: TransportTimeoutRule[];
    timeoutMsByPathPrefix?: PathPrefixTimeoutRule[];
  }) {
    this.channel = options.channel;
    this.baseUrl = options.baseUrl?.replace(/\/$/, '') ?? '';
    this.defaultRequestTimeoutMs = options.defaultRequestTimeoutMs;
    this.timeoutRules = options.timeoutRules ?? [];
    this.timeoutMsByPathPrefix = options.timeoutMsByPathPrefix ?? [];
    this.stopReplies = options.channel.onReply((reply) => this.settle(reply));
  }

  request<T = any>(req: {
    method: HttpMethod;
    path: string;
    headers?: Record<string, string>;
    body?: any;
    timeoutMs?: number;
    signal?: AbortSignal;
  }): Promise<{ status: number; data: T }> {
    const timeoutMs = resolveTransportTimeoutMs({
      method: req.method,
      path: req.path,
      timeoutMs: req.timeoutMs,
      defaultRequestTimeoutMs: this.defaultRequestTimeoutMs,
      timeoutRules: this.timeoutRules,
      timeoutMsByPathPrefix: this.timeoutMsByPathPrefix,
    });

    if (req.signal?.aborted) {
      return Promise.reject(createAbortError(req.method, req.path));
    }

    const id = nextMessageId++;
    return new Promise<{ status: number; data: T }>((resolve, reject) => {
      const pending: PendingRequest = {
        method: req.method,
        path: req.path,
        resolve: resolve as (response: { status: number; data: any }) => void,
        reject,
        signal: req.signal ?? null,
        timer: null,
        onAbort: null,
      };
      this.pending.set(id, pending);

      if (typeof timeoutMs === 'number') {
        pending.timer = setTimeout(() => this.expire(id, timeoutMs), timeoutMs);
      }
      if (req.signal) {
        pending.onAbort = () => this.cancel(id);
        req.signal.addEventListener('abort', pending.onAbort);
      }

      const message: MessageTransportRequestMessage = { id, method: req.method, path: req.path };
      if (this.baseUrl) {
        message.baseUrl = this.baseUrl;
      }
      if (req.headers) {
        message.headers = req.headers;
      }
      if (req.body !== undefined) {
        message.body = req.body;
      }
      if (typeof timeoutMs === 'number') {
        message.timeoutMs = timeoutMs;
      }

      try {
        this.channel.send(message);
      } catch (err: any) {
        this.forget(id);
        reject(err instanceof Error ? err : new Error(String(err)));
      }
    });
  }

  /** Stops listening and rejects what is in flight, after cancelling it on the other side. */
  dispose(): void {
    this.stopReplies();
    for (const id of [...this.pending.keys()]) {
      this.cancel(id);
    }
  }

  private expire(id: number, timeoutMs: number): void {
    const pending = this.pending.get(id);
    if (!pending) {
      return;
    }
    this.forget(id);
    this.sendCancel(id);
    pending.reject(
      new Error(`Request timeout after ${timeoutMs}ms (HTTP ${pending.method} ${pending.path})`),
    );
  }

  private cancel(id: number): void {
    const pending = this.pending.get(id);
    if (!pending) {
      return;
    }
    this.forget(id);
    this.sendCancel(id);
    pending.reject(createAbortError(pending.method, pending.path));
  }

  private sendCancel(id: number): void {
    try {
      this.channel.send({ id, cancel: true });
    } catch {
      // The other side is already out of reach; nothing left to stop.
    }
  }

  private settle(reply: MessageTransportReplyMessage): void {
    const pending = this.pending.get(reply.id);
    if (!pending) {
      // The request was cancelled, timed out, or is unknown here.
      return;
    }
    this.forget(reply.id);
    if (reply.ok) {
      pending.resolve({ status: reply.status, data: reply.data });
    } else {
      const error = new Error(reply.error);
      if (reply.name) {
        error.name = reply.name;
      }
      pending.reject(error);
    }
  }

  private forget(id: number): void {
    const pending = this.pending.get(id);
    if (!pending) {
      return;
    }
    if (pending.timer) {
      clearTimeout(pending.timer);
    }
    if (pending.signal && pending.onAbort) {
      pending.signal.removeEventListener('abort', pending.onAbort);
    }
    this.pending.delete(id);
  }
}
