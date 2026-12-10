import React, { useMemo } from 'react';

import type {
  PreparedSessionBrowserAuthReceiver,
  SessionBrowserAuthNativeAdapter,
  SessionBrowserAuthNativeEvent,
} from '@crystal-lattice/frontend-sdk';

import { DesktopRichSessionUiHarness } from './DesktopRichSessionUiHarness';

class BrowserAuthWindowHarnessAdapter
  implements SessionBrowserAuthNativeAdapter
{
  private listener:
    | ((event: SessionBrowserAuthNativeEvent) => void)
    | null = null;

  getAvailability() {
    return { available: true };
  }

  async prepare(): Promise<PreparedSessionBrowserAuthReceiver> {
    return {
      flowId: 'desktop-window-harness-flow',
      redirectUri: 'http://localhost:1455/auth/callback',
    };
  }

  async present(): Promise<void> {}

  async consumeCallback(): Promise<null> {
    return null;
  }

  async close(): Promise<void> {}

  subscribe(listener: (event: SessionBrowserAuthNativeEvent) => void) {
    this.listener = listener;
    return () => {
      this.listener = null;
    };
  }
}

export function DesktopBrowserAuthWindowHarness(): React.JSX.Element {
  const adapter = useMemo(() => new BrowserAuthWindowHarnessAdapter(), []);
  return (
    <DesktopRichSessionUiHarness browserAuthNativeAdapter={adapter} />
  );
}