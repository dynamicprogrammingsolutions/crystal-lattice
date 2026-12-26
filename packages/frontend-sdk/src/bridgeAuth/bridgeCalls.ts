import type {
  BridgeAccountSnapshot,
  BridgeAuthorization,
} from "./bridgeAccount";

/**
 * What a page asks of the host that owns the account of a bridge. Each kind
 * is one need; anything else is not a call. The host reads every call with
 * `readBridgeCall` before anything is done.
 */
export type BridgeCall =
  | { kind: "bridge.state" }
  | { kind: "bridge.signIn" }
  | { kind: "bridge.signOut" }
  | { kind: "bridge.authorize"; serverId: string };

/** What the host answers a call with. */
export type BridgeReply =
  | {
      ok: true;
      state?: BridgeAccountSnapshot;
      started?: boolean;
      authorization?: BridgeAuthorization | null;
      error?: string | null;
    }
  | { ok: false; error: string };

const KINDS = new Set([
  "bridge.state",
  "bridge.signIn",
  "bridge.signOut",
  "bridge.authorize",
]);

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/**
 * Reads a call that arrived from a page: `{ kind, payload }`. Null when it is
 * not one of the known calls, well formed.
 */
export function readBridgeCall(value: unknown): BridgeCall | null {
  if (
    !isRecord(value) ||
    typeof value.kind !== "string" ||
    !KINDS.has(value.kind)
  ) {
    return null;
  }
  if (value.kind === "bridge.authorize") {
    return isRecord(value.payload) &&
      typeof value.payload.serverId === "string" &&
      value.payload.serverId !== ""
      ? { kind: value.kind, serverId: value.payload.serverId }
      : null;
  }
  return { kind: value.kind } as BridgeCall;
}

/**
 * Answers one call of a page over a host service: the account's state, a
 * sign-in started and not awaited (the page is told when the state changes),
 * a sign-out, and the authorization of a server for that page, which lets the
 * page's requests reach it.
 */
export async function answerBridgeCall(
  call: BridgeCall,
  account: {
    getState(): BridgeAccountSnapshot;
    signIn(): Promise<boolean>;
    signOut(): Promise<void>;
    authorize(serverId: string): Promise<BridgeAuthorization | null>;
  },
  page: { accept(authorization: BridgeAuthorization): void },
): Promise<BridgeReply> {
  try {
    if (call.kind === "bridge.state") {
      return { ok: true, state: account.getState() };
    }
    if (call.kind === "bridge.signIn") {
      void account.signIn();
      return { ok: true, started: true };
    }
    if (call.kind === "bridge.signOut") {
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
    return {
      ok: false,
      error: error instanceof Error ? error.message : String(error),
    };
  }
}
