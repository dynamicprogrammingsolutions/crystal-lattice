import React, { useEffect, useMemo, useRef, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { SafeAreaProvider } from "react-native-safe-area-context";

import { createProductionSessionBrowserAuthNativeAdapter } from "../browserAuth/sessionBrowserAuthNativeAdapter";
import { lightTheme, ThemeProvider } from "../theme";

interface MobileBrowserAuthNativeHarnessProps {
  clcBrowserAuthAuthorizeUrl?: string;
  clcBrowserAuthScenario?: string;
  clcBrowserAuthPorts?: string;
  clcBrowserAuthPath?: string;
}

const presentation = {
  ios: {
    kind: "as_web_authentication_session" as const,
    prefers_ephemeral: false,
  },
  android: {
    kind: "custom_tabs" as const,
  },
};

export function MobileBrowserAuthNativeHarness({
  clcBrowserAuthAuthorizeUrl,
  clcBrowserAuthScenario,
  clcBrowserAuthPorts,
  clcBrowserAuthPath,
}: MobileBrowserAuthNativeHarnessProps): React.JSX.Element {
  const [status, setStatus] = useState("starting");
  const [started, setStarted] = useState(false);
  const flowIdRef = useRef<string | null>(null);
  const cancelRef = useRef<() => void>(() => {});
  const waitingForStart =
    clcBrowserAuthScenario === "present_on_tap" && !started;
  const callbackPath = clcBrowserAuthPath || "/auth/callback";
  const ports = useMemo(
    () =>
      (clcBrowserAuthPorts || "1455,1457")
        .split(",")
        .map((value) => Number(value.trim())),
    [clcBrowserAuthPorts]
  );
  const receiver = useMemo(
    () => ({
      owner: "ui" as const,
      bind_host: "127.0.0.1" as const,
      advertised_host: "localhost" as const,
      ports,
      path: callbackPath,
      bind_before_start: true as const,
      redirect_uri_param: "redirect_uri",
      one_shot: true as const,
    }),
    [callbackPath, ports]
  );

  useEffect(() => {
    if (waitingForStart) {
      return;
    }
    const adapter = createProductionSessionBrowserAuthNativeAdapter();
    cancelRef.current = () => {
      if (flowIdRef.current) {
        void adapter.close(flowIdRef.current).then(() => setStatus("canceled"));
      }
    };
    let disposed = false;
    let completed = false;
    const unsubscribe = adapter.subscribe((event) => {
      if (event.flowId !== flowIdRef.current || disposed) {
        return;
      }
      if (event.type === "callback_ready") {
        void adapter.consumeCallback(event.flowId).then(async (callback) => {
          if (disposed) return;
          completed = true;
          const expectedPrefix = "http://localhost:";
          const isExpected =
            callback?.redirectUrl.startsWith(expectedPrefix) === true &&
            callback.redirectUrl.includes(`${callbackPath}?`);
          setStatus(isExpected ? "completed" : "failed");
          await adapter.close(event.flowId);
        });
        return;
      }
      completed = true;
      setStatus(event.type);
    });

    void (async () => {
      if (
        !adapter.getAvailability().available ||
        (clcBrowserAuthScenario !== "receiver_only" &&
          !clcBrowserAuthAuthorizeUrl)
      ) {
        setStatus("unavailable");
        return;
      }
      try {
        const prepared = await adapter.prepare({ receiver });
        if (disposed) {
          await adapter.close(prepared.flowId);
          return;
        }
        flowIdRef.current = prepared.flowId;
        if (clcBrowserAuthScenario === "receiver_only") {
          setStatus("waiting");
          return;
        }
        setStatus("presenting");
        const authorizationURL = new URL(clcBrowserAuthAuthorizeUrl!);
        authorizationURL.searchParams.set("redirect_uri", prepared.redirectUri);
        await adapter.present({
          flowId: prepared.flowId,
          authorizationUrl: authorizationURL.toString(),
          presentation,
        });
        if (!disposed && !completed) {
          setStatus("waiting");
        }
      } catch {
        if (!disposed) {
          completed = true;
          setStatus("failed");
        }
      }
    })();

    return () => {
      disposed = true;
      unsubscribe();
      if (flowIdRef.current) {
        void adapter.close(flowIdRef.current);
      }
    };
  }, [
    callbackPath,
    clcBrowserAuthAuthorizeUrl,
    clcBrowserAuthScenario,
    receiver,
    waitingForStart,
  ]);

  return (
    <ThemeProvider theme={lightTheme}>
      <SafeAreaProvider>
        <View style={styles.root} testID="browser-auth-native-harness-ready">
          <Text style={styles.title}>Browser-auth native harness</Text>
          {waitingForStart ? (
            <Pressable
              testID="browser-auth-native-harness-start"
              accessibilityRole="button"
              onPress={() => setStarted(true)}
            >
              <Text>Start browser sign-in</Text>
            </Pressable>
          ) : null}
          <Text testID="browser-auth-native-harness-status">{status}</Text>
          <Pressable
            testID="browser-auth-native-harness-cancel"
            accessibilityRole="button"
            accessibilityLabel="Cancel browser authentication"
            onPress={() => cancelRef.current()}
          >
            <Text>Cancel</Text>
          </Pressable>
        </View>
      </SafeAreaProvider>
    </ThemeProvider>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
    alignItems: "center",
    justifyContent: "center",
    gap: 12,
    backgroundColor: "#FFFFFF",
  },
  title: {
    fontSize: 18,
    fontWeight: "700",
  },
});
