import { useCallback, useEffect, useRef, useState } from 'react';
import {
  loadConnections,
  saveConnections,
  type AgentBackend,
  type ConnectionRecord,
  type ManualConnectionRecord,
} from '@crystal-lattice/frontend-sdk';

import type { PlatformAdapters } from '../../platform/platformAdapters';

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
  activeConnection: ManualConnectionRecord | null;
  /** The active backend, or null while disconnected. */
  backend: AgentBackend | null;
  connecting: boolean;
  error: string | null;
  /** Validates a server address and, on success, makes it the active connection. */
  connectAddress: (host: string, port: number) => Promise<boolean>;
  /** Validates a saved connection and, on success, makes it the active connection. */
  connectSaved: (connection: ManualConnectionRecord) => Promise<boolean>;
  /** Stops the attempt in progress. The connection in place, if any, stays. */
  cancelConnecting: () => void;
  disconnect: () => void;
  removeConnection: (id: string) => Promise<void>;
}

/** The active connection: its saved record and the backend that talks to it. */
interface ActiveConnection {
  connection: ManualConnectionRecord;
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
  const [connections, setConnections] = useState<ManualConnectionRecord[]>([]);
  const [active, setActive] = useState<ActiveConnection | null>(null);
  const [hydrated, setHydrated] = useState(false);
  const [connecting, setConnecting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const connectionsRef = useRef<readonly ManualConnectionRecord[]>(connections);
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

  const activate = useCallback(
    async (candidate: ManualConnectionRecord): Promise<boolean> => {
      const attempt = ++attemptRef.current;
      setConnecting(true);
      setError(null);

      const nextBackend = adapters.createDirectBackend(baseUrlFor(candidate));
      try {
        await withTimeout(nextBackend.listAgents(), connectTimeoutMs);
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

      const activated: ManualConnectionRecord = { ...candidate, lastUsedAt: Date.now() };
      const next = upsertConnection(connectionsRef.current, activated);
      connectionsRef.current = next;
      setConnections(next);
      setActive({ connection: activated, backend: nextBackend });
      setConnecting(false);
      saveConnections(adapters.storage, next).catch(() => {
        // The connection works even when it could not be saved.
      });
      return true;
    },
    [adapters, connectTimeoutMs],
  );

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

  const cancelConnecting = useCallback(() => {
    // The attempt is superseded: an answer that comes later is ignored.
    attemptRef.current += 1;
    setConnecting(false);
    setError(null);
  }, []);

  const disconnect = useCallback(() => {
    attemptRef.current += 1;
    setActive(null);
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
    connectAddress,
    connectSaved,
    cancelConnecting,
    disconnect,
    removeConnection,
  };
}
