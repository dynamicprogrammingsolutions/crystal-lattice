import {
  MessageRequestHandler,
  parseHttpUrl,
  type BridgeReply,
  type PageBridgeRequests,
} from '@crystal-lattice/frontend-sdk';
import type { KeyValueStore } from '@crystal-lattice/frontend-sdk';

import type { FileReference, FileReferenceOutcome } from './fileReference';
import type { HostSettingsNotice } from './hostSettings';

/**
 * The operations the page asks of the extension host that are not requests
 * to a server. A host call carries its `kind` and a string id; a transport
 * message carries neither, and its ids are numbers.
 */
const HOST_CALL_KINDS = new Set([
  'storage.get',
  'storage.set',
  'storage.delete',
  'openExternal',
  'settings.get',
  'reference.open',
  'clipboard.write',
  'openInEditor',
  'bridge.state',
  'bridge.signIn',
  'bridge.signOut',
  'bridge.authorize',
]);

export interface HostCall {
  kind:
    | 'storage.get'
    | 'storage.set'
    | 'storage.delete'
    | 'openExternal'
    | 'settings.get'
    | 'reference.open'
    | 'clipboard.write'
    | 'openInEditor'
    | 'bridge.state'
    | 'bridge.signIn'
    | 'bridge.signOut'
    | 'bridge.authorize';
  id: string;
  [field: string]: unknown;
}

/** The account of a bridge in the extension host, as one page's calls reach it. */
export interface BridgeCallTarget {
  call(value: unknown, page: PageBridgeRequests): Promise<BridgeReply>;
}

export interface HostBridgeDependencies {
  /** Performs the requests to servers. */
  requests: MessageRequestHandler;
  /** The storage that outlives the webview. */
  store: KeyValueStore;
  /** Opens a web link outside VS Code. */
  openExternal: (url: string) => void | Thenable<void>;
  /**
   * The settings of the host that the page follows. The page asks for them
   * when it starts: a message sent before that is not heard.
   */
  readSettings?: () => HostSettingsNotice;
  /** Opens a file reference where the host has an editor. Without it, nothing opens. */
  openReference?: (reference: FileReference) => Promise<FileReferenceOutcome>;
  /** Puts text on the clipboard of the host, for a page that may not use its own. */
  copyText?: (text: string) => Promise<void>;
  /** Shows a web page inside VS Code. Without it, nothing opens. */
  openInEditor?: (url: string) => Promise<void>;
  /** The account of a bridge in the extension host, and this page's requests through the bridge. */
  bridge?: BridgeCallTarget;
  bridgePage?: PageBridgeRequests;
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

const defaultSettings = (): HostSettingsNotice => ({
  kind: 'settings',
  uiFontSize: 13,
  editorFontSize: 14,
});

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
  if (call.kind === 'settings.get') {
    const notice = (dependencies.readSettings ?? defaultSettings)();
    // The result is the notice's two sizes. The reply carries its own `kind`.
    return { uiFontSize: notice.uiFontSize, editorFontSize: notice.editorFontSize };
  }
  if (call.kind === 'reference.open') {
    if (!dependencies.openReference || typeof call.path !== 'string') {
      return { outcome: 'not-opened' };
    }
    const position = (value: unknown): number | undefined =>
      typeof value === 'number' && Number.isInteger(value) && value >= 1 ? value : undefined;
    // A message decides what is asked for; the host decides what opens.
    const reference: FileReference = {
      path: call.path,
      byNameOnly: call.byNameOnly === true,
      ...(position(call.line) === undefined ? {} : { line: position(call.line) }),
      ...(position(call.column) === undefined ? {} : { column: position(call.column) }),
    };
    return { outcome: await dependencies.openReference(reference) };
  }
  if (call.kind === 'openInEditor') {
    if (typeof call.url !== 'string' || !isHttpUrl(call.url) || !dependencies.openInEditor) {
      // Only a web page is shown inside the workbench.
      throw new Error(
        'A page is shown inside VS Code only for a web address, and where VS Code can show one.',
      );
    }
    await dependencies.openInEditor(call.url);
    return {};
  }
  if (call.kind === 'clipboard.write') {
    if (typeof call.text !== 'string' || !dependencies.copyText) {
      throw new Error('A clipboard call carries its text, and the host has a clipboard.');
    }
    await dependencies.copyText(call.text);
    return {};
  }
  if (call.kind === 'storage.get') {
    if (typeof call.key !== 'string') {
      throw new Error('A storage call names its key.');
    }
    return { value: await dependencies.store.get(call.key) };
  }
  if (call.kind.startsWith('bridge.')) {
    // The account lives in the extension host. The call is read again there,
    // from the closed list, and answered for this page alone.
    if (!dependencies.bridge || !dependencies.bridgePage) {
      throw new Error('This extension offers no bridge.');
    }
    const reply = await dependencies.bridge.call(
      {
        kind: call.kind,
        payload: call.kind === 'bridge.authorize' ? { serverId: call.serverId } : {},
      },
      dependencies.bridgePage,
    );
    if (!reply.ok) {
      throw new Error(reply.error);
    }
    // The page gets the answer's fields; that it was an answer stays here.
    const result: Record<string, unknown> = { ...reply };
    delete result.ok;
    return result;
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

function isHttpUrl(url: string): boolean {
  try {
    return ['http:', 'https:'].includes(new URL(url).protocol);
  } catch {
    return false;
  }
}
