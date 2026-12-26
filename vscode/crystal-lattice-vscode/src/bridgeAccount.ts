import {
  LOGIN_TIMEOUT_MS,
  answerBridgeCall,
  createHostBridgeService,
  readBridgeCall,
  type BridgeAccountSnapshot,
  type BridgeCredentialStore,
  type BridgeReply,
  type PageBridgeRequests,
  type StoredBridgeCredential,
} from '@crystal-lattice/frontend-sdk';

/**
 * The account of a bridge in the extension host: the sign-in core with the
 * extension's secret storage, the editor's external link for the sign-in
 * page, and the extension's URI handler for the return.
 *
 * Nothing here is VS Code's own: the extension passes its storage, its link
 * opener, and its scheme in, so this is tested without the editor.
 */

/** The secret storage of an extension, as `vscode.ExtensionContext` gives it. */
export interface SecretStore {
  get(key: string): Thenable<string | undefined>;
  store(key: string, value: string): Thenable<void>;
  delete(key: string): Thenable<void>;
}

/** The state of an extension that outlives VS Code. */
export interface DurableState {
  get<T>(key: string): T | undefined;
  update(key: string, value: unknown): Thenable<void>;
}

const CLIENT_ID_KEY = 'bridgeAccount.clientId';
const CREDENTIAL_PREFIX = 'bridgeAccount.credential.';

/** The account's credentials, one entry each in the extension's secret storage. */
export function createSecretCredentialStore(secrets: SecretStore): BridgeCredentialStore {
  return {
    read: async (profileId) => {
      const stored = await secrets.get(CREDENTIAL_PREFIX + profileId);
      if (stored === undefined) {
        return null;
      }
      try {
        return JSON.parse(stored) as StoredBridgeCredential;
      } catch {
        // What is not a credential is not shown as one.
        return null;
      }
    },
    write: async (profileId, credential) => {
      await secrets.store(CREDENTIAL_PREFIX + profileId, JSON.stringify(credential));
    },
    delete: async (profileId) => {
      await secrets.delete(CREDENTIAL_PREFIX + profileId);
    },
  };
}

/** This installation as the bridge knows it: made once, and kept. */
export async function installationId(state: DurableState): Promise<string> {
  const existing = state.get<string>(CLIENT_ID_KEY);
  if (typeof existing === 'string' && existing !== '') {
    return existing;
  }
  const created = crypto.randomUUID();
  await state.update(CLIENT_ID_KEY, created);
  return created;
}

/** Receives the sign-in's return, as the editor hands it to the extension's URI handler. */
export interface ReturnReceiver {
  /** The address the provider returns to, as registered with it. */
  readonly returnAddress: string;
  /** One return, as the URI handler was given it. True when it was awaited. */
  handleUri(address: string): boolean;
  /** Waits for the return. Resolves with the address the provider came to. */
  waitForReturn(redirectUri: string, signal: AbortSignal): Promise<string>;
}

/**
 * The receiver of an extension's URI handler: the provider returns to
 * `<scheme>://<publisher>.<name>/<path>`, and the editor hands that address to
 * the handler.
 */
export function createReturnReceiver(
  scheme: string,
  extensionId: string,
  path = 'sign-in',
): ReturnReceiver {
  const returnAddress = `${scheme}://${extensionId}/${path}`;
  let waiter: { redirectUri: string; resolve: (address: string) => void } | null = null;
  return {
    returnAddress,
    handleUri(address) {
      if (waiter === null || !address.startsWith(`${waiter.redirectUri}?`)) {
        return false;
      }
      const { resolve } = waiter;
      waiter = null;
      resolve(address);
      return true;
    },
    waitForReturn(redirectUri, signal) {
      return new Promise<string>((resolve, reject) => {
        // Giving up clears the entry this waiting registered, and no other.
        function aborted(): void {
          if (waiter === entry) {
            waiter = null;
          }
          reject(new Error('aborted'));
        }
        signal.addEventListener('abort', aborted);
        const entry = {
          redirectUri,
          resolve: (address: string) => {
            signal.removeEventListener('abort', aborted);
            resolve(address);
          },
        };
        waiter = entry;
      });
    },
  };
}

export interface ExtensionBridgeServiceOptions {
  bridgeUrl: string;
  secrets: SecretStore;
  state: DurableState;
  /** Opens the sign-in page outside VS Code. */
  openExternal(url: string): Thenable<void>;
  /** The scheme the editor dispatches the extension's addresses with: `vscode`, as a rule. */
  uriScheme: string;
  /** The extension's identity, `<publisher>.<name>`. */
  extensionId: string;
  fetchImpl?: typeof fetch;
}

export interface ExtensionBridgeService {
  /** What a page is told at start, to name the bridge it may connect through. */
  readonly configuration: { bridgeUrl: string; clientId: string; returnAddress: string };
  /** The bridge's address for HTTP, which names its transport in a request handler. */
  readonly httpBaseUrl: string;
  /** Told whenever the account's state changes. */
  onChanged(listener: (state: BridgeAccountSnapshot) => void): () => void;
  /** The requests of one page. Made for a page, disposed with it. */
  openPage(): PageBridgeRequests;
  /** Answers one call of a page. */
  call(value: unknown, page: PageBridgeRequests): Promise<BridgeReply>;
  /** For the extension's URI handler: the address the editor was given. */
  handleUri(address: string): boolean;
}

/** Makes the service. One serves the side-bar view and the editor tab alike. */
export async function createExtensionBridgeService(
  options: ExtensionBridgeServiceOptions,
): Promise<ExtensionBridgeService> {
  const clientId = await installationId(options.state);
  const receiver = createReturnReceiver(options.uriScheme, options.extensionId);
  const service = createHostBridgeService({
    bridgeUrl: options.bridgeUrl,
    clientId,
    returnAddress: receiver.returnAddress,
    credentials: createSecretCredentialStore(options.secrets),
    fetchImpl: options.fetchImpl,
    redirect: {
      open: async (url) => {
        await options.openExternal(url);
      },
      waitForCallback: (redirectUri, signal) =>
        receiver.waitForReturn(redirectUri, signal) as Promise<string>,
    },
    loginTimeoutMs: LOGIN_TIMEOUT_MS,
  });
  void service.account.check();
  return {
    configuration: {
      bridgeUrl: options.bridgeUrl,
      clientId,
      returnAddress: receiver.returnAddress,
    },
    httpBaseUrl: service.httpBaseUrl,
    onChanged: (listener) => service.account.subscribe(() => listener(service.account.getState())),
    openPage: () => service.openPage(),
    call: (value, page) => {
      const call = readBridgeCall(value);
      return call === null
        ? Promise.resolve({ ok: false, error: 'Unknown call.' })
        : answerBridgeCall(call, service.account, page);
    },
    handleUri: (address) => receiver.handleUri(address),
  };
}
