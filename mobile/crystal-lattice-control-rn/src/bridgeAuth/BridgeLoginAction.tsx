import React from "react";
import { StyleSheet, Text, TouchableOpacity } from "react-native";
import Icon from "react-native-vector-icons/Feather";
import { useTheme } from "../theme";
import type { MobileBridgeAuthManager } from "./mobileBridgeAuth";
import { useBridgeLoginAction } from "./useBridgeLoginAction";

export function BridgeLoginAction({
  manager,
  url,
  profileHint,
  onLogin,
  testID,
}: {
  manager: MobileBridgeAuthManager;
  url: string;
  profileHint?: string;
  onLogin: (url: string) => Promise<void>;
  testID: string;
}) {
  const theme = useTheme();
  const login = useBridgeLoginAction({ manager, url, profileHint, onLogin });
  if (!login.available) return null;
  return (
    <TouchableOpacity
      testID={testID}
      accessibilityRole="button"
      accessibilityLabel={`Log in to bridge ${url}`}
      disabled={login.busy}
      style={styles.button}
      onPress={(event) => {
        event.stopPropagation();
        void login.run();
      }}
    >
      <Icon name="log-in" size={18} color={theme.primary} />
      <Text style={{ color: theme.primary }}>
        {login.busy ? "Signing in…" : "Log in"}
      </Text>
    </TouchableOpacity>
  );
}

const styles = StyleSheet.create({
  button: { flexDirection: "row", alignItems: "center", gap: 6, padding: 8 },
});
