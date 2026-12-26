import { createServer } from 'node:http';
import path from 'node:path';

import {
  LOGIN_TIMEOUT_MS,
  answerBridgeCall,
  createHostBridgeService,
  readBridgeCall,
  type BridgeAccountSnapshot,
  type BridgeReply,
  type PageBridgeRequests,
} from '@crystal-lattice/frontend-sdk';

import { createBridgeStore, type Protector } from './bridgeStore';

export { readBridgeCall };
import {
  SIGN_IN_LOOPBACK_PORTS,
  loopbackReturnAddress,
  waitForLoopbackReturn,
} from './loopbackReceiver';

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
      return call === null
        ? { ok: false, error: 'Unknown call.' }
        : answerBridgeCall(call, service.account, page);
    },
  };
}
