import {
  BridgeLoginManager,
  type BridgeCredentialStore,
  type BridgeLoginAttempt,
  type BridgeLoginAttemptStore,
  type BridgeLoginHistory,
  type BridgePkce,
  type BridgeRedirectHandler,
  type StoredBridgeCredential,
} from '@crystal-lattice/frontend-sdk';

import { createHttpBridgeBackend } from './bridgeBackend';
import type { BridgePlatform } from './platformAdapters';

/**
 * The browser's parts of the bridge account: where the tokens and a sign-in
 * under way are kept, and how the sign-in page opens.
 *
 * The tokens live in the browser's local storage, as a static single-page
 * app's do: they stay across visits, and anything running in this origin
 * could read them. The published page carries a content policy that admits
 * no third-party script. The attempt of a sign-in under way lives in the
 * session storage of its tab, and goes when the tab does.
 */

const CREDENTIAL_PREFIX = 'crystal-lattice:bridge:credential:';
const HISTORY_PREFIX = 'crystal-lattice:bridge:history:';
const ATTEMPT_PREFIX = 'crystal-lattice:bridge:attempt:';
const CLIENT_ID_KEY = 'crystal-lattice:bridge:client-id';
/** The route the provider returns to on a page. */
/**
 * The route the provider returns to on a page. One level deep on purpose:
 * the built page addresses its assets relatively, so that it can be served
 * from any path, and two levels deep they would resolve under the route.
 */
export const SIGN_IN_RETURN_PATH = '/sign-in';

/** The part of a Web storage this file uses. A storage may refuse. */
export interface KeyValueStorage {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

function readJson(storage: KeyValueStorage, key: string): unknown {
  let raw: string | null;
  try {
    raw = storage.getItem(key);
  } catch {
    return undefined;
  }
  if (raw === null) {
    return undefined;
  }
  try {
    return JSON.parse(raw) as unknown;
  } catch {
    return undefined;
  }
}

function writeRaw(storage: KeyValueStorage, key: string, value: string): void {
  try {
    storage.setItem(key, value);
  } catch {
    // A storage that refuses keeps nothing; the sign-in still works this once.
  }
}

function remove(storage: KeyValueStorage, key: string): void {
  try {
    storage.removeItem(key);
  } catch {
    // Nothing to remove, or it cannot be: the same to the caller.
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function optionalText(value: unknown): string | undefined {
  return typeof value === 'string' ? value : undefined;
}

function readCredential(value: unknown): StoredBridgeCredential | null {
  if (
    !isRecord(value) ||
    typeof value.accessToken !== 'string' ||
    typeof value.refreshToken !== 'string' ||
    typeof value.expiresAtMs !== 'number' ||
    typeof value.tokenEndpoint !== 'string' ||
    typeof value.clientId !== 'string' ||
    typeof value.issuer !== 'string'
  ) {
    return null;
  }
  return {
    accessToken: value.accessToken,
    refreshToken: value.refreshToken,
    expiresAtMs: value.expiresAtMs,
    obtainedAtMs: typeof value.obtainedAtMs === 'number' ? value.obtainedAtMs : undefined,
    tokenEndpoint: value.tokenEndpoint,
    clientId: value.clientId,
    issuer: value.issuer,
    name: optionalText(value.name),
    subject: optionalText(value.subject),
    scope: optionalText(value.scope),
  };
}

function readHistory(value: unknown): BridgeLoginHistory | null {
  if (!isRecord(value)) {
    return null;
  }
  return { subject: optionalText(value.subject), name: optionalText(value.name) };
}

function readAttempt(value: unknown): BridgeLoginAttempt | null {
  if (
    !isRecord(value) ||
    typeof value.verifier !== 'string' ||
    typeof value.state !== 'string' ||
    typeof value.redirectUri !== 'string' ||
    typeof value.issuer !== 'string' ||
    typeof value.clientId !== 'string' ||
    typeof value.tokenEndpoint !== 'string' ||
    typeof value.generation !== 'number' ||
    typeof value.startedAtMs !== 'number'
  ) {
    return null;
  }
  return {
    verifier: value.verifier,
    state: value.state,
    redirectUri: value.redirectUri,
    issuer: value.issuer,
    clientId: value.clientId,
    scopes: Array.isArray(value.scopes)
      ? value.scopes.filter((scope): scope is string => typeof scope === 'string')
      : [],
    audience: optionalText(value.audience),
    tokenEndpoint: value.tokenEndpoint,
    userinfoEndpoint: optionalText(value.userinfoEndpoint),
    generation: value.generation,
    startedAtMs: value.startedAtMs,
  };
}

/** The credential store of the browser: the local storage, one entry per account. */
export function createWebCredentialStore(storage: KeyValueStorage): BridgeCredentialStore & {
  readHistory(profileId: string): Promise<BridgeLoginHistory | null>;
  writeHistory(profileId: string, value: BridgeLoginHistory | null): Promise<void>;
} {
  return {
    async read(profileId) {
      return readCredential(readJson(storage, CREDENTIAL_PREFIX + profileId));
    },
    async write(profileId, credential) {
      writeRaw(storage, CREDENTIAL_PREFIX + profileId, JSON.stringify(credential));
    },
    async delete(profileId) {
      remove(storage, CREDENTIAL_PREFIX + profileId);
    },
    async readHistory(profileId) {
      const value = readJson(storage, HISTORY_PREFIX + profileId);
      return value === undefined ? null : readHistory(value);
    },
    async writeHistory(profileId, value) {
      const key = HISTORY_PREFIX + profileId;
      if (value === null) {
        remove(storage, key);
      } else {
        writeRaw(storage, key, JSON.stringify(value));
      }
    },
  };
}

/** The attempt store of the browser: the session storage, one sign-in under way per account. */
export function createWebAttemptStore(storage: KeyValueStorage): BridgeLoginAttemptStore {
  return {
    async read(profileId) {
      return readAttempt(readJson(storage, ATTEMPT_PREFIX + profileId));
    },
    async write(profileId, attempt) {
      writeRaw(storage, ATTEMPT_PREFIX + profileId, JSON.stringify(attempt));
    },
    async delete(profileId) {
      remove(storage, ATTEMPT_PREFIX + profileId);
    },
  };
}

/**
 * How a page asks the provider for a first sign-in: straight to the
 * authorization address, where the provider's own session decides whether to
 * ask for the account.
 *
 * The default of the core asks the provider's account API for its
 * account-switch entry instead, which answers no page from another origin.
 * The standard `prompt=login` is no substitute here: observed on the local
 * environment, this provider showed its login page again after a successful
 * login, without end. So a person who is signed in to the provider in this
 * browser signs in as that account; another account is the provider's own
 * sign-out away.
 */
export async function useProviderSession(authorizationUrl: URL): Promise<string> {
  return authorizationUrl.href;
}

/** Opens the sign-in page by navigating to it. Nothing waits: the page comes back. */
export function createWebRedirect(
  navigate: (url: string) => void = navigateTo,
): BridgeRedirectHandler {
  return {
    async open(url) {
      navigate(url);
    },
  };
}

function navigateTo(url: string): void {
  window.location.assign(url);
}

/** A Web storage as this file reads it; an absent one keeps nothing and refuses nothing. */
export function browserStorage(pick: () => Storage | undefined): KeyValueStorage {
  return {
    getItem: (key) => pick()?.getItem(key) ?? null,
    setItem: (key, value) => {
      pick()?.setItem(key, value);
    },
    removeItem: (key) => {
      pick()?.removeItem(key);
    },
  };
}

/** A Web storage that keeps everything in memory, for tests and for a host with none. */
export function createMemoryKeyValueStorage(): KeyValueStorage & {
  entries: Map<string, string>;
} {
  const entries = new Map<string, string>();
  return {
    entries,
    getItem: (key) => entries.get(key) ?? null,
    setItem: (key, value) => {
      entries.set(key, value);
    },
    removeItem: (key) => {
      entries.delete(key);
    },
  };
}

/**
 * This installation as the bridge knows it. Kept in the given storage, so
 * that an authorization the bridge gave before still holds.
 */
export function resolveClientId(
  storage: KeyValueStorage,
  create: () => string = createClientId,
): string {
  const saved = storage.getItem(CLIENT_ID_KEY);
  if (saved !== null && saved.trim().length > 0) {
    return saved;
  }
  const id = create();
  writeRaw(storage, CLIENT_ID_KEY, id);
  return id;
}

function createClientId(): string {
  const source = globalThis.crypto;
  if (source?.randomUUID) {
    return source.randomUUID();
  }
  return `client-${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;
}

/**
 * The bridge and its account for a browser shell: the sign-in core over the
 * browser's stores and redirect, and the default backend over the bridge.
 */
export function createWebBridgePlatform(
  bridgeUrl: string,
  options: {
    /** The durable storage of the browser; the local storage when absent. */
    durable?: KeyValueStorage;
    /** The storage of the tab; the session storage when absent. */
    perTab?: KeyValueStorage;
    redirect?: BridgeRedirectHandler;
    /** The PKCE pair, when the host makes it its own way. */
    pkce?: () => Promise<BridgePkce>;
    /** Where the provider returns to; `/sign-in` of this page's origin. */
    returnAddress?: string;
  } = {},
): BridgePlatform {
  const durable = options.durable ?? browserStorage(() => globalThis.localStorage);
  const perTab = options.perTab ?? browserStorage(() => globalThis.sessionStorage);
  return {
    bridgeUrl,
    clientId: resolveClientId(durable),
    returnAddress:
      options.returnAddress ?? new URL(SIGN_IN_RETURN_PATH, globalThis.location.origin).href,
    login: new BridgeLoginManager({
      credentials: createWebCredentialStore(durable),
      attempts: createWebAttemptStore(perTab),
      redirect: options.redirect ?? createWebRedirect(),
      pkce: options.pkce,
      accountSwitch: useProviderSession,
    }),
    createBackend: createHttpBridgeBackend,
  };
}
