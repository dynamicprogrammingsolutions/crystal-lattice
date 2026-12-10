import React, { useRef, useState } from "react";
import { Platform, StyleSheet, Text, TouchableOpacity, View } from "react-native";
import Icon from "react-native-vector-icons/Feather";
import PanelModalFrame from "../components/PanelModalFrame";
import { useTheme } from "../theme";
import type { MobileBridgeAccount } from "./useBridgeAccount";

export function AccountMenu({
  account, onLogin, onSettings,
}: {
  account: MobileBridgeAccount; onLogin: () => void; onSettings: () => void;
}) {
  const theme = useTheme();
  const [open, setOpen] = useState(false);
  const pendingAction = useRef<(() => void) | null>(null);
  const signedIn = account.status.state === "signed_in";
  const dismissed = () => {
    const pending = pendingAction.current;
    pendingAction.current = null;
    pending?.();
  };
  const action = (run: () => void) => {
    pendingAction.current = run;
    setOpen(false);
    if (Platform.OS !== "ios") setTimeout(dismissed, 300);
  };
  return (
    <>
      <TouchableOpacity
        testID="global-account-menu"
        accessibilityRole="button"
        accessibilityLabel={signedIn ? `Account ${account.status.name ?? "signed in"}` : "Account, signed out"}
        onPress={() => setOpen(true)}
        style={styles.trigger}
      >
        <Icon name="user" size={22} color={theme.primary} />
      </TouchableOpacity>
      <PanelModalFrame
        visible={open} testID="global-account-panel" title="Account"
        onDismiss={Platform.OS === "ios" ? dismissed : undefined}
        onRequestClose={() => { pendingAction.current = null; setOpen(false); }}
      >
        <Text testID="global-account-state" style={[styles.text, { color: theme.text }]}>
          {account.busy ? "Signing in…" : !account.loaded ? "Loading account…" :
            signedIn ? account.status.name ?? "Signed in" :
              account.status.state === "unavailable" ? "Sign-in service unavailable" : "Signed out"}
        </Text>
        <Text testID="global-account-issuer" style={{ color: theme.textSecondary }}>
          {new URL(account.profile.issuer).host}
        </Text>
        <View style={styles.actions}>
          <TouchableOpacity
            testID={signedIn ? "global-account-switch" : "global-account-login"}
            accessibilityRole="button" disabled={!account.loaded || account.busy}
            onPress={() => action(() => {
              if (signedIn) void account.logout().then(onLogin);
              else onLogin();
            })}
          >
            <Text style={{ color: theme.primary }}>{signedIn ? "Switch account" : "Log in"}</Text>
          </TouchableOpacity>
          {signedIn ? (
            <TouchableOpacity
              testID="global-account-logout" accessibilityRole="button"
              onPress={() => action(() => { void account.logout(); })}
            >
              <Text style={{ color: theme.primary }}>Sign out</Text>
            </TouchableOpacity>
          ) : null}
          <TouchableOpacity
            testID="global-account-settings" accessibilityRole="button"
            onPress={() => action(onSettings)}
          >
            <Text style={{ color: theme.primary }}>Account settings</Text>
          </TouchableOpacity>
        </View>
      </PanelModalFrame>
    </>
  );
}

const styles = StyleSheet.create({
  trigger: { padding: 10 },
  text: { fontSize: 17, fontWeight: "600", marginBottom: 8 },
  actions: { gap: 22, paddingVertical: 20 },
});