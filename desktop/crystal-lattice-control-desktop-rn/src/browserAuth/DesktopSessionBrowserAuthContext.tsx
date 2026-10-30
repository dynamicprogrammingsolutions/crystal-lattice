import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  type ReactNode,
} from 'react';
import { Modal, Pressable, StyleSheet, Text, View } from 'react-native';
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
import { useTheme, type Theme } from '@crystal-lattice/frontend-rn-components';

interface DesktopSessionBrowserAuthContextValue {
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

const DEFAULT_CONTEXT: DesktopSessionBrowserAuthContextValue = {
  available: false,
  unavailableReason:
    'Browser login requires the macOS default-browser adapter.',
  snapshot: IDLE_SNAPSHOT,
  start: async () => {},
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

function BrowserAuthStatusModal({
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
  const terminal = ['authenticated', 'failed', 'canceled', 'expired'].includes(
    snapshot.status,
  );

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
          testID="desktop-session-browser-auth-status"
          accessibilityViewIsModal
          accessibilityLabel="Browser login status"
        >
          <Text
            style={styles.title}
            testID="desktop-session-browser-auth-title"
          >
            {snapshot.label ?? 'Browser login'}
          </Text>
          <Text
            style={styles.message}
            testID="desktop-session-browser-auth-status-message"
            accessibilityLiveRegion="polite"
          >
            {snapshot.message ?? 'Browser login is active.'}
          </Text>
          <View style={styles.actions}>
            {snapshot.canCancel ? (
              <Pressable
                testID="desktop-session-browser-auth-cancel"
                accessibilityRole="button"
                accessibilityLabel="Cancel browser login"
                style={({ pressed }) => [
                  styles.secondaryButton,
                  pressed && styles.buttonPressed,
                ]}
                onPress={onCancel}
              >
                <Text style={styles.secondaryButtonText}>Cancel</Text>
              </Pressable>
            ) : null}
            {terminal ? (
              <Pressable
                testID="desktop-session-browser-auth-close"
                accessibilityRole="button"
                accessibilityLabel="Close browser login status"
                style={({ pressed }) => [
                  styles.primaryButton,
                  pressed && styles.buttonPressed,
                ]}
                onPress={onDismiss}
              >
                <Text style={styles.primaryButtonText}>Close</Text>
              </Pressable>
            ) : null}
          </View>
        </View>
      </View>
    </Modal>
  );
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
  const availability = controller.getAvailability();

  useEffect(() => {
    const flowConnectionId = snapshot.connectionId;
    if (!flowConnectionId) {
      return;
    }
    if (!connections.some(connection => connection.id === flowConnectionId)) {
      void controller.notifyConnectionRemoved(flowConnectionId);
      return;
    }
    if (getBackend(flowConnectionId)) {
      controller.notifyConnectionAvailable(flowConnectionId);
      return;
    }
    if (
      !['authenticated', 'failed', 'canceled', 'expired'].includes(
        snapshot.status,
      )
    ) {
      void controller.cancel();
    }
  }, [
    connections,
    controller,
    getBackend,
    snapshot.connectionId,
    snapshot.status,
  ]);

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
  const value = useMemo<DesktopSessionBrowserAuthContextValue>(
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
    <DesktopSessionBrowserAuthContext.Provider value={value}>
      {children}
      <BrowserAuthStatusModal
        snapshot={snapshot}
        onCancel={() => {
          void cancel();
        }}
        onDismiss={dismiss}
      />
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
      width: 420,
      maxWidth: '100%',
      gap: 16,
      padding: 20,
      borderRadius: 12,
      borderWidth: StyleSheet.hairlineWidth,
      borderColor: theme.border,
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
      paddingVertical: 9,
      borderRadius: 7,
      borderWidth: StyleSheet.hairlineWidth,
      borderColor: theme.border,
    },
    secondaryButtonText: {
      color: theme.primary,
      fontWeight: '600',
    },
    primaryButton: {
      paddingHorizontal: 14,
      paddingVertical: 9,
      borderRadius: 7,
      backgroundColor: theme.primary,
    },
    primaryButtonText: {
      color: theme.textOnPrimary,
      fontWeight: '600',
    },
    buttonPressed: {
      opacity: 0.75,
    },
  });
