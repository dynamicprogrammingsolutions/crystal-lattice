import { useEffect, useState } from 'react';

import type { SessionBrowserAuthFlowSnapshot } from '@crystal-lattice/frontend-sdk';

export interface BrowserAuthStatusWindowHandlers {
  onCancel: () => void | Promise<void>;
  onDismiss: () => void;
}

export interface ActiveBrowserAuthStatusWindow {
  windowKey: string;
  snapshot: SessionBrowserAuthFlowSnapshot;
  handlers: BrowserAuthStatusWindowHandlers;
}

let active: ActiveBrowserAuthStatusWindow | null = null;
const listeners = new Set<() => void>();

function emit(): void {
  for (const listener of listeners) {
    listener();
  }
}

export function setActiveBrowserAuthStatusWindow(
  next: ActiveBrowserAuthStatusWindow,
): void {
  active = next;
  emit();
}

export function clearActiveBrowserAuthStatusWindow(): void {
  if (!active) {
    return;
  }
  active = null;
  emit();
}

export function getActiveBrowserAuthStatusWindow(): ActiveBrowserAuthStatusWindow | null {
  return active;
}

export function closeActiveBrowserAuthStatusWindowFromSystem(): void {
  const current = active;
  if (!current) {
    return;
  }
  clearActiveBrowserAuthStatusWindow();
  const terminal = ['authenticated', 'failed', 'canceled', 'expired'].includes(
    current.snapshot.status,
  );
  if (terminal) {
    current.handlers.onDismiss();
    return;
  }
  void Promise.resolve(current.handlers.onCancel()).then(
    () => current.handlers.onDismiss(),
    () => current.handlers.onDismiss(),
  );
}

export function subscribeToActiveBrowserAuthStatusWindow(
  listener: () => void,
): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export function useActiveBrowserAuthStatusWindow(): ActiveBrowserAuthStatusWindow | null {
  const [state, setState] = useState(() => active);

  useEffect(
    () =>
      subscribeToActiveBrowserAuthStatusWindow(() => {
        setState(active);
      }),
    [],
  );

  return state;
}