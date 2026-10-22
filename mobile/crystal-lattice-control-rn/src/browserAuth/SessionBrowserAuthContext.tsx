import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  type ReactNode,
} from 'react';
import {
  Modal,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import type {
  AgentBackend,
  ConnectionRecord,
  SessionBrowserAuthElement,
  SessionBrowserAuthFlowSnapshot,
  SessionBrowserAuthNativeAdapter,
  StartSessionBrowserAuthOptions,
} from '@crystal-lattice/frontend-sdk';
import {
  SessionBrowserAuthController,
  UnavailableSessionBrowserAuthNativeAdapter,
} from '@crystal-lattice/frontend-sdk';
import { useSubscribableSnapshot } from '@crystal-lattice/frontend-sdk-react';

import { useTheme, type Theme } from '../theme';

interface SessionBrowserAuthContextValue {
  available: boolean;
  unavailableReason: string | null;
  snapshot: SessionBrowserAuthFlowSnapshot;
  start: (options: StartSessionBrowserAuthOptions) => Promise<void>;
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

const DEFAULT_CONTEXT: SessionBrowserAuthContextValue = {
  available: false,
  unavailableReason: 'Browser login requires a native system-browser adapter.',
  snapshot: IDLE_SNAPSHOT,
  start: async () => {},
  cancel: async () => {},
  dismiss: () => {},
};

const SessionBrowserAuthContext =
  createContext<SessionBrowserAuthContextValue>(DEFAULT_CONTEXT);

interface SessionBrowserAuthProviderProps {
  children: ReactNode;
  connections: readonly ConnectionRecord[];
  activeConnectionId: string | null;
  backend: AgentBackend | null;
  nativeAdapter?: SessionBrowserAuthNativeAdapter;
}

function SessionBrowserAuthStatusModal({
  snapshot,
  onCancel,
  onDismiss,
}: {
  snapshot: SessionBrowserAuthFlowSnapshot;
  onCancel: () => void;
  onDismiss: () => void;
}) {
  const theme = useTheme();
  const styles = useMemo(() => createStyles(theme), [theme]);
  const visible = snapshot.status !== 'idle';
  const terminal = [
    'authenticated',
    'failed',
    'canceled',
    'expired',
  ].includes(snapshot.status);

  return (
    <Modal
      transparent
      animationType="fade"
      visible={visible}
      onRequestClose={() => {
        if (snapshot.canCancel) {
          onCancel();
        } else if (terminal) {
          onDismiss();
        }
      }}
    >
      <View style={styles.backdrop}>
        <View
          style={styles.card}
          testID="session-browser-auth-status"
          accessibilityViewIsModal
        >
          <Text style={styles.title}>
            {snapshot.label ?? 'Browser login'}
          </Text>
          <Text
            style={styles.message}
            testID="session-browser-auth-status-message"
          >
            {snapshot.message ?? 'Browser login is active.'}
          </Text>
          <View style={styles.actions}>
            {snapshot.canCancel ? (
              <TouchableOpacity
                testID="session-browser-auth-cancel"
                accessibilityRole="button"
                accessibilityLabel="Cancel browser login"
                style={styles.secondaryButton}
                onPress={onCancel}
              >
                <Text style={styles.secondaryButtonText}>Cancel</Text>
              </TouchableOpacity>
            ) : null}
            {terminal ? (
              <TouchableOpacity
                testID="session-browser-auth-close"
                accessibilityRole="button"
                accessibilityLabel="Close browser login status"
                style={styles.primaryButton}
                onPress={onDismiss}
              >
                <Text style={styles.primaryButtonText}>Close</Text>
              </TouchableOpacity>
            ) : null}
          </View>
        </View>
      </View>
    </Modal>
  );
}

export function SessionBrowserAuthProvider({
  children,
  connections,
  activeConnectionId,
  backend,
  nativeAdapter,
}: SessionBrowserAuthProviderProps) {
  const fallbackAdapter = useMemo(
    () => new UnavailableSessionBrowserAuthNativeAdapter(),
    [],
  );
  const adapter = nativeAdapter ?? fallbackAdapter;
  const connectionsRef = useRef(connections);
  const activeConnectionIdRef = useRef(activeConnectionId);
  const backendRef = useRef(backend);
  connectionsRef.current = connections;
  activeConnectionIdRef.current = activeConnectionId;
  backendRef.current = backend;

  const controller = useMemo(
    () =>
      new SessionBrowserAuthController({
        nativeAdapter: adapter,
        hasConnection: (connectionId) =>
          connectionsRef.current.some(
            (connection) => connection.id === connectionId,
          ),
        getBackendForConnection: (connectionId) =>
          activeConnectionIdRef.current === connectionId
            ? backendRef.current
            : null,
      }),
    [adapter],
  );
  const snapshot = useSubscribableSnapshot(controller);
  const availability = controller.getAvailability();

  useEffect(() => {
    const flowConnectionId = controller.getSnapshot().connectionId;
    if (!flowConnectionId) {
      return;
    }
    if (
      !connections.some((connection) => connection.id === flowConnectionId)
    ) {
      void controller.notifyConnectionRemoved(flowConnectionId);
      return;
    }
    if (flowConnectionId === activeConnectionId && backend) {
      controller.notifyConnectionAvailable(flowConnectionId);
    } else {
      controller.notifyConnectionUnavailable(flowConnectionId);
    }
  }, [activeConnectionId, backend, connections, controller]);

  useEffect(() => () => controller.close(), [controller]);

  const start = useCallback(
    async (options: StartSessionBrowserAuthOptions) => {
      await controller.start(options);
    },
    [controller],
  );
  const cancel = useCallback(async () => {
    await controller.cancel();
  }, [controller]);
  const dismiss = useCallback(() => controller.dismiss(), [controller]);
  const value = useMemo<SessionBrowserAuthContextValue>(
    () => ({
      available: availability.available,
      unavailableReason: availability.reason ?? null,
      snapshot,
      start,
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
    ],
  );

  return (
    <SessionBrowserAuthContext.Provider value={value}>
      {children}
      <SessionBrowserAuthStatusModal
        snapshot={snapshot}
        onCancel={() => {
          void cancel();
        }}
        onDismiss={dismiss}
      />
    </SessionBrowserAuthContext.Provider>
  );
}

export function useSessionBrowserAuth(): SessionBrowserAuthContextValue {
  return useContext(SessionBrowserAuthContext);
}

export function sessionBrowserAuthActionKey(
  element: Pick<SessionBrowserAuthElement, 'id'>,
): string {
  return `session_browser_auth:${element.id}`;
}

const createStyles = (theme: Theme) =>
  StyleSheet.create({
    backdrop: {
      flex: 1,
      alignItems: 'center',
      justifyContent: 'center',
      padding: 24,
      backgroundColor: theme.modalBackdrop,
    },
    card: {
      width: '100%',
      maxWidth: 420,
      gap: 16,
      padding: 20,
      borderRadius: 14,
      backgroundColor: theme.surface,
    },
    title: {
      color: theme.text,
      fontSize: theme.typography.fontSize.title,
      lineHeight: theme.typography.lineHeight.title,
      fontWeight: '700',
    },
    message: {
      color: theme.textSecondary,
      fontSize: theme.typography.fontSize.normal,
      lineHeight: theme.typography.lineHeight.normal,
    },
    actions: {
      flexDirection: 'row',
      justifyContent: 'flex-end',
      gap: 10,
    },
    secondaryButton: {
      paddingHorizontal: 14,
      paddingVertical: 10,
      borderRadius: 8,
      borderWidth: StyleSheet.hairlineWidth,
      borderColor: theme.border,
    },
    secondaryButtonText: {
      color: theme.primary,
      fontWeight: '600',
    },
    primaryButton: {
      paddingHorizontal: 14,
      paddingVertical: 10,
      borderRadius: 8,
      backgroundColor: theme.primary,
    },
    primaryButtonText: {
      color: theme.textOnPrimary,
      fontWeight: '600',
    },
  });