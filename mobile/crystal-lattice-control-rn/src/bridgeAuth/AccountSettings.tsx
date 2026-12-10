import React, { useEffect, useState } from "react";
import { Keyboard, StyleSheet, Text, TextInput, TouchableOpacity, View } from "react-native";
import { useTheme } from "../theme";
import { DEFAULT_LOGIN_PROFILE, validateLoginProfile } from "./accountProfileSettings";
import type { MobileBridgeAccount } from "./useBridgeAccount";

export function AccountSettings({ account }: { account: MobileBridgeAccount }) {
  const theme = useTheme();
  const [issuer, setIssuer] = useState(account.profile.issuer);
  const [client, setClient] = useState(account.profile.clientId);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  useEffect(() => {
    setIssuer(account.profile.issuer);
    setClient(account.profile.clientId);
  }, [account.profile]);
  async function save() {
    setSaved(false);
    try {
      await account.update(validateLoginProfile(issuer, client));
      setError("");
      setSaved(true);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Account settings could not be saved.");
    }
  }
  return (
    <View testID="account-settings" style={styles.section}>
      <Text style={[styles.title, { color: theme.text }]}>Account</Text>
      <Text style={{ color: theme.textSecondary }}>Login server URL</Text>
      <TextInput
        testID="account-issuer-input" accessibilityLabel="Login server URL"
        value={issuer} onChangeText={value => { setIssuer(value); setSaved(false); }}
        selectTextOnFocus returnKeyType="done" onSubmitEditing={Keyboard.dismiss}
        autoCapitalize="none" autoCorrect={false} keyboardType="url"
        style={[styles.input, { color: theme.text, borderColor: theme.border }]}
      />
      <Text style={{ color: theme.textSecondary }}>Use the full issuer URL provided by your sign-in server.</Text>
      <Text style={{ color: theme.textSecondary }}>Public client ID (advanced)</Text>
      <TextInput
        testID="account-client-input" accessibilityLabel="Public client ID"
        value={client} onChangeText={value => { setClient(value); setSaved(false); }}
        selectTextOnFocus returnKeyType="done" onSubmitEditing={Keyboard.dismiss}
        autoCapitalize="none" autoCorrect={false}
        style={[styles.input, { color: theme.text, borderColor: theme.border }]}
      />
      <View style={styles.buttons}>
        <TouchableOpacity
          testID="account-settings-save" accessibilityRole="button"
          disabled={!account.loaded || account.busy} onPress={() => { void save(); }}
        >
          <Text style={{ color: theme.primary }}>Save account settings</Text>
        </TouchableOpacity>
        <TouchableOpacity
          testID="account-settings-defaults" accessibilityRole="button"
          onPress={() => {
            setIssuer(DEFAULT_LOGIN_PROFILE.issuer);
            setClient(DEFAULT_LOGIN_PROFILE.clientId);
            setSaved(false);
          }}
        >
          <Text style={{ color: theme.primary }}>Use default</Text>
        </TouchableOpacity>
      </View>
      {saved ? <Text testID="account-settings-saved" style={{ color: theme.success }}>Account settings saved</Text> : null}
      {error || account.error ? <Text testID="account-settings-error" style={{ color: theme.danger }}>{error || account.error?.message}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  section: { gap: 10, paddingVertical: 12 },
  title: { fontSize: 18, fontWeight: "600" },
  input: { borderWidth: 1, borderRadius: 8, padding: 10, minHeight: 44 },
  buttons: { gap: 16, paddingVertical: 10 },
});