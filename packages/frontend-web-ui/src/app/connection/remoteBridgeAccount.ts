import type { BridgeServer } from '@crystal-lattice/frontend-sdk';

import type { BridgeAccount, BridgeAccountState, BridgeAuthorization } from './bridgeAccount';

/**
 * What a page asks of the host that owns the account. Each call travels over
 * the shell's own channel; the host checks it there.
 */
export interface BridgeHostCalls {
  /** The account's state as the host holds it. */
  state(): Promise<unknown>;
  /** Starts a sign-in in the host. Resolves once it is under way. */
  signIn(): Promise<unknown>;
  signOut(): Promise<unknown>;
  /** Authorizes a server for this page, and lets the page's requests reach it. */
  authorize(serverId: string): Promise<unknown>;
  /** Delivers the account's state whenever it changes in the host. */
  onChanged(listener: (state: unknown) => void): () => void;
}

export interface RemoteBridgeAccountOptions {
  bridgeUrl: string;
  clientId: string;
  returnAddress: string;
  calls: BridgeHostCalls;
}

const STATUSES = ['unknown', 'signed_out', 'signed_in', 'unavailable'];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

/** Reads a server as the bridge describes it; null when it is not one. */
export function readBridgeServer(value: unknown): BridgeServer | null {
  if (!isRecord(value) || typeof value.server_id !== 'string' || value.server_id === '') {
    return null;
  }
  // The bridge names a server twice; what it left out reads as empty, and the
  // view falls back to the server's id.
  return {
    server_id: value.server_id,
    display_name: typeof value.display_name === 'string' ? value.display_name : '',
    computer_name: typeof value.computer_name === 'string' ? value.computer_name : '',
    ...(typeof value.location === 'string' ? { location: value.location } : {}),
  };
}

/**
 * Reads the account's state as it arrived from the host. The host is the
 * application's own process, but a message is still read before it is
 * shown: null when it is not a state.
 */
export function readAccountSnapshot(value: unknown): BridgeAccountState | null {
  if (!isRecord(value) || typeof value.status !== 'string' || !STATUSES.includes(value.status)) {
    return null;
  }
  if (!Array.isArray(value.servers)) {
    return null;
  }
  const servers: BridgeServer[] = [];
  for (const entry of value.servers) {
    const server = readBridgeServer(entry);
    if (server) {
      servers.push(server);
    }
  }
  return {
    status: value.status as BridgeAccountState['status'],
    ...(typeof value.name === 'string' ? { name: value.name } : {}),
    servers,
    busy: value.busy === true,
    error: typeof value.error === 'string' ? value.error : null,
  };
}

/** Reads an authorization as it arrived from the host. */
export function readAuthorization(value: unknown): BridgeAuthorization | null {
  if (
    !isRecord(value) ||
    typeof value.serverId !== 'string' ||
    typeof value.pairingToken !== 'string'
  ) {
    return null;
  }
  const server = readBridgeServer(value.server);
  return server ? { server, serverId: value.serverId, pairingToken: value.pairingToken } : null;
}

/**
 * The account of a bridge as a page sees it when the host owns it: the
 * sign-in, the credentials, and the bridge's requests live in a desktop
 * application's process or an editor's extension host, and the page holds a
 * state it is given, and asks for what it wants done.
 *
 * The page holds no token. Its requests reach a server through the bridge
 * because the host lets them, not because the page carries anything.
 */
export function createRemoteBridgeAccount(options: RemoteBridgeAccountOptions): BridgeAccount {
  const { bridgeUrl, clientId, calls } = options;
  let state: BridgeAccountState = { status: 'unknown', servers: [], busy: false, error: null };
  const listeners = new Set<() => void>();

  function show(next: BridgeAccountState): void {
    state = next;
    for (const listener of [...listeners]) {
      listener();
    }
  }

  async function read(): Promise<void> {
    const next = readAccountSnapshot(await calls.state());
    if (next === null) {
      show({
        status: 'unavailable',
        servers: [],
        busy: false,
        error: 'The account could not be read.',
      });
      return;
    }
    show(next);
  }

  calls.onChanged((value) => {
    const next = readAccountSnapshot(value);
    if (next !== null) {
      show(next);
    }
  });

  return {
    bridgeUrl,
    clientId,
    subscribe(listener) {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    getState: () => state,
    check: read,
    async signIn() {
      show({ ...state, busy: true, error: null });
      try {
        const reply = await calls.signIn();
        if (!isRecord(reply) || reply.started !== true) {
          show({ ...state, busy: false });
          await read();
          return false;
        }
        // The host sees the sign-in through, and tells when the state changes.
        return true;
      } catch (error) {
        show({
          ...state,
          busy: false,
          error: error instanceof Error && error.message ? error.message : 'The sign-in failed.',
        });
        return false;
      }
    },
    // No return reaches a page here: the host received it.
    completeSignIn: async () => false,
    async signOut() {
      try {
        await calls.signOut();
      } catch (error) {
        show({ ...state, error: error instanceof Error ? error.message : String(error) });
        return;
      }
      await read();
    },
    async authorize(serverId) {
      let reply: unknown;
      try {
        reply = await calls.authorize(serverId);
      } catch (error) {
        show({ ...state, error: error instanceof Error ? error.message : String(error) });
        return null;
      }
      const refused = 'The bridge gave no authorization for this server.';
      if (!isRecord(reply)) {
        show({ ...state, error: refused });
        return null;
      }
      const authorization = readAuthorization(reply.authorization);
      if (!authorization) {
        show({ ...state, error: typeof reply.error === 'string' ? reply.error : refused });
        return null;
      }
      show({ ...state, error: null });
      return authorization;
    },
    // The page holds no token: its requests carry what the host adds.
    accessToken: async () => null,
  };
}
