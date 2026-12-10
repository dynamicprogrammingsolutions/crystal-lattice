import React, { useEffect, useState } from "react";
import { StyleSheet, Text, TouchableOpacity } from "react-native";
import Icon from "react-native-vector-icons/Feather";
import { useTheme } from "../theme";
import type { MobileBridgeAuthManager } from "./mobileBridgeAuth";

export function BridgeLoginAction({
  manager, url, profileHint, onLogin, testID,
}: {
  manager: MobileBridgeAuthManager;
  url: string;
  profileHint?: string;
  onLogin: (url: string) => Promise<void>;
  testID: string;
}) {
  const theme = useTheme();
  const [enabled, setEnabled] = useState(Boolean(profileHint?.includes("|")));
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    setEnabled(Boolean(profileHint?.includes("|")));
    const timer = setTimeout(() => {
      void manager.bridgeProfile(url).then(profile => {
        if (active) setEnabled(profile !== null);
      }).catch(() => {});
    }, 300);
    return () => { active = false; clearTimeout(timer); };
  }, [manager, url, profileHint]);
  if (!enabled) return null;
  return (
    <TouchableOpacity
      testID={testID} accessibilityRole="button"
      accessibilityLabel={`Log in to bridge ${url}`} disabled={busy}
      style={styles.button}
      onPress={event => {
        event.stopPropagation();
        setBusy(true);
        void onLogin(url).finally(() => setBusy(false));
      }}
    >
      <Icon name="log-in" size={18} color={theme.primary} />
      <Text style={{ color: theme.primary }}>{busy ? "Signing in…" : "Log in"}</Text>
    </TouchableOpacity>
  );
}

const styles = StyleSheet.create({
  button: { flexDirection: "row", alignItems: "center", gap: 6, padding: 8 },
});