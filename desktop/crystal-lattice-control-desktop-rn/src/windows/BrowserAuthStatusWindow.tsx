import React, { useCallback, useMemo } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import {
  ThemeProvider,
  useTheme,
  type Theme,
} from '@crystal-lattice/frontend-rn-components';

import { useDesktopTheme } from '../theme/useDesktopTheme';
import {
  clearActiveBrowserAuthStatusWindow,
  useActiveBrowserAuthStatusWindow,
} from './browserAuthStatusWindowCoordinator';
import { DesktopWindowManager } from './desktopWindowManager';

export function BrowserAuthStatusWindow(): React.JSX.Element {
  const theme = useDesktopTheme();
  return (
    <ThemeProvider theme={theme}>
      <BrowserAuthStatusWindowInner />
    </ThemeProvider>
  );
}

function BrowserAuthStatusWindowInner(): React.JSX.Element {
  const active = useActiveBrowserAuthStatusWindow();
  const theme = useTheme();
  const styles = useMemo(() => createStyles(theme), [theme]);

  const windowKey = active?.windowKey;
  const closeWindow = useCallback(() => {
    if (windowKey) DesktopWindowManager?.closeReactWindow({ windowKey });
  }, [windowKey]);

  if (!active) {
    return <View style={styles.root} />;
  }

  const { snapshot, handlers } = active;
  const terminal = ['authenticated', 'failed', 'canceled', 'expired'].includes(
    snapshot.status,
  );
  const dismiss = () => {
    clearActiveBrowserAuthStatusWindow();
    closeWindow();
    handlers.onDismiss();
  };

  return (
    <View
      style={styles.root}
      testID="desktop-session-browser-auth-status"
      accessibilityLabel="Browser login status"
    >
      <View style={styles.card}>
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
          {!terminal ? (
            <Pressable
              testID="desktop-session-browser-auth-cancel"
              accessibilityRole="button"
              accessibilityLabel="Cancel browser login"
              style={({ pressed }) => [
                styles.secondaryButton,
                pressed && styles.buttonPressed,
              ]}
              onPress={() => {
                void handlers.onCancel();
              }}
            >
              <Text style={styles.secondaryButtonText}>Cancel</Text>
            </Pressable>
          ) : (
            <Pressable
              testID="desktop-session-browser-auth-close"
              accessibilityRole="button"
              accessibilityLabel="Close browser login status"
              style={({ pressed }) => [
                styles.primaryButton,
                pressed && styles.buttonPressed,
              ]}
              onPress={dismiss}
            >
              <Text style={styles.primaryButtonText}>Close</Text>
            </Pressable>
          )}
        </View>
      </View>
    </View>
  );
}

const createStyles = (theme: Theme) =>
  StyleSheet.create({
    root: {
      flex: 1,
      padding: 16,
      backgroundColor: theme.backgroundAlt,
    },
    card: {
      flex: 1,
      gap: 16,
      padding: 18,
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
      flex: 1,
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