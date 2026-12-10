import React, { useEffect, useMemo, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';
import { ThemeProvider } from '@crystal-lattice/frontend-rn-components';

import { useDesktopTheme } from '../theme/useDesktopTheme';
import { createProductionSessionBrowserAuthNativeAdapter } from '../browserAuth/macOSSessionBrowserAuthNativeAdapter';

type HarnessState = 'preparing' | 'ready' | 'completed' | 'failed' | 'closed';

export function DesktopBrowserAuthNativeHarness(): React.JSX.Element {
  const theme = useDesktopTheme();
  const adapter = useMemo(
    () => createProductionSessionBrowserAuthNativeAdapter(),
    [],
  );
  const [state, setState] = useState<HarnessState>('preparing');
  const [port, setPort] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    let flowId: string | null = null;
    const unsubscribe = adapter.subscribe(event => {
      if (!active || event.flowId !== flowId) {
        return;
      }
      if (event.type !== 'callback_ready') {
        setState('failed');
        return;
      }
      void adapter
        .consumeCallback(event.flowId)
        .then(callback => {
          if (!active) return;
          setState(callback?.redirectUrl ? 'completed' : 'failed');
          return adapter.close(event.flowId);
        })
        .catch(() => {
          if (active) setState('failed');
        });
    });
    void adapter
      .prepare({
        receiver: {
          owner: 'ui',
          bind_host: '127.0.0.1',
          advertised_host: 'localhost',
          ports: [1455, 1457],
          path: '/auth/callback',
          bind_before_start: true,
          redirect_uri_param: 'redirect_uri',
          one_shot: true,
        },
      })
      .then(prepared => {
        if (!active) {
          return adapter.close(prepared.flowId);
        }
        flowId = prepared.flowId;
        const portMatch = /^http:\/\/localhost:(\d+)\//.exec(
          prepared.redirectUri,
        );
        const parsedPort = Number(portMatch?.[1]);
        if (!Number.isInteger(parsedPort)) {
          throw new Error('native_receiver_port_invalid');
        }
        setPort(parsedPort);
        setState('ready');
      })
      .catch(() => {
        if (active) setState('failed');
      });
    return () => {
      active = false;
      unsubscribe();
      if (flowId) {
        void adapter.close(flowId);
      }
    };
  }, [adapter]);

  return (
    <ThemeProvider theme={theme}>
      <View style={styles.root}>
        <Text
          accessible
          testID="desktop-browser-auth-native-state"
          accessibilityLabel={`Desktop browser auth native ${state}${
            port ? ` port ${port}` : ''
          }`}
        >
          {state}
        </Text>
        <Pressable
          accessibilityRole="button"
          accessibilityLabel={`Desktop browser auth native ${state}${
            port ? ` port ${port}` : ''
          }`}
          disabled={state !== 'ready'}
          onPress={() => setState('closed')}
        >
          <Text>Close receiver</Text>
        </Pressable>
      </View>
    </ThemeProvider>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
