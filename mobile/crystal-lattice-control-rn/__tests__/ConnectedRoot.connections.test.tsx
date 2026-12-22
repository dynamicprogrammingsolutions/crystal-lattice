import React from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { StyleSheet } from 'react-native';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { act, fireEvent, render, waitFor, within } from '@testing-library/react-native';
import type { ConnectionRecord, Transport } from '@crystal-lattice/frontend-sdk';

import ConnectedRoot from '../src/ConnectedRoot';
import { PinnedActionsProvider } from '../src/PinnedActionsContext';
import { ThemeProvider, lightTheme } from '../src/theme';
import { HomeWorkspaceProvider } from '../src/HomeWorkspaceContext';
import type { SessionsCache } from '../App';

const records: ConnectionRecord[] = [
  {
    id: 'active',
    kind: 'manual',
    name: 'Active server',
    host: '127.0.0.1',
    port: 8080,
    lastUsedAt: 2,
  },
  {
    id: 'closed',
    kind: 'manual',
    name: 'Closed server',
    host: '127.0.0.1',
    port: 8081,
    lastUsedAt: 1,
  },
];

const transport = {
  request: jest.fn(),
} as unknown as Transport;

function renderRoot(
  onSelectConnectionRecord = jest.fn(),
  sessionsCache: SessionsCache = {
    active: {
      connectionId: 'active',
      sessions: [],
      lastLoadedAt: 1,
    },
  },
  overrides: Partial<React.ComponentProps<typeof ConnectedRoot>> = {},
) {
  const screen = render(
    <SafeAreaProvider>
      <ThemeProvider theme={lightTheme}>
        <PinnedActionsProvider>
        <HomeWorkspaceProvider>
          <ConnectedRoot
            backend={null}
            transport={transport}
            onDisconnect={() => {}}
            connections={records}
            connectionsLoading={false}
            onSelectConnectionRecord={onSelectConnectionRecord}
            onNewConnectionRequested={() => {}}
            renderConnectionWizard={() => null}
            onCloseConnectionWizard={() => {}}
            onDeleteConnectionRecord={() => {}}
            activeConnectionId="active"
            sessionsCache={sessionsCache}
            onUpdateSessionsCache={() => {}}
            messagesCache={{}}
            onUpdateMessagesCache={() => {}}
            onSaveMessagesComposeText={() => {}}
            onSaveMessagesScrollAnchor={() => {}}
            onSaveMessagesHistoryRange={() => {}}
            debugTimeline={[]}
            onAppendDebugTimelineEntry={() => {}}
            {...overrides}
          />
        </HomeWorkspaceProvider>
        </PinnedActionsProvider>
      </ThemeProvider>
    </SafeAreaProvider>,
  );
  return { screen, onSelectConnectionRecord };
}

function isHidden(style: unknown): boolean {
  return (StyleSheet.flatten(style) as { display?: string } | undefined)?.display === 'none';
}

beforeEach(async () => {
  await AsyncStorage.clear();
});

test('an open card navigates to Sessions without reconnecting', async () => {
  const { screen, onSelectConnectionRecord } = renderRoot();

  expect(screen.queryByTestId('connections-tab')).toBeNull();
  await screen.findByTestId('connection-card-active');
  fireEvent.press(screen.getByTestId('connection-card-active'));

  expect(isHidden(screen.getByTestId('sessions-tab-content').props.style)).toBe(false);
  expect(screen.getByTestId('sessions-screen-title').props.children).toBe(
    'Active server',
  );
  expect(onSelectConnectionRecord).not.toHaveBeenCalled();
});

test('a closed card navigates before its connection attempt resolves', async () => {
  const neverResolves = jest.fn(() => new Promise<void>(() => {}));
  const { screen } = renderRoot(neverResolves);
  await screen.findByTestId('connection-card-closed');

  fireEvent.press(screen.getByTestId('connection-card-closed'));

  expect(isHidden(screen.getByTestId('sessions-tab-content').props.style)).toBe(false);
  expect(neverResolves).toHaveBeenCalledWith(records[1]);
});

test('the Open action starts the connection and remains on Home', async () => {
  const openConnection = jest.fn();
  const { screen } = renderRoot(openConnection);
  await waitFor(() => expect(screen.getByLabelText('Open')).toBeTruthy());

  fireEvent.press(screen.getByLabelText('Open'));

  expect(openConnection).toHaveBeenCalledWith(records[1]);
  expect(isHidden(screen.getByTestId('home-tab-content').props.style)).toBe(false);
});

test('a Home session waits for its closed connection before navigating to Messages', async () => {
  let resolveOpen!: (value: boolean) => void;
  const openPromise = new Promise<boolean>((resolve) => {
    resolveOpen = resolve;
  });
  const openConnection = jest.fn(() => openPromise);
  const { screen } = renderRoot(openConnection, {
    closed: {
      connectionId: 'closed',
      sessions: [
        {
          session_id: 'home-session',
          modified: Date.now() / 1000,
          preview: 'Home session',
        },
      ],
      lastLoadedAt: Date.now(),
    },
  });
  await waitFor(() =>
    expect(screen.getByTestId('home-recent-open-closed-home-session')).toBeTruthy(),
  );

  fireEvent.press(screen.getByTestId('home-recent-open-closed-home-session'));

  expect(openConnection).toHaveBeenCalledWith(records[1]);
  expect(screen.queryByTestId('messages-tab-content')).toBeNull();

  resolveOpen(true);
  await waitFor(() =>
    expect(isHidden(screen.getByTestId('messages-tab-content').props.style)).toBe(false),
  );
});

test('a card plus waits for connection opening before showing the agent picker', async () => {
  let resolveOpen!: (value: boolean) => void;
  const openConnection = jest.fn(() => new Promise<boolean>((resolve) => {
    resolveOpen = resolve;
  }));
  const { screen } = renderRoot(openConnection);
  await screen.findByTestId('connection-new-session-closed');
  fireEvent.press(screen.getByTestId('connection-new-session-closed'));
  expect(openConnection).toHaveBeenCalledWith(records[1]);
  expect(isHidden(screen.getByTestId('home-tab-content').props.style)).toBe(false);
  resolveOpen(true);
  await screen.findByText('No agents are available from the server.');
  expect(isHidden(screen.getByTestId('sessions-tab-content').props.style)).toBe(false);
});

test('a failed connection does not show the New session picker', async () => {
  const openConnection = jest.fn(async () => false);
  const { screen } = renderRoot(openConnection);
  await screen.findByTestId('connection-new-session-closed');
  fireEvent.press(screen.getByTestId('connection-new-session-closed'));
  await waitFor(() => expect(openConnection).toHaveBeenCalledWith(records[1]));
  expect(isHidden(screen.getByTestId('home-tab-content').props.style)).toBe(false);
  expect(screen.queryByText('Choose an agent to start a new session.')).toBeNull();
});

const bridge = {
  id: 'active', kind: 'bridge', name: 'Work server', lastUsedAt: 3,
  bridgeUrl: 'https://work.example', pairingToken: null,
  serverId: 'work', serverName: 'Work server',
  authenticationProfileId: 'https://auth.work.example/|public',
} as const;

function bridgeProps() {
  return {
    connections: [bridge, records[1]],
    bridgeAuthManager: {
      bridgeProfile: jest.fn().mockResolvedValue({issuer: 'https://auth.work.example/'}),
    } as unknown as React.ComponentProps<typeof ConnectedRoot>['bridgeAuthManager'],
    transport: null,
    onBridgeLoginRequested: jest.fn(async (_url: string) => {}),
  };
}

test('disconnected Sessions uses its real bar for login, independently of Home, even without a cache', async () => {
  const props = bridgeProps();
  const { screen } = renderRoot(undefined, {}, props);
  await screen.findByTestId('connection-bridge-login-active');
  fireEvent.press(screen.getByTestId('sessions-tab'));
  const bar = within(screen.getByTestId('sessions-screen-header')).getByTestId('actions-menu-pinned-viewport');
  const login = await within(bar).findByTestId('sessions-bridge-login');
  expect(login).toBeEnabled();
  expect(within(bar).getByTestId('sessions-header-action-new-session')).toBeDisabled();
  await act(async () => fireEvent.press(login));
  expect(props.onBridgeLoginRequested).toHaveBeenCalledWith(bridge.bridgeUrl);
  fireEvent.press(screen.getByTestId('sessions-actions-menu'));
  fireEvent.press(screen.getByLabelText('Unpin Log in'));
  fireEvent.press(screen.getByTestId('actions-menu-close'));
  expect(screen.queryByTestId('sessions-bridge-login')).toBeNull();
  fireEvent.press(screen.getByTestId('home-tab'));
  expect(screen.getByTestId('connection-bridge-login-active')).toBeTruthy();
  screen.unmount();

  const { screen: reopened } = renderRoot(undefined, {}, props);
  fireEvent.press(reopened.getByTestId('sessions-tab'));
  await reopened.findByTestId('sessions-header-action-new-session');
  expect(reopened.queryByTestId('sessions-bridge-login')).toBeNull();
  fireEvent.press(reopened.getByTestId('sessions-actions-menu'));
  expect(reopened.getByTestId('actions-menu-action-newSession')).toBeDisabled();
  await act(async () => fireEvent.press(reopened.getByTestId('actions-menu-action-bridgeLogin')));
  expect(props.onBridgeLoginRequested).toHaveBeenNthCalledWith(2, bridge.bridgeUrl);
  fireEvent.press(reopened.getByTestId('sessions-actions-menu'));
  fireEvent.press(reopened.getByLabelText('Pin Log in'));
  fireEvent.press(reopened.getByTestId('actions-menu-close'));
  expect(reopened.getByTestId('sessions-bridge-login')).toBeEnabled();
});

test('Sessions respects empty pins for a cached connection, including late login discovery', async () => {
  await AsyncStorage.setItem('clc_pinned_sessions_header_actions_v1:active', '[]');
  const props = bridgeProps();
  const { screen } = renderRoot(undefined, undefined, {
    ...props, connections: [{ ...bridge, authenticationProfileId: undefined }],
  });
  fireEvent.press(screen.getByTestId('sessions-tab'));
  fireEvent.press(screen.getByTestId('sessions-actions-menu'));
  await screen.findByTestId('actions-menu-action-bridgeLogin');
  expect(screen.getByLabelText('Pin New session')).toBeTruthy();
  expect(screen.getByLabelText('Pin Log in')).toBeTruthy();
  await act(async () => fireEvent.press(screen.getByTestId('actions-menu-action-bridgeLogin')));
  expect(props.onBridgeLoginRequested).toHaveBeenCalledWith(bridge.bridgeUrl);
  expect(screen.queryByTestId('sessions-bridge-login')).toBeNull();
  expect(screen.queryByTestId('sessions-header-action-new-session')).toBeNull();
});
