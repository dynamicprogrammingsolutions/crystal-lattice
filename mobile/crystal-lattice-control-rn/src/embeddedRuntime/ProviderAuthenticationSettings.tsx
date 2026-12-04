import React, { useMemo } from "react";
import { StyleSheet, Text, TouchableOpacity, View } from "react-native";
import type {
  ActionDisplayFollowupAction,
  ActionDisplayPayload,
  SessionBrowserAuthFlowSnapshot,
} from "@crystal-lattice/frontend-sdk";
import type { ApplicationActionDialogFieldRenderers } from "@crystal-lattice/frontend-rn-components";

import ActionDisplayCard from "../components/ActionDisplayCard";
import { useTheme, type Theme } from "../theme";
import type {
  EmbeddedProviderAuthMode,
  EmbeddedProviderProfileId,
} from "./embeddedPythonRuntime";

interface ProviderAuthenticationSettingsProps {
  profileId: Extract<EmbeddedProviderProfileId, "openai" | "anthropic">;
  loginMode: Extract<EmbeddedProviderAuthMode, "chatgpt" | "oauth">;
  loginLabel: string;
  browserLoginLabel?: string;
  accountLabel: string;
  authMode: EmbeddedProviderAuthMode;
  onAuthModeChanged: (authMode: EmbeddedProviderAuthMode) => void;
  apiKeyField: React.ReactNode;
  authState: string | null;
  activeActionId: string | null;
  display: ActionDisplayPayload | null;
  loginDetails: { url: string; code: string } | null;
  browserAvailable: boolean;
  browserSnapshot: SessionBrowserAuthFlowSnapshot | null;
  onStartBrowserLogin: () => void;
  deviceCodeAvailable?: boolean;
  onRunAction: (actionId: string) => void;
  statusActions: readonly {
    actionId: string;
    label: string;
  }[];
  onDismissDisplay: () => void;
  onFollowupAction: (
    action: ActionDisplayFollowupAction,
    formValues?: Record<string, any>
  ) => void;
  fieldRenderers: ApplicationActionDialogFieldRenderers;
}

export default function ProviderAuthenticationSettings({
  profileId,
  loginMode,
  loginLabel,
  browserLoginLabel,
  accountLabel,
  authMode,
  onAuthModeChanged,
  apiKeyField,
  authState,
  activeActionId,
  display,
  loginDetails,
  browserAvailable,
  browserSnapshot,
  onStartBrowserLogin,
  deviceCodeAvailable = false,
  onRunAction,
  statusActions,
  onDismissDisplay,
  onFollowupAction,
  fieldRenderers,
}: ProviderAuthenticationSettingsProps) {
  const theme = useTheme();
  const styles = useMemo(() => createStyles(theme), [theme]);
  const accountSlug = profileId === "openai" ? "chatgpt" : "anthropic";
  const browserBusy =
    browserSnapshot !== null &&
    !["idle", "authenticated", "failed", "canceled", "expired"].includes(
      browserSnapshot.status
    );

  return (
    <View testID={`embedded-${profileId}-auth-settings`} style={styles.section}>
      <Text style={styles.title}>Authentication</Text>
      <View testID={`embedded-provider-${profileId}-default-authentication`}>
        <Text style={styles.label}>Default authentication</Text>
        <Text style={styles.explanation}>
          Sessions use this authentication method unless overridden in Session
          Settings.
        </Text>
        <View style={styles.actions}>
          {[
            { mode: "api" as const, label: "API key" },
            { mode: loginMode, label: loginLabel },
          ].map(({ mode, label }) => (
            <TouchableOpacity
              key={mode}
              testID={`embedded-provider-${profileId}-auth-${mode}`}
              accessibilityRole="radio"
              accessibilityLabel={label}
              accessibilityState={{ selected: mode === authMode }}
              accessibilityActions={[
                { name: "activate", label: "Select authentication" },
              ]}
              onAccessibilityAction={(event) => {
                if (event.nativeEvent.actionName === "activate") {
                  onAuthModeChanged(mode);
                }
              }}
              onPress={() => onAuthModeChanged(mode)}
              style={[
                styles.button,
                mode === authMode && styles.selectedButton,
              ]}
            >
              <Text
                style={[
                  styles.buttonText,
                  mode === authMode && styles.selectedText,
                ]}
              >
                {label}
              </Text>
            </TouchableOpacity>
          ))}
        </View>
        <Text
          testID={`embedded-provider-${profileId}-auth-selected`}
          style={styles.explanation}
        >
          {`Default authentication: ${
            authMode === "api" ? "API key" : loginLabel
          }`}
        </Text>
      </View>

      {apiKeyField}

      <View
        testID={`embedded-provider-${profileId}-${accountSlug}-account`}
        style={styles.account}
      >
        <Text style={styles.label}>{accountLabel}</Text>
        <Text
          testID={`embedded-provider-${profileId}-${accountSlug}-auth-state`}
          style={styles.explanation}
        >
          {`${accountLabel} status: ${
            browserSnapshot?.status ?? authState ?? "not checked"
          }`}
        </Text>
        <View style={styles.actions}>
          {browserLoginLabel ? (
            <TouchableOpacity
              testID={`embedded-provider-${profileId}-browser-login`}
              accessibilityRole="button"
              accessibilityLabel={browserLoginLabel}
              disabled={
                !browserAvailable || browserBusy || activeActionId !== null
              }
              onPress={onStartBrowserLogin}
              style={[
                styles.primaryButton,
                (!browserAvailable || browserBusy || activeActionId !== null) &&
                  styles.disabled,
              ]}
            >
              <Text style={styles.primaryButtonText}>
                {browserBusy ? "Browser login active…" : browserLoginLabel}
              </Text>
            </TouchableOpacity>
          ) : null}
          {deviceCodeAvailable ? (
            <TouchableOpacity
              testID={`embedded-provider-${profileId}-device-login`}
              accessibilityRole="button"
              accessibilityLabel="Use device code instead"
              disabled={browserBusy || activeActionId !== null}
              onPress={() => onRunAction("login_start")}
              style={[
                styles.button,
                (browserBusy || activeActionId !== null) && styles.disabled,
              ]}
            >
              <Text style={styles.buttonText}>Use device code instead</Text>
            </TouchableOpacity>
          ) : null}
          {statusActions.map(({ actionId, label }) => (
            <TouchableOpacity
              key={actionId}
              testID={`embedded-provider-${profileId}-${accountSlug}-${actionId}`}
              accessibilityRole="button"
              accessibilityLabel={label}
              disabled={activeActionId !== null || browserBusy}
              onPress={() => onRunAction(actionId)}
              style={[
                styles.button,
                (activeActionId !== null || browserBusy) && styles.disabled,
              ]}
            >
              <Text style={styles.buttonText}>
                {activeActionId === actionId ? "Working…" : label}
              </Text>
            </TouchableOpacity>
          ))}
        </View>
        {browserSnapshot?.message ? (
          <Text
            testID={`embedded-provider-${profileId}-browser-status`}
            style={styles.explanation}
          >
            {browserSnapshot.status === "failed" && !deviceCodeAvailable
              ? "Browser login could not be completed. Try again."
              : browserSnapshot.message}
          </Text>
        ) : null}
        {display ? (
          <ActionDisplayCard
            display={display}
            activeActionId={activeActionId}
            bodyTestID={`embedded-provider-${profileId}-${accountSlug}-display`}
            onDismiss={onDismissDisplay}
            onFollowupAction={onFollowupAction}
            fieldRenderers={fieldRenderers}
            compact
            bounded
          />
        ) : null}
        {loginDetails ? (
          <View>
            <Text style={styles.explanation}>
              Complete login in another browser:
            </Text>
            <Text
              testID={`embedded-provider-${profileId}-${accountSlug}-login-url`}
              style={styles.explanation}
              selectable
            >
              {loginDetails.url}
            </Text>
            <Text
              testID={`embedded-provider-${profileId}-${accountSlug}-login-code`}
              style={styles.explanation}
              selectable
            >
              {loginDetails.code}
            </Text>
          </View>
        ) : null}
      </View>
    </View>
  );
}

const createStyles = (theme: Theme) =>
  StyleSheet.create({
    section: { marginTop: 12, gap: 10 },
    title: {
      color: theme.text,
      fontWeight: "700",
      fontSize: theme.typography.fontSize.normal,
    },
    label: {
      color: theme.textSecondary,
      fontWeight: "600",
      fontSize: theme.typography.fontSize.small,
    },
    explanation: {
      color: theme.textSecondary,
      fontSize: theme.typography.fontSize.small,
      marginTop: 4,
    },
    account: { gap: 8 },
    actions: {
      flexDirection: "row",
      flexWrap: "wrap",
      gap: 8,
      marginTop: 8,
    },
    button: {
      borderRadius: 8,
      borderWidth: StyleSheet.hairlineWidth,
      borderColor: theme.border,
      backgroundColor: theme.surface,
      paddingHorizontal: 12,
      paddingVertical: 8,
    },
    primaryButton: {
      borderRadius: 8,
      backgroundColor: theme.primary,
      paddingHorizontal: 12,
      paddingVertical: 8,
    },
    selectedButton: {
      borderColor: theme.primary,
      backgroundColor: theme.primary,
    },
    buttonText: { color: theme.primary, fontWeight: "600" },
    primaryButtonText: { color: theme.textOnPrimary, fontWeight: "700" },
    selectedText: { color: theme.textOnPrimary },
    disabled: { opacity: 0.45 },
  });
