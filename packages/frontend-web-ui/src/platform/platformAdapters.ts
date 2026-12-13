import type { AgentBackend, KeyValueStore } from '@crystal-lattice/frontend-sdk';

/**
 * The host-specific capabilities the UI needs. A shell supplies one object;
 * the UI package never reaches for `window`, `navigator`, or extension APIs
 * itself, so the same UI runs under a browser, Electron, and VS Code.
 */
export interface PlatformAdapters {
  /** Durable key-value storage, used for saved connections and preferences. */
  readonly storage: KeyValueStore;
  /** Opens a URL outside the application, for example in a new tab or the system browser. */
  readonly openExternalUrl: (url: string) => Promise<void>;
  /**
   * Creates a backend that talks to a server by its base URL. The default
   * implementation uses the shared SDK's HTTP transport; a host whose
   * renderer cannot reach the server directly supplies its own.
   */
  readonly createDirectBackend: (baseUrl: string) => AgentBackend;
}
