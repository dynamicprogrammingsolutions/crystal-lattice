import { createServer } from 'node:http';
import path from 'node:path';

import {
  LOGIN_TIMEOUT_MS,
  createHostBridgeService,
  type BridgeAccountSnapshot,
  type BridgeAuthorization,
  type PageBridgeRequests,
} from '@crystal-lattice/frontend-sdk';

import { createBridgeStore, type Protector } from './bridgeStore';
import {
  SIGN_IN_LOOPBACK_PORTS,
  loopbackReturnAddress,
  waitForLoopbackReturn,
} from './loopbackReceiver';

/** What a page asks of the account. Each kind is one need; anything else is not a call. */
export type BridgeCall =
  | { kind: 'bridge.state' }
  | { kind: 'bridge.signIn' }
  | { kind: 'bridge.signOut' }
  | { kind: 'bridge.authorize'; serverId: string };

/** What the application answers a call with. */
export type BridgeReply =
  | {
      ok: true;
      state?: BridgeAccountSnapshot;
      started?: boolean;
      authorization?: BridgeAuthorization | null;
      error?: string | null;
    }
  | { ok: false; error: string };

const KINDS = new Set(['bridge.state', 'bridge.signIn', 'bridge.signOut', 'bridge.authorize']);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/** Reads a call that arrived from the page. Null when it is not one of the known calls. */
export function readBridgeCall(value: unknown): BridgeCall | null {
  if (!isRecord(value) || typeof value.kind !== 'string' || !KINDS.has(value.kind)) {
    return null;
  }
  if (value.kind === 'bridge.authorize') {
    return isRecord(value.payload) &&
      typeof value.payload.serverId === 'string' &&
      value.payload.serverId !== ''
      ? { kind: value.kind, serverId: value.payload.serverId }
      : null;
  }
  return { kind: value.kind } as BridgeCall;
}

/** What the page is told at start, to name the bridge it may connect through. */
export interface BridgeConfiguration {
  bridgeUrl: string;
  clientId: string;
  returnAddress: string;
}

export interface DesktopBridgeServiceOptions {
  bridgeUrl: string;
  /** The application's user-data directory, where the account is kept. */
  userDataPath: string;
  protector: Protector;
  /** Opens the sign-in page in the system browser. */
  open(url: string): Promise<void>;
  fetchImpl?: typeof fetch;
  /** Told whenever the account's state changes, to tell the window in turn. */
  onChanged(state: BridgeAccountSnapshot): void;
}

export interface DesktopBridgeService {
  readonly configuration: BridgeConfiguration;
  /** The bridge's address for HTTP, which names its transport in the request handler. */
  readonly httpBaseUrl: string;
  /** The requests of one window's page. Made for a window, disposed with it. */
  openPage(): PageBridgeRequests;
  /** Answers one call of the page. */
  call(value: unknown, page: PageBridgeRequests): Promise<BridgeReply>;
}

/** Whether a loopback port can be listened on now. */
function portIsFree(port: number): Promise<boolean> {
  return new Promise((resolve) => {
    const server = createServer();
    server.once('error', () => resolve(false));
    server.listen(port, '127.0.0.1', () => {
      server.close(() => resolve(true));
    });
  });
}

/**
 * The account of the bridge in the application process: the sign-in core
 * with the protected store of the user-data directory, the system browser for
 * the sign-in page, and a loopback port for the return.
 *
 * Of the two ports the provider is registered to, the first that is free
 * when a sign-in starts is the one told to the provider and listened on.
 */
export async function createDesktopBridgeService(
  options: DesktopBridgeServiceOptions,
): Promise<DesktopBridgeService> {
  const store = createBridgeStore({
    file: path.join(options.userDataPath, 'bridge-account.json'),
    protector: options.protector,
  });
  const clientId = await store.clientId();
  const returnAddress = loopbackReturnAddress(SIGN_IN_LOOPBACK_PORTS[0]);

  const service = createHostBridgeService({
    bridgeUrl: options.bridgeUrl,
    clientId,
    returnAddress,
    credentials: store.credentials,
    fetchImpl: options.fetchImpl,
    redirect: {
      open: (url) => options.open(url),
      waitForCallback: (redirectUri, signal) =>
        waitForLoopbackReturn({
          ports: [Number(new URL(redirectUri).port)],
          timeoutMs: LOGIN_TIMEOUT_MS,
          signal,
        }),
    },
    reserveReturnAddress: async () => {
      for (const port of SIGN_IN_LOOPBACK_PORTS) {
        if (await portIsFree(port)) {
          return loopbackReturnAddress(port);
        }
      }
      throw new Error('bridge_auth_no_return_receiver');
    },
  });
  service.account.subscribe(() => options.onChanged(service.account.getState()));
  void service.account.check();

  return {
    configuration: { bridgeUrl: options.bridgeUrl, clientId, returnAddress },
    httpBaseUrl: service.httpBaseUrl,
    openPage: () => service.openPage(),
    async call(value, page) {
      const call = readBridgeCall(value);
      if (call === null) {
        return { ok: false, error: 'Unknown call.' };
      }
      const { account } = service;
      try {
        if (call.kind === 'bridge.state') {
          return { ok: true, state: account.getState() };
        }
        if (call.kind === 'bridge.signIn') {
          // Started, and not awaited: the page is told when the state changes.
          void account.signIn();
          return { ok: true, started: true };
        }
        if (call.kind === 'bridge.signOut') {
          await account.signOut();
          return { ok: true, state: account.getState() };
        }
        const authorization = await account.authorize(call.serverId);
        if (authorization) {
          page.accept(authorization);
        }
        return {
          ok: true,
          authorization,
          error: authorization ? null : account.getState().error,
        };
      } catch (error) {
        return { ok: false, error: error instanceof Error ? error.message : String(error) };
      }
    },
  };
}
