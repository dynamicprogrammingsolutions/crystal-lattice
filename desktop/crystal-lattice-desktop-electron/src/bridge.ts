import type {
  MessageTransportOutgoingMessage,
  MessageTransportReplyMessage,
} from '@crystal-lattice/frontend-sdk';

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
