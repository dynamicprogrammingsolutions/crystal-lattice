import { FetchTransport } from './fetchTransport';
import type { MessageTransportReplyMessage } from './messageTransport';
import type { HttpMethod, Transport } from './transport';

import { parseHttpUrl } from './httpUrl';

/**
 * A transport for the requests to one address, where `fetch` is not the way:
 * a bridge's, which carries what a request needs of its own.
 */
export interface NamedTransport {
  baseUrl: string;
  transport: Transport;
}

/** The methods the shared SDK sends. A message with another method is not a request. */
const METHODS: readonly string[] = ['GET', 'POST', 'PUT', 'PATCH', 'DELETE'];

/** The reply for a message that names a request this process will not perform. */
export const REFUSED_MESSAGE_ERROR = 'The application refused the request.';

/** A request as this process performs it: every field has been read and checked. */
export interface IncomingRequest {
  id: number;
  /** The server to call, normalized. */
  baseUrl: string;
  method: HttpMethod;
  path: string;
  headers: Record<string, string>;
  body?: unknown;
  timeoutMs?: number;
}

/** The largest timeout a timer accepts. */
const MAX_TIMEOUT_MS = 2_147_483_647;

function isId(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0;
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/** True when the path holds a character that different servers read differently: a backslash, whitespace, or a control character. */
function hasUnsafeCharacter(value: string): boolean {
  for (const character of value) {
    const code = character.charCodeAt(0);
    if (character === '\\' || code <= 0x20 || code === 0x7f) {
      return true;
    }
  }
  return false;
}

/** The path of a request to a server: absolute, and on that server. `//host` names another server. */
function readPath(value: unknown): string | null {
  if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//')) {
    return null;
  }
  return hasUnsafeCharacter(value) ? null : value;
}

function readHeaders(value: unknown): Record<string, string> | null {
  if (value === undefined) {
    return {};
  }
  if (!isPlainObject(value)) {
    return null;
  }
  const headers: Record<string, string> = {};
  for (const [name, header] of Object.entries(value)) {
    // A line break in a header would start another header.
    if (
      typeof header !== 'string' ||
      name.length === 0 ||
      /[\r\n]/.test(name) ||
      /[\r\n]/.test(header)
    ) {
      return null;
    }
    headers[name] = header;
  }
  return headers;
}

/**
 * Reads a request that arrived over the bridge. Returns null when the message
 * is not a request this process will perform.
 */
export function readRequestMessage(value: unknown): IncomingRequest | null {
  if (!isPlainObject(value) || !isId(value.id)) {
    return null;
  }
  const baseUrl = parseHttpUrl(value.baseUrl);
  const path = readPath(value.path);
  const headers = readHeaders(value.headers);
  const method = METHODS.includes(value.method as string) ? (value.method as HttpMethod) : null;
  // A server address carries neither a query nor a fragment.
  if (
    baseUrl === null ||
    /[?#]/.test(baseUrl) ||
    path === null ||
    headers === null ||
    method === null
  ) {
    return null;
  }
  if (
    value.timeoutMs !== undefined &&
    !(
      typeof value.timeoutMs === 'number' &&
      value.timeoutMs > 0 &&
      value.timeoutMs <= MAX_TIMEOUT_MS
    )
  ) {
    return null;
  }

  const request: IncomingRequest = { id: value.id, baseUrl, method, path, headers };
  if (value.body !== undefined) {
    request.body = value.body;
  }
  if (value.timeoutMs !== undefined) {
    request.timeoutMs = value.timeoutMs;
  }
  return request;
}

/** Reads a cancel message: the id of the request to stop, or null. */
export function readCancelMessage(value: unknown): number | null {
  return isPlainObject(value) && value.cancel === true && isId(value.id) ? value.id : null;
}

function describeError(error: unknown): { message: string; name?: string } {
  if (error instanceof Error) {
    // `Error` is the default name; only a more specific one is worth carrying.
    return { message: error.message, name: error.name === 'Error' ? undefined : error.name };
  }
  return { message: String(error) };
}

/**
 * The other side of `MessageTransport`: it performs, in the process that can
 * reach the network, the requests a frontend sends from a page that cannot.
 *
 * Every message is read and checked before anything is sent, because the page
 * is not trusted. A message that is not a request gets nothing. A message
 * that names a request this handler will not perform gets an error reply, so
 * its sender stops waiting.
 */
export class MessageRequestHandler {
  private readonly fetchImpl: typeof fetch | undefined;
  private readonly named: readonly { baseUrl: string; transport: Transport }[];
  private readonly transports = new Map<string, FetchTransport>();
  private readonly controllers = new Map<number, AbortController>();

  constructor(options: { fetchImpl?: typeof fetch; transports?: readonly NamedTransport[] } = {}) {
    this.fetchImpl = options.fetchImpl;
    this.named = (options.transports ?? [])
      .map((entry) => ({ baseUrl: parseHttpUrl(entry.baseUrl), transport: entry.transport }))
      .filter((entry): entry is { baseUrl: string; transport: Transport } => entry.baseUrl !== null);
  }

  /** Handles one message from the renderer. Returns the reply to send back, or null when the message needs none. */
  async handle(message: unknown): Promise<MessageTransportReplyMessage | null> {
    const cancelId = readCancelMessage(message);
    if (cancelId !== null) {
      this.controllers.get(cancelId)?.abort();
      return null;
    }

    const request = readRequestMessage(message);
    if (request === null) {
      // A message that names a request gets an answer, so the sender does not wait for one.
      return isPlainObject(message) && isId(message.id)
        ? { id: message.id, ok: false, error: REFUSED_MESSAGE_ERROR }
        : null;
    }

    const controller = new AbortController();
    // A reused id stops the request that still carries it.
    this.controllers.get(request.id)?.abort();
    this.controllers.set(request.id, controller);

    try {
      const response = await this.transportFor(request.baseUrl).request({
        method: request.method,
        path: request.path,
        headers: request.headers,
        body: request.body,
        timeoutMs: request.timeoutMs,
        signal: controller.signal,
      });
      return { id: request.id, ok: true, ...response };
    } catch (error) {
      const detail = describeError(error);
      return { id: request.id, ok: false, error: detail.message, name: detail.name };
    } finally {
      if (this.controllers.get(request.id) === controller) {
        this.controllers.delete(request.id);
      }
    }
  }

  /** Stops every request in flight, for when the page that sent them is gone. */
  dispose(): void {
    for (const controller of this.controllers.values()) {
      controller.abort();
    }
    this.controllers.clear();
  }

  /** The transport for an address: one named for it, else `fetch` to that server. */
  private transportFor(baseUrl: string): Transport {
    const named = this.named.find((entry) => entry.baseUrl === baseUrl);
    if (named) {
      return named.transport;
    }
    let transport = this.transports.get(baseUrl);
    if (!transport) {
      transport = new FetchTransport({ baseUrl, fetchImpl: this.fetchImpl });
      this.transports.set(baseUrl, transport);
    }
    return transport;
  }
}
