import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  type ReactNode,
} from 'react';
import type {
  AgentBackend,
  ConnectionRecord,
  SessionBrowserAuthElement,
  SessionBrowserAuthFlowSnapshot,
  SessionBrowserAuthNativeAdapter,
  StartSessionBrowserAuthOptions,
} from '@crystal-lattice/frontend-sdk';
import {
  buildApplicationActionsByKey,
  resolveApplicationBrowserAuthElement,
  SessionBrowserAuthController,
  UnavailableSessionBrowserAuthNativeAdapter,
} from '@crystal-lattice/frontend-sdk';
import { useSubscribableSnapshot } from '@crystal-lattice/frontend-sdk-react';
import {
  clearActiveBrowserAuthStatusWindow,
  closeActiveBrowserAuthStatusWindowFromSystem,
  getActiveBrowserAuthStatusWindow,
  setActiveBrowserAuthStatusWindow,
} from '../windows/browserAuthStatusWindowCoordinator';
import {
  desktopWindowEvents,
  DesktopWindowManager,
} from '../windows/desktopWindowManager';

let statusWindowSequence = 0;

function nextStatusWindowKey(): string {
  statusWindowSequence += 1;
  return statusWindowSequence === 1 ? 'browserAuthStatus' : `browserAuthStatus:${statusWindowSequence}`;
}

interface DesktopSessionBrowserAuthContextValue {
  available: boolean;
  unavailableReason: string | null;
  snapshot: SessionBrowserAuthFlowSnapshot;
  start: (options: StartSessionBrowserAuthOptions) => Promise<void>;
  startApplication: (connectionId: string, plugin: string, elementId: string) => Promise<boolean>;
  cancel: () => Promise<void>;
  dismiss: () => void;
}

const IDLE_SNAPSHOT: SessionBrowserAuthFlowSnapshot = {
  status: 'idle',
  flowId: null,
  connectionId: null,
  sessionId: null,
  elementId: null,
  label: null,
  expiresAt: null,
  errorCode: null,
  message: null,
  canCancel: false,
  waitingForConnection: false,
};

const DEFAULT_CONTEXT: DesktopSessionBrowserAuthContextValue = {
  available: false,
  unavailableReason:
    'Browser login requires the macOS default-browser adapter.',
  snapshot: IDLE_SNAPSHOT,
  start: async () => {},
  startApplication: async () => false,
  cancel: async () => {},
  dismiss: () => {},
};

const DesktopSessionBrowserAuthContext =
  createContext<DesktopSessionBrowserAuthContextValue>(DEFAULT_CONTEXT);

interface DesktopSessionBrowserAuthProviderProps {
  children: ReactNode;
  connections: readonly ConnectionRecord[];
  getBackend: (connectionId: string) => AgentBackend | null;
  nativeAdapter?: SessionBrowserAuthNativeAdapter;
}

export function DesktopSessionBrowserAuthProvider({
  children,
  connections,
  getBackend,
  nativeAdapter,
}: DesktopSessionBrowserAuthProviderProps) {
  const fallbackAdapter = useMemo(
    () => new UnavailableSessionBrowserAuthNativeAdapter(),
    [],
  );
  const adapter = nativeAdapter ?? fallbackAdapter;
  const connectionsRef = useRef(connections);
  const getBackendRef = useRef(getBackend);
  connectionsRef.current = connections;
  getBackendRef.current = getBackend;

  const controller = useMemo(
    () =>
      new SessionBrowserAuthController({
        nativeAdapter: adapter,
        hasConnection: connectionId =>
          connectionsRef.current.some(
            connection => connection.id === connectionId,
          ),
        getBackendForConnection: connectionId =>
          getBackendRef.current(connectionId),
      }),
    [adapter],
  );
  const snapshot = useSubscribableSnapshot(controller);
  useEffect(() => {
    if (snapshot.status === 'failed') console.warn('[BrowserAuth] Login failed:', snapshot.errorCode);
  }, [snapshot.status, snapshot.errorCode]);
  const availability = controller.getAvailability();
  const flowConnectionStateRef = useRef<{
    connectionId: string;
    exists: boolean;
    backendAvailable: boolean;
    status: SessionBrowserAuthFlowSnapshot['status'];
  } | null>(null);

  useEffect(() => {
    const flowConnectionId = snapshot.connectionId;
    if (!flowConnectionId) {
      flowConnectionStateRef.current = null;
      return;
    }
    const exists = connections.some(
      connection => connection.id === flowConnectionId,
    );
    const backendAvailable = exists && Boolean(getBackend(flowConnectionId));
    const previous = flowConnectionStateRef.current;
    flowConnectionStateRef.current = {
      connectionId: flowConnectionId,
      exists,
      backendAvailable,
      status: snapshot.status,
    };

    if (!exists) {
      if (
        !previous ||
        previous.connectionId !== flowConnectionId ||
        previous.exists
      ) {
        void controller.notifyConnectionRemoved(flowConnectionId);
      }
      return;
    }
    if (backendAvailable) {
      if (
        !previous ||
        previous.connectionId !== flowConnectionId ||
        !previous.backendAvailable ||
        (snapshot.status === 'awaiting_reconnect' &&
          previous.status !== 'awaiting_reconnect')
      ) {
        controller.notifyConnectionAvailable(flowConnectionId);
      }
      return;
    }
    if (
      (!previous ||
        previous.connectionId !== flowConnectionId ||
        previous.backendAvailable) &&
      !['authenticated', 'failed', 'canceled', 'expired'].includes(
        snapshot.status,
      )
    ) {
      if (snapshot.sessionId === null) controller.notifyConnectionUnavailable(flowConnectionId);
      else void controller.cancel();
    }
  }, [
    connections,
    controller,
    getBackend,
    snapshot.connectionId,
    snapshot.sessionId,
    snapshot.status,
  ]);

  useEffect(() => () => controller.close(), [controller]);

  const statusWindowDismissedRef = useRef(false);
  const statusWindowKeyRef = useRef<string | null>(null);
  const start = useCallback(
    async (options: StartSessionBrowserAuthOptions) => {
      statusWindowDismissedRef.current = false;
      // Closing and restarting can be batched without an idle render. Retire
      // the old native identity here so its late close event stays harmless.
      const previousWindowKey = statusWindowKeyRef.current;
      statusWindowKeyRef.current = null;
      if (previousWindowKey) DesktopWindowManager?.closeReactWindow({ windowKey: previousWindowKey });
      await controller.start(options);
    },
    [controller],
  );
  const startApplication = useCallback(async (connectionId: string, plugin: string, elementId: string) => {
    const backend = getBackendRef.current(connectionId);
    if (!backend) return false;
    const [elements, actions] = await Promise.all([
      backend.listApplicationUiSchema({ pluginId: plugin }),
      backend.listApplicationActions({ pluginId: plugin }),
    ]);
    if (getBackendRef.current(connectionId) !== backend) return false;
    const element = resolveApplicationBrowserAuthElement(plugin, elementId, {
      elements, actionsByKey: buildApplicationActionsByKey(actions),
    });
    if (!element) return false;
    await start({ connectionId, sessionId: null, element });
    return true;
  }, [start]);
  const cancel = useCallback(async () => {
    await controller.cancel();
  }, [controller]);
  const dismiss = useCallback(() => controller.dismiss(), [controller]);

  useEffect(() => {
    const subscription = desktopWindowEvents?.addListener(
      'reactWindowCancelled',
      payload => {
        if (!statusWindowKeyRef.current || payload?.windowKey !== statusWindowKeyRef.current) {
          return;
        }
        statusWindowKeyRef.current = null;
        if (!getActiveBrowserAuthStatusWindow()) {
          return;
        }
        statusWindowDismissedRef.current = true;
        closeActiveBrowserAuthStatusWindowFromSystem();
      },
    );
    return () => subscription?.remove();
  }, []);

  useEffect(() => {
    if (snapshot.status === 'idle') {
      statusWindowDismissedRef.current = false;
      clearActiveBrowserAuthStatusWindow();
      const windowKey = statusWindowKeyRef.current;
      statusWindowKeyRef.current = null;
      if (windowKey) DesktopWindowManager?.closeReactWindow({ windowKey });
      return;
    }

    if (statusWindowDismissedRef.current) {
      clearActiveBrowserAuthStatusWindow();
      return;
    }

    const shouldOpen = statusWindowKeyRef.current === null;
    const windowKey = statusWindowKeyRef.current ?? nextStatusWindowKey();
    statusWindowKeyRef.current = windowKey;
    setActiveBrowserAuthStatusWindow({
      windowKey,
      snapshot,
      handlers: {
        onCancel: cancel,
        onDismiss: dismiss,
      },
    });
    if (shouldOpen) {
      DesktopWindowManager?.openReactWindow({
        windowKey,
        moduleName: 'BrowserAuthStatusWindow',
        title: snapshot.label ?? 'Browser login',
        width: 460,
        height: 240,
      });
    }
  }, [cancel, dismiss, snapshot]);

  useEffect(
    () => () => {
      clearActiveBrowserAuthStatusWindow();
      const windowKey = statusWindowKeyRef.current;
      statusWindowKeyRef.current = null;
      if (windowKey) DesktopWindowManager?.closeReactWindow({ windowKey });
    },
    [],
  );

  const value = useMemo<DesktopSessionBrowserAuthContextValue>(
    () => ({
      available: availability.available,
      unavailableReason: availability.reason ?? null,
      snapshot,
      start,
      startApplication,
      cancel,
      dismiss,
    }),
    [
      availability.available,
      availability.reason,
      cancel,
      dismiss,
      snapshot,
      start,
      startApplication,
    ],
  );

  return (
    <DesktopSessionBrowserAuthContext.Provider value={value}>
      {children}
    </DesktopSessionBrowserAuthContext.Provider>
  );
}

export function useDesktopSessionBrowserAuth() {
  return useContext(DesktopSessionBrowserAuthContext);
}

export function desktopSessionBrowserAuthActionKey(
  element: Pick<SessionBrowserAuthElement, 'id'>,
): string {
  return `session_browser_auth:${element.id}`;
}
