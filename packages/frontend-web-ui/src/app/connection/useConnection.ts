import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  loadConnections,
  saveConnections,
  type AgentBackend,
  type BridgeConnectionRecord,
  type BridgeServer,
  type ConnectionRecord,
  type ManualConnectionRecord,
} from '@crystal-lattice/frontend-sdk';

import {
  offeredConnectionTypes,
  type ConnectionType,
  type PlatformAdapters,
} from '../../platform/platformAdapters';
import { createBridgeAccount, type BridgeAccount, type BridgeAuthorization } from './bridgeAccount';
import {
  describeDirectConnectionFailure,
  pageFromLocation,
  type ReachabilityProbe,
} from './connectionFailure';

/** The server address form defaults, matching the mobile application. */
export const DEFAULT_HOST = 'localhost';
export const DEFAULT_PORT = '8080';

/** A server address as the connect form shows it: text, because it is what the user types. */
export interface ConnectionAddress {
  host: string;
  port: string;
}

export function manualConnectionId(host: string, port: number): string {
  return `manual-${host}:${port}`;
}

export function baseUrlFor(connection: { host: string; port: number }): string {
  return `http://${connection.host}:${connection.port}`;
}

export function bridgeConnectionId(serverId: string): string {
  return `bridge-${serverId}`;
}

/** How a server of the account is named: as its owner named it, else as its machine. */
export function bridgeServerName(server: {
  server_id: string;
  display_name?: string;
  computer_name?: string;
}): string {
  return server.display_name?.trim() || server.computer_name?.trim() || server.server_id;
}

/** A connection in place: reached directly, or through the bridge. */
export type ActiveConnection = ManualConnectionRecord | BridgeConnectionRecord;

function isManualConnection(record: ConnectionRecord): record is ManualConnectionRecord {
  return (
    record.kind === 'manual' && typeof record.host === 'string' && typeof record.port === 'number'
  );
}

function upsertConnection(
  connections: readonly ManualConnectionRecord[],
  connection: ManualConnectionRecord,
): ManualConnectionRecord[] {
  const others = connections.filter((entry) => entry.id !== connection.id);
  return [connection, ...others];
}

/** How long an attempt waits for the server's answer before it is reported. */
export const CONNECT_TIMEOUT_MS = 10_000;

export interface UseConnectionOptions {
  /** How long an attempt waits for the server's answer, in milliseconds. */
  connectTimeoutMs?: number;
  /**
   * The address a host already knows, to connect to by itself: once, the
   * first time it is given. A failure leaves the connection view with the
   * reason; after a disconnect nothing connects again on its own.
   */
  autoConnectAddress?: { host: string; port: string };
  /** How the page asks whether anything answers at an address; its own request by default. */
  reachabilityProbe?: ReachabilityProbe;
}

/**
 * The work, or a refusal when it has not settled in time.
 *
 * A server that accepts the connection and never answers would keep an
 * attempt pending for good.
 */
function withTimeout<T>(work: Promise<T>, ms: number): Promise<T> {
  return new Promise<T>((resolve, reject) => {
    const timer = setTimeout(
      () =>
        reject(
          new Error(
            `The server did not answer within ${Math.max(1, Math.ceil(ms / 1000))} second(s).`,
          ),
        ),
      ms,
    );
    work.then(
      (value) => {
        clearTimeout(timer);
        resolve(value);
      },
      (reason: unknown) => {
        clearTimeout(timer);
        reject(reason);
      },
    );
  });
}

function describeError(error: unknown): string {
  return error instanceof Error && error.message
    ? error.message
    : 'Could not connect to the server.';
}

export interface UseConnectionResult {
  /** True once saved connections have been read from storage. */
  hydrated: boolean;
  /** Saved direct connections, most recently used first. */
  connections: readonly ManualConnectionRecord[];
  /** The connection in place, or null while disconnected. */
  activeConnection: ActiveConnection | null;
  /** The active backend, or null while disconnected. */
  backend: AgentBackend | null;
  connecting: boolean;
  error: string | null;
  /** The connection types this app offers. */
  connectionTypes: readonly ConnectionType[];
  /** The account of the bridge, when this app connects through one. */
  bridge: BridgeAccount | null;
  /** Validates a server address and, on success, makes it the active connection. */
  connectAddress: (host: string, port: number) => Promise<boolean>;
  /** Validates a saved connection and, on success, makes it the active connection. */
  connectSaved: (connection: ManualConnectionRecord) => Promise<boolean>;
  /**
   * Authorizes a server of the account, validates the connection through the
   * bridge, and, on success, makes it the active connection.
   */
  connectBridge: (server: BridgeServer) => Promise<boolean>;
  /** Stops the attempt in progress. The connection in place, if any, stays. */
  cancelConnecting: () => void;
  disconnect: () => void;
  removeConnection: (id: string) => Promise<void>;
}

/** The active connection: its record and the backend that talks to it. */
interface Active {
  connection: ActiveConnection;
  backend: AgentBackend;
}

/**
 * Owns the active connection for the application.
 *
 * A new connection is validated before it replaces the current one, so a
 * failed attempt leaves the user connected to the previous server, and a
 * superseded attempt cannot take over. This follows the connection setup of
 * the mobile application.
 */
export function useConnection(
  adapters: PlatformAdapters,
  options: UseConnectionOptions = {},
): UseConnectionResult {
  const connectTimeoutMs = options.connectTimeoutMs ?? CONNECT_TIMEOUT_MS;
  const reachabilityProbe = options.reachabilityProbe;
  const connectionTypes = useMemo<readonly ConnectionType[]>(
    () => offeredConnectionTypes(adapters),
    [adapters],
  );
  const bridge = useMemo<BridgeAccount | null>(
    () =>
      // A page that holds the sign-in builds the account over the core; a page
      // whose host owns it reads the account the shell hands over.
      adapters.bridge?.account ??
      (adapters.bridge?.login
        ? createBridgeAccount({
            bridgeUrl: adapters.bridge.bridgeUrl,
            clientId: adapters.bridge.clientId,
            returnAddress: adapters.bridge.returnAddress,
            createControl: adapters.bridge.createControl,
            login: adapters.bridge.login,
          })
        : null),
    [adapters.bridge],
  );
  const [connections, setConnections] = useState<ManualConnectionRecord[]>([]);
  const [active, setActive] = useState<Active | null>(null);
  const [hydrated, setHydrated] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const connectionsRef = useRef<readonly ManualConnectionRecord[]>(connections);
  // Bridge connections are saved with the direct ones, for whatever reads them
  // later; the saved list of the view shows direct ones alone.
  const bridgeRecordsRef = useRef<readonly BridgeConnectionRecord[]>([]);
  const attemptRef = useRef(0);

  useEffect(() => {
    connectionsRef.current = connections;
  }, [connections]);

  useEffect(() => {
    let cancelled = false;
    loadConnections(adapters.storage)
      .then((records) => {
        if (cancelled) {
          return;
        }
        const loaded = records.filter(isManualConnection);
        // A connection made while the saved ones were loading is newer than
        // the stored list, so it is kept and the stored ones are added to it.
        setConnections((current) => {
          if (current.length === 0) {
            return loaded;
          }
          const currentIds = new Set(current.map((entry) => entry.id));
          return [...current, ...loaded.filter((entry) => !currentIds.has(entry.id))];
        });
      })
      .catch(() => {
        // Unreadable saved connections are treated as none; the user can connect again.
      })
      .finally(() => {
        if (!cancelled) {
          setHydrated(true);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [adapters]);

  /** Makes a validated connection the active one. The caller saw to it that its attempt stands. */
  const adopt = useCallback(
    (record: ActiveConnection, backend: AgentBackend, next: readonly ManualConnectionRecord[]) => {
      connectionsRef.current = next;
      setConnections([...next]);
      setActive({ connection: record, backend });
      setConnecting(false);
      saveConnections(adapters.storage, [...next, ...bridgeRecordsRef.current]).catch(() => {
        // The connection works even when it could not be saved.
      });
    },
    [adapters],
  );

  const activate = useCallback(
    async (candidate: ManualConnectionRecord): Promise<boolean> => {
      const attempt = ++attemptRef.current;
      setConnecting(true);
      setError(null);

      const nextBackend = adapters.createDirectBackend(baseUrlFor(candidate));
      try {
        await withTimeout(nextBackend.listAgents(), connectTimeoutMs);
      } catch (err) {
        // The cause of a direct failure is asked of the address itself, which
        // takes a moment: the attempt may have been replaced meanwhile.
        const reason = await describeDirectConnectionFailure(
          err,
          candidate,
          pageFromLocation(globalThis.location),
          reachabilityProbe,
        );
        if (attempt === attemptRef.current) {
          setConnecting(false);
          setError(reason);
        }
        return false;
      }

      if (attempt !== attemptRef.current) {
        return false;
      }

      const activated: ManualConnectionRecord = { ...candidate, lastUsedAt: Date.now() };
      adopt(activated, nextBackend, upsertConnection(connectionsRef.current, activated));
      return true;
    },
    [adopt, adapters, connectTimeoutMs, reachabilityProbe],
  );

  // The account is asked for its status once, when the app opens.
  useEffect(() => {
    void bridge?.check();
  }, [bridge]);

  // A connection through the bridge lives on the account's token: when the
  // account is no longer signed in, that connection ends.
  const activeRef = useRef<Active | null>(null);
  useEffect(() => {
    activeRef.current = active;
  }, [active]);
  const disconnectRef = useRef<() => void>(() => {});
  const disconnect = useCallback(() => {
    attemptRef.current += 1;
    setActive(null);
    setConnecting(false);
    setError(null);
  }, []);
  useEffect(() => {
    disconnectRef.current = disconnect;
  }, [disconnect]);
  useEffect(() => {
    if (!bridge) {
      return;
    }
    return bridge.subscribe(() => {
      const current = activeRef.current;
      if (current?.connection.kind === 'bridge' && bridge.getState().status !== 'signed_in') {
        disconnectRef.current();
      }
    });
  }, [bridge]);

  const connectAddress = useCallback(
    async (host: string, port: number): Promise<boolean> => {
      const trimmedHost = host.trim();
      if (!trimmedHost || !Number.isInteger(port) || port <= 0 || port > 65535) {
        setError('Enter a server host and a port between 1 and 65535.');
        return false;
      }
      return activate({
        id: manualConnectionId(trimmedHost, port),
        kind: 'manual',
        name: `${trimmedHost}:${port}`,
        host: trimmedHost,
        port,
        lastUsedAt: Date.now(),
      });
    },
    [activate],
  );

  // A host that knows the server connects by itself: once, the first time an
  // address is there. A later disconnect, or another address, is the user's.
  const autoConnectAddress = options.autoConnectAddress;
  const autoConnectAttempted = useRef(false);
  useEffect(() => {
    if (autoConnectAddress === undefined || autoConnectAttempted.current) {
      return;
    }
    autoConnectAttempted.current = true;
    void connectAddress(autoConnectAddress.host, Number(autoConnectAddress.port));
    // Once, for the first address there is; `connectAddress` is the one of then.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoConnectAddress]);

  const connectSaved = useCallback(
    async (connection: ManualConnectionRecord): Promise<boolean> => activate(connection),
    [activate],
  );

  const connectBridge = useCallback(
    async (server: BridgeServer): Promise<boolean> => {
      const platform = adapters.bridge;
      if (!platform || !bridge) {
        setError('This app does not connect through a bridge.');
        return false;
      }
      const attempt = ++attemptRef.current;
      setConnecting(true);
      setError(null);

      // A refusal here is the account's to tell: its section shows why.
      let authorization: BridgeAuthorization | null;
      try {
        authorization = await bridge.authorize(server.server_id);
      } catch (err) {
        authorization = null;
        if (attempt === attemptRef.current) {
          setError(describeError(err));
        }
      }
      if (attempt !== attemptRef.current) {
        return false;
      }
      if (!authorization) {
        setConnecting(false);
        return false;
      }

      const name = bridgeServerName(server);
      const backend = platform.createBackend({
        bridgeUrl: platform.bridgeUrl,
        serverId: authorization.serverId,
        pairingToken: authorization.pairingToken,
        clientId: platform.clientId,
        accessTokenProvider: () => bridge.accessToken(),
      });
      try {
        await withTimeout(backend.listAgents(), connectTimeoutMs);
      } catch (err) {
        if (attempt === attemptRef.current) {
          setConnecting(false);
          setError(describeError(err));
        }
        return false;
      }
      if (attempt !== attemptRef.current) {
        return false;
      }

      const record: BridgeConnectionRecord = {
        id: bridgeConnectionId(server.server_id),
        kind: 'bridge',
        name,
        lastUsedAt: Date.now(),
        bridgeUrl: platform.bridgeUrl,
        serverId: server.server_id,
        serverName: name,
        pairingToken: authorization.pairingToken,
      };
      bridgeRecordsRef.current = [
        record,
        ...bridgeRecordsRef.current.filter((entry) => entry.id !== record.id),
      ];
      adopt(record, backend, connectionsRef.current);
      return true;
    },
    [adopt, adapters, bridge, connectTimeoutMs],
  );

  const cancelConnecting = useCallback(() => {
    // The attempt is superseded: an answer that comes later is ignored.
    attemptRef.current += 1;
    setConnecting(false);
    setError(null);
  }, []);

  const removeConnection = useCallback(
    async (id: string): Promise<void> => {
      const next = connectionsRef.current.filter((entry) => entry.id !== id);
      connectionsRef.current = next;
      setConnections(next);
      if (active?.connection.id === id) {
        disconnect();
      }
      await saveConnections(adapters.storage, next);
    },
    [disconnect, adapters, active],
  );

  const backend = active?.backend ?? null;
  const activeConnection = active?.connection ?? null;

  return {
    hydrated,
    connections,
    activeConnection,
    backend,
    connecting,
    error,
    connectionTypes,
    bridge,
    connectAddress,
    connectSaved,
    connectBridge,
    cancelConnecting,
    disconnect,
    removeConnection,
  };
}
