import type {
  AgentBackend,
  BridgeAccessTokenProvider,
  BridgeLoginManager,
  KeyValueStore,
} from '@crystal-lattice/frontend-sdk';

import type {
  BridgeAccount,
  BridgeControlOptions,
  BridgeControlPort,
} from '../app/connection/bridgeAccount';

/**
 * What the shared UI needs from its host to function: where it keeps what
 * must survive, and how it reaches a server. The UI package never reaches
 * for `window`, `navigator`, or extension APIs itself, so the same UI runs
 * under a browser, Electron, and VS Code.
 *
 * How the UI looks and behaves on a host is not here. A shell passes its
 * components where it mounts the app (`components`), as it passes its
 * layout.
 */

/** The ways the app can reach a server. */
export type ConnectionType = 'direct' | 'bridge';

/** What a host offers when it says nothing: the direct connection alone. */
export const DIRECT_CONNECTION_ONLY: readonly ConnectionType[] = ['direct'];

/** One server of the account, reached through the bridge. */
export interface BridgeBackendOptions {
  bridgeUrl: string;
  serverId: string;
  pairingToken: string | null;
  /** The client the bridge authorized: the same one that asked for it. */
  clientId: string;
  /** Gives the account's token, refreshing it as it expires. */
  accessTokenProvider: BridgeAccessTokenProvider;
}

/**
 * The bridge the app connects through, and the account that signs in to it.
 * A shell that offers the bridge supplies this; the UI keeps the platform
 * parts out of its own code.
 */
export interface BridgePlatform {
  /** The bridge's address, as the shell is configured with it. */
  readonly bridgeUrl: string;
  /** This installation as the bridge knows it. An authorization is bound to it. */
  readonly clientId: string;
  /**
   * Where the provider returns to on this host, as registered with it:
   * a route of the app, a loopback port, or the app's own scheme.
   */
  readonly returnAddress: string;
  /**
   * The shared sign-in core, with the shell's own stores and redirect: for a
   * page that signs in itself and comes back from the provider.
   */
  readonly login?: BridgeLoginManager;
  /**
   * The account, ready: for a page that holds none of the sign-in, because
   * the host owns it, as a desktop shell and an editor's do. A shell supplies
   * this or `login`, never both.
   */
  readonly account?: BridgeAccount;
  /** A backend that talks to one server of the account through the bridge. */
  createBackend: (options: BridgeBackendOptions) => AgentBackend;
  /**
   * The bridge's own calls: listing the account's servers and authorizing
   * one. The shared SDK's HTTP transport when absent; a host whose page
   * cannot reach the bridge itself supplies its own.
   */
  createControl?: (options: BridgeControlOptions) => BridgeControlPort;
}

export interface PlatformAdapters {
  /** Durable key-value storage, used for saved connections and preferences. */
  readonly storage: KeyValueStore;
  /**
   * Creates a backend that talks to a server by its base URL. The default
   * implementation uses the shared SDK's HTTP transport; a host whose
   * renderer cannot reach the server directly supplies its own.
   */
  readonly createDirectBackend: (baseUrl: string) => AgentBackend;
  /**
   * The bridge and its account. Absent where the host offers no bridge
   * connection.
   */
  readonly bridge?: BridgePlatform;
  /**
   * The connection types the host offers. The connection view shows only
   * these, and says how the app connects. Absent means the direct one alone.
   */
  readonly connectionTypes?: readonly ConnectionType[];
}

/** The connection types a host offers in fact: none it did not supply. */
export function offeredConnectionTypes(adapters: PlatformAdapters): readonly ConnectionType[] {
  const offered = adapters.connectionTypes ?? DIRECT_CONNECTION_ONLY;
  const supplied = adapters.bridge && (adapters.bridge.login || adapters.bridge.account);
  return supplied ? offered : offered.filter((type) => type !== 'bridge');
}
