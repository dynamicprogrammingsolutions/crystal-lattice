import { MessageRequestHandler, parseHttpUrl } from '@crystal-lattice/frontend-sdk';
import type { KeyValueStore } from '@crystal-lattice/frontend-sdk';

/**
 * The operations the page asks of the extension host that are not requests
 * to a server. A host call carries its `kind` and a string id; a transport
 * message carries neither, and its ids are numbers.
 */
const HOST_CALL_KINDS = new Set(['storage.get', 'storage.set', 'storage.delete', 'openExternal']);

export interface HostCall {
  kind: 'storage.get' | 'storage.set' | 'storage.delete' | 'openExternal';
  id: string;
  [field: string]: unknown;
}

export interface HostBridgeDependencies {
  /** Performs the requests to servers. */
  requests: MessageRequestHandler;
  /** The storage that outlives the webview. */
  store: KeyValueStore;
  /** Opens a web link outside VS Code. */
  openExternal: (url: string) => void | Thenable<void>;
}

function isHostCall(message: unknown): message is HostCall {
  return (
    typeof message === 'object' &&
    message !== null &&
    !Array.isArray(message) &&
    typeof (message as { kind?: unknown }).kind === 'string' &&
    HOST_CALL_KINDS.has((message as { kind: string }).kind) &&
    typeof (message as { id?: unknown }).id === 'string'
  );
}

function isPlainObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/**
 * A host call names a kind but is not well formed. It is answered, so the
 * page stops waiting, and nothing is done.
 */
function isShapedLikeHostCall(message: unknown): message is { kind: unknown; id: string } {
  return (
    isPlainObject(message) &&
    typeof message.kind === 'string' &&
    typeof message.id === 'string' &&
    'kind' in message
  );
}

async function handleHostCall(
  call: HostCall,
  dependencies: HostBridgeDependencies,
): Promise<Record<string, unknown>> {
  if (call.kind === 'openExternal') {
    // Only a web link opens, so the bridge cannot be used to launch something else.
    const target = parseHttpUrl(call.url);
    if (target === null) {
      return { opened: false };
    }
    await dependencies.openExternal(target);
    return { opened: true };
  }
  if (call.kind === 'storage.get') {
    if (typeof call.key !== 'string') {
      throw new Error('A storage call names its key.');
    }
    return { value: await dependencies.store.get(call.key) };
  }
  if (call.kind === 'storage.set') {
    if (typeof call.key !== 'string' || typeof call.value !== 'string') {
      throw new Error('A storage call names its key and its value.');
    }
    await dependencies.store.set(call.key, call.value);
    return {};
  }
  if (typeof call.key !== 'string') {
    throw new Error('A storage call names its key.');
  }
  await dependencies.store.delete(call.key);
  return {};
}

/**
 * Handles one message that the page sent. Returns the message to send back,
 * or null when the message needs no reply.
 *
 * Two kinds of message share the channel. A host call carries its `kind`, and
 * is answered with the same `kind` and id. Anything else is a message of the
 * shared transport, which the shared request handler reads and checks.
 */
export async function handleWebviewMessage(
  message: unknown,
  dependencies: HostBridgeDependencies,
): Promise<unknown | null> {
  if (isShapedLikeHostCall(message) && !isHostCall(message)) {
    return { kind: message.kind, id: message.id, ok: false, error: 'Unknown call.' };
  }
  if (isHostCall(message)) {
    try {
      return {
        kind: message.kind,
        id: message.id,
        ok: true,
        ...(await handleHostCall(message, dependencies)),
      };
    } catch (error) {
      return {
        kind: message.kind,
        id: message.id,
        ok: false,
        error: error instanceof Error ? error.message : String(error),
      };
    }
  }
  return dependencies.requests.handle(message);
}
