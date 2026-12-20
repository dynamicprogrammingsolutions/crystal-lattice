import type { AgentBackend, KeyValueStore } from '@crystal-lattice/frontend-sdk';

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
export interface PlatformAdapters {
  /** Durable key-value storage, used for saved connections and preferences. */
  readonly storage: KeyValueStore;
  /**
   * Creates a backend that talks to a server by its base URL. The default
   * implementation uses the shared SDK's HTTP transport; a host whose
   * renderer cannot reach the server directly supplies its own.
   */
  readonly createDirectBackend: (baseUrl: string) => AgentBackend;
}
