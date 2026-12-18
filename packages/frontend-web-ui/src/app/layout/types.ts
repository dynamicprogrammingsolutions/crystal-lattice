import type { ComponentType, ReactNode } from 'react';

/**
 * The views every layout arranges. They are built once; a layout only decides
 * how they are placed and where the important actions sit.
 */
export interface LayoutSlots {
  /** Connection status, the connect form, and saved connections. */
  connection: ReactNode;
  /** The session list of the active connection. */
  sessions: ReactNode;
  /** The transcript and composer of the selected session. */
  conversation: ReactNode;
  /**
   * A compact status of the connection, for a layout that keeps an action
   * bar. Optional: a layout that shows the connection view all the time does
   * not need it.
   */
  connectionStatus?: ReactNode;
  /**
   * The action that starts a new session, for a layout that keeps an action
   * bar. Optional.
   */
  newSessionAction?: ReactNode;
}

/**
 * A layout arranges the shared views for one host. The host selects it, so a
 * wide desktop window and a narrow side panel can present the same views.
 */
export type LayoutComponent = ComponentType<LayoutSlots>;
