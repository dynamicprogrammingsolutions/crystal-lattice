import type {
  MessageTransportOutgoingMessage,
  MessageTransportReplyMessage,
} from '@crystal-lattice/frontend-sdk';

/** The bridge the application offers, as the window was made to carry it to the page. */
export interface BridgeConfiguration {
  bridgeUrl: string;
  clientId: string;
  returnAddress: string;
}

/** Reads what the preload script carried; null where it is not a configuration. */
export function readBridgeConfiguration(value: unknown): BridgeConfiguration | null {
  if (typeof value !== 'object' || value === null) {
    return null;
  }
  const { bridgeUrl, clientId, returnAddress } = value as Record<string, unknown>;
  return typeof bridgeUrl === 'string' &&
    bridgeUrl !== '' &&
    typeof clientId === 'string' &&
    clientId !== '' &&
    typeof returnAddress === 'string' &&
    returnAddress !== ''
    ? { bridgeUrl, clientId, returnAddress }
    : null;
}

/**
 * The operations the preload script exposes to the page. This is the only way
 * the renderer reaches the application process.
 */
export interface CrystalLatticeBridge {
  /** Carries one request or cancel message to the application process. */
  send(message: MessageTransportOutgoingMessage): void;
  /** Delivers the replies. */
  onReply(handler: (reply: MessageTransportReplyMessage) => void): void;
  /** Opens a web link in the system browser. Resolves false when the application refused it. */
  openExternalUrl(url: string): Promise<boolean>;
  /**
   * Asks for one thing of the bridge's account, by kind. The sign-in, the
   * credentials, and the bridge's requests stay in the application process.
   */
  bridgeCall(kind: unknown, payload: unknown): Promise<unknown>;
  /** Delivers the account's state whenever it changes in the application process. Returns what stops it. */
  onBridgeChanged(handler: (state: unknown) => void): () => void;
  /** What the preload script carried about the bridge; read through `readBridgeConfiguration`. */
  readonly bridgeConfiguration: unknown;
}

declare global {
  interface Window {
    crystalLattice?: CrystalLatticeBridge;
  }
}

/** The bridge of the desktop application. Fails clearly when the page runs outside it. */
export function getBridge(): CrystalLatticeBridge {
  const bridge = globalThis.window?.crystalLattice;
  if (!bridge) {
    throw new Error(
      'The Crystal Lattice bridge is missing: this page does not run inside the desktop application.',
    );
  }
  return bridge;
}
