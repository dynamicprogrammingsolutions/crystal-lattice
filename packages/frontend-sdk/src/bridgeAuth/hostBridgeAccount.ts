import {
  createBridgeAccount,
  type BridgeAccount,
  type BridgeAuthorization,
  type BridgeLoginPort,
} from "./bridgeAccount";
import {
  BridgeLoginManager,
  createMemoryAttemptStore,
  type BridgeCredentialStore,
  type BridgeLoginRequest,
  type BridgeRedirectHandler,
} from "./bridgeLogin";
import type { BridgeLoginProfile } from "./bridgeLoginProfile";
import type { BridgeAccessTokenProvider } from "../transport/bridgeConnectionTransport";
import {
  deriveBridgeHttpBaseUrl,
  HttpBridgeTransport,
} from "../transport/httpBridgeTransport";
import type { Transport } from "../transport/transport";

/** How a host opens the sign-in page and receives the return. */
export type HostRedirectHandler = BridgeRedirectHandler &
  Required<Pick<BridgeRedirectHandler, "waitForCallback">>;

export interface HostBridgeServiceOptions {
  bridgeUrl: string;
  /** This installation as the bridge knows it. */
  clientId: string;
  /** Where the provider returns to on this host, as registered with it. */
  returnAddress: string;
  /** The host's storage of credentials, protected where the host can. */
  credentials: BridgeCredentialStore;
  /** Opens the sign-in page, and waits for the provider's return. */
  redirect: HostRedirectHandler;
  fetchImpl?: typeof fetch;
  /** How long a sign-in waits for the return; the core's own limit when absent. */
  loginTimeoutMs?: number;
  /**
   * The address the provider returns to, chosen when a sign-in starts: for a
   * host whose receiver takes what is free then. `returnAddress` when absent.
   */
  reserveReturnAddress?: () => Promise<string>;
}

/**
 * The requests of one page: those of the server the account last let it
 * reach. A page that was given no server reaches nothing through the bridge.
 */
export interface PageBridgeRequests {
  /** For the handler that performs the page's requests, under the bridge's address. */
  readonly requests: Transport;
  /** Lets the page's requests reach the server of an authorization the account gave. */
  accept(authorization: BridgeAuthorization): void;
  /** Ends the page's requests. */
  release(): void;
  /** Ends the page's requests, and stops following the account. For a page that is gone. */
  dispose(): void;
}

export interface HostBridgeService {
  /** The account, as the host's pages read and drive it. */
  readonly account: BridgeAccount;
  /** The bridge's address for HTTP, which names its transport in a request handler. */
  readonly httpBaseUrl: string;
  /** The requests of one page. The account ends them when it signs out. */
  openPage(): PageBridgeRequests;
}

/**
 * The account of a bridge on the side that performs the requests: an
 * application process or an extension host, where the sign-in core, the
 * credentials, and the bridge's transport live, and a page holds none of
 * them.
 *
 * The sign-in waits here: the host opens the sign-in page and receives the
 * return. The account's tokens stay in this process; a page is told the
 * account's state and asks for what it wants done.
 */
export function createHostBridgeService(
  options: HostBridgeServiceOptions,
): HostBridgeService {
  const {
    bridgeUrl,
    clientId,
    returnAddress,
    credentials,
    redirect,
    fetchImpl,
  } = options;
  const core = new BridgeLoginManager({
    credentials,
    attempts: createMemoryAttemptStore(),
    redirect,
    ...(fetchImpl === undefined ? {} : { fetchImpl }),
  });
  const accessTokenProvider: BridgeAccessTokenProvider = () =>
    core.getAccessToken(bridgeUrl);

  const login: BridgeLoginPort = {
    bridgeProfile: (url) => core.bridgeProfile(url),
    profileAccountStatus: (profile) => core.profileAccountStatus(profile),
    beginLogin: (profile, begin) => core.beginLogin(profile, begin),
    openAuthorization: (request) =>
      core.openAuthorization(request as BridgeLoginRequest),
    completeLogin: (profile, returnedAddress) =>
      core.completeLogin(profile, returnedAddress),
    logoutProfile: (profile) => core.logoutProfile(profile),
    getAccessToken: (url) => core.getAccessToken(url),
    loginAndWait: async (profile, begin) => {
      // The provider is told the address the receiver will in fact listen on.
      const redirectUri = options.reserveReturnAddress
        ? await options.reserveReturnAddress()
        : begin.redirectUri;
      await core.login(profile, {
        ...begin,
        redirectUri,
        timeoutMs: options.loginTimeoutMs,
      });
    },
  };

  const account = createBridgeAccount({
    bridgeUrl,
    clientId,
    returnAddress,
    login,
    createControl: (control) =>
      new HttpBridgeTransport({
        ...control,
        ...(fetchImpl === undefined ? {} : { fetchImpl }),
      }),
  });

  return {
    account,
    httpBaseUrl: deriveBridgeHttpBaseUrl(bridgeUrl),
    openPage() {
      let transport: HttpBridgeTransport | null = null;
      const stop = account.subscribe(() => {
        if (account.getState().status !== "signed_in") {
          release();
        }
      });
      function release(): void {
        transport?.disconnect();
        transport = null;
      }
      return {
        requests: {
          request: (req) => {
            if (transport === null) {
              return Promise.reject(
                new Error("This page reaches no server through the bridge."),
              );
            }
            return transport.request(req);
          },
        },
        dispose() {
          release();
          stop();
        },
        accept(authorization) {
          release();
          transport = new HttpBridgeTransport({
            bridgeUrl,
            clientId,
            serverId: authorization.serverId,
            pairingToken: authorization.pairingToken,
            accessTokenProvider,
            ...(fetchImpl === undefined ? {} : { fetchImpl }),
          });
        },
        release,
      };
    },
  };
}
