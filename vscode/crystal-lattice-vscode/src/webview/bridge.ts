import type {
  MessageTransportChannel,
  MessageTransportReplyMessage,
} from '@crystal-lattice/frontend-sdk';

import { SETTINGS_NOTICE_KIND, type HostSettingsNotice } from '../hostSettings';

/** The bridge the extension offers, as it was written into the page before the page's script. */
export interface BridgeConfiguration {
  bridgeUrl: string;
  clientId: string;
  returnAddress: string;
}

/** Reads what was written about the bridge; null where it is not a configuration. */
export function readBridgeConfiguration(value: unknown): BridgeConfiguration | null {
  if (typeof value !== 'object' || value === null) {
    return null;
  }
  const { bridgeUrl, clientId, returnAddress } = value as Record<string, unknown>;
  return typeof bridgeUrl === 'string' &&
    bridgeUrl !== '' &&
    typeof clientId === 'string' &&
    clientId !== '' &&
    typeof returnAddress === 'string' &&
    returnAddress !== ''
    ? { bridgeUrl, clientId, returnAddress }
    : null;
}

/** What the page asks of the extension host that is not a request to a server. */
export type HostCallKind =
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

/** The account of a bridge changed in the extension host. Carries its state. */
export const BRIDGE_CHANGED_NOTICE_KIND = 'bridge.changed';

export interface BridgeAccountNotice {
  kind: typeof BRIDGE_CHANGED_NOTICE_KIND;
  state: unknown;
}

/** A message the extension host sends without being asked, which needs no answer. */
export type HostNotice = HostSettingsNotice | BridgeAccountNotice;

const NOTICE_KINDS: readonly string[] = [SETTINGS_NOTICE_KIND, BRIDGE_CHANGED_NOTICE_KIND];

function isHostNotice(message: unknown): message is HostNotice {
  return (
    typeof message === 'object' &&
    message !== null &&
    NOTICE_KINDS.includes(String((message as { kind?: unknown }).kind)) &&
    typeof (message as { id?: unknown }).id !== 'string'
  );
}

/** How long a page waits for the extension host to answer a call. */
export const HOST_CALL_TIMEOUT_MS = 10_000;

export interface HostBridgeOptions {
  /** Carries one message to the extension host. */
  post(message: unknown): void;
  /** Subscribes to the messages the extension host sends. Returns a function that stops it. */
  subscribe(handler: (message: unknown) => void): () => void;
}

export interface HostBridge {
  /** A channel for the shared transport, over the page's messages. */
  createTransportChannel(): MessageTransportChannel;
  /** Asks the extension host for something. Resolves with the result of the call. */
  callHost<T = Record<string, unknown>>(
    kind: HostCallKind,
    payload: Record<string, unknown>,
  ): Promise<T>;
  /** Subscribes to the notices the extension host sends. Returns a function that stops it. */
  onNotice(handler: (notice: HostNotice) => void): () => void;
}

interface HostCallReply {
  kind?: unknown;
  id?: unknown;
  ok?: unknown;
  error?: unknown;
  [field: string]: unknown;
}

interface PendingCall {
  resolve: (value: Record<string, unknown>) => void;
  reject: (error: Error) => void;
  timer: ReturnType<typeof setTimeout>;
}

// A host call reply carries its kind and a string id; a transport reply carries neither.
function isHostCallReply(message: unknown): message is HostCallReply {
  return (
    typeof message === 'object' &&
    message !== null &&
    typeof (message as HostCallReply).kind === 'string' &&
    typeof (message as HostCallReply).id === 'string'
  );
}

/**
 * The page's side of the bridge to the extension host.
 *
 * Two kinds of message share the channel. Host calls carry their kind and are
 * answered with the same kind and id. The messages of the shared transport
 * carry neither, so each reply reaches its own waiter. A notice from the host
 * carries its kind and no id; it is told to the page and reaches no waiter.
 */
export function createHostBridge(options: HostBridgeOptions): HostBridge {
  const transportHandlers = new Set<(reply: MessageTransportReplyMessage) => void>();
  const noticeListeners = new Set<(notice: HostNotice) => void>();
  const pendingCalls = new Map<string, PendingCall>();
  let nextCallId = 0;

  options.subscribe((message) => {
    // A notice carries its kind and no id. It is told to the page before a
    // reply is looked for, and never reaches the transport.
    if (isHostNotice(message)) {
      for (const listener of noticeListeners) {
        listener(message);
      }
      return;
    }
    if (isHostCallReply(message)) {
      const pending = pendingCalls.get(message.id as string);
      if (!pending) {
        // The call was answered already, or its answer came too late.
        return;
      }
      pendingCalls.delete(message.id as string);
      clearTimeout(pending.timer);
      if (message.ok === true) {
        // The result is the reply without the three fields that route it.
        const result: Record<string, unknown> = {};
        for (const [field, value] of Object.entries(message)) {
          if (field !== 'kind' && field !== 'id' && field !== 'ok') {
            result[field] = value;
          }
        }
        pending.resolve(result);
      } else {
        pending.reject(
          new Error(
            typeof message.error === 'string'
              ? message.error
              : `The extension host did not perform ${String(message.kind)}.`,
          ),
        );
      }
      return;
    }
    for (const handler of transportHandlers) {
      handler(message as MessageTransportReplyMessage);
    }
  });

  return {
    createTransportChannel: () => ({
      send: (message) => {
        options.post(message);
      },
      onReply: (handler) => {
        transportHandlers.add(handler);
        return () => {
          transportHandlers.delete(handler);
        };
      },
    }),
    onNotice: (handler) => {
      noticeListeners.add(handler);
      return () => {
        noticeListeners.delete(handler);
      };
    },
    callHost: <T>(kind: HostCallKind, payload: Record<string, unknown>) =>
      new Promise<T>((resolve, reject) => {
        const id = `call-${++nextCallId}`;
        const timer = setTimeout(() => {
          pendingCalls.delete(id);
          reject(new Error(`The extension host did not answer ${kind}.`));
        }, HOST_CALL_TIMEOUT_MS);
        pendingCalls.set(id, {
          resolve: (value) => resolve(value as T),
          reject,
          timer,
        });
        options.post({ kind, id, ...payload });
      }),
  };
}

/** The bridge of a real webview: the API that VS Code gives the page, and its `message` events. */
function webviewOptions(): HostBridgeOptions {
  const api = acquireVsCodeApi();
  return {
    post: (message) => {
      api.postMessage(message);
    },
    subscribe: (handler) => {
      const listener = (event: MessageEvent<unknown>) => handler(event.data);
      window.addEventListener('message', listener);
      return () => window.removeEventListener('message', listener);
    },
  };
}

/** The bridge of the page, as VS Code provides it. Fails clearly outside a webview. */
export function createWebviewHostBridge(): HostBridge {
  if (typeof acquireVsCodeApi !== 'function') {
    throw new Error('The VS Code bridge is missing: this page does not run inside a webview.');
  }
  return createHostBridge(webviewOptions());
}
