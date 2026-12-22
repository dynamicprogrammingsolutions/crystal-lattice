import React from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { StyleSheet } from 'react-native';
import { act, fireEvent, render, waitFor, within } from '@testing-library/react-native';
import type { ConnectionRecord, Transport } from '@crystal-lattice/frontend-sdk';

import ConnectionsScreen, {
  createConnectionsScreenStyles,
} from '../src/ConnectionsScreen';
import { MobileBridgeAuthManager } from '../src/bridgeAuth/mobileBridgeAuth';
import { PinnedActionsProvider } from '../src/PinnedActionsContext';
import { lightTheme } from '../src/theme';

const records: ConnectionRecord[] = [
  {
    id: 'closed',
    kind: 'manual',
    name: 'Closed server',
    host: '127.0.0.1',
    port: 8080,
    lastUsedAt: 1,
  },
  {
    id: 'active',
    kind: 'manual',
    name: 'Active server',
    host: '127.0.0.1',
    port: 8081,
    lastUsedAt: 2,
  },
];

function renderScreen(overrides: Record<string, unknown> = {}) {
  const props = {
    connections: records,
    activeConnectionId: 'active',
    transport: {
      request: jest.fn(async () => ({ data: { message: 'healthy' } })),
    } as unknown as Transport,
    onConnectionCardPress: jest.fn(),
    onOpenConnection: jest.fn(),
    onNewConnection: jest.fn(),
    onNewSession: jest.fn(),
    onOpenGlobalSettings: jest.fn(),
    onOpenServerSettings: jest.fn(),
    onDisconnect: jest.fn(),
    onDeleteConnection: jest.fn(),
    ...overrides,
  };
  return {
    props,
    screen: render(
      <PinnedActionsProvider>
        <ConnectionsScreen {...props} />
      </PinnedActionsProvider>,
    ),
  };
}

beforeEach(async () => {
  await AsyncStorage.clear();
});

test('renders compact cards with status and without legacy metadata', async () => {
  const { screen } = renderScreen();
  expect(screen.getByText('Connections')).toBeTruthy();
  expect(screen.queryByText('Connected to')).toBeNull();
  expect(screen.queryByText(/Last used:/)).toBeNull();
  expect(screen.getByTestId('connection-status-active').props.children).toBe('Open');
  expect(screen.getByTestId('connection-status-closed').props.children).toBe('Closed');
  await waitFor(() => expect(screen.getByLabelText('New connection')).toBeTruthy());
});

test('uses the parent tab gutter and aligns its title with card content', () => {
  const styles = createConnectionsScreenStyles(lightTheme);
  const container = StyleSheet.flatten(styles.container);
  const title = StyleSheet.flatten(styles.title);
  const item = StyleSheet.flatten(styles.item);

  expect((container as Record<string, unknown>).padding).toBeUndefined();
  expect(title.marginLeft).toBe(item.padding + item.borderWidth);
});

test('routes header and state-dependent card actions', async () => {
  const { screen, props } = renderScreen();
  await waitFor(() => expect(screen.getByLabelText('New connection')).toBeTruthy());
  fireEvent.press(screen.getByLabelText('New connection'));
  fireEvent.press(screen.getByLabelText('Settings'));
  fireEvent.press(screen.getByLabelText('Open'));
  fireEvent.press(screen.getByLabelText('Disconnect'));
  fireEvent.press(screen.getByLabelText('Health check'));

  expect(props.onNewConnection).toHaveBeenCalled();
  expect(screen.queryByTestId('connections-global-settings')).toBeNull();
  expect(screen.queryByTestId('connections-actions-menu')).toBeNull();
  expect(props.onOpenServerSettings).toHaveBeenCalled();
  expect(props.onOpenConnection).toHaveBeenCalledWith(records[0]);
  expect(props.onConnectionCardPress).not.toHaveBeenCalled();
  expect(props.onDisconnect).toHaveBeenCalled();
  await waitFor(() => expect(screen.getByText(/OK:.*healthy/s)).toBeTruthy());
});

test('offers New session on both open and closed connection cards', async () => {
  const { screen, props } = renderScreen();
  await screen.findByLabelText('New connection');
  fireEvent.press(screen.getByTestId('connection-new-session-active'));
  fireEvent.press(screen.getByTestId('connection-new-session-closed'));
  expect(props.onNewSession).toHaveBeenNthCalledWith(1, records[1]);
  expect(props.onNewSession).toHaveBeenNthCalledWith(2, records[0]);
  expect(props.onConnectionCardPress).not.toHaveBeenCalled();
});

test('uses a constrained two-line menu title with a compact close icon', async () => {
  const { screen } = renderScreen();
  await waitFor(() =>
    expect(screen.getByTestId('connection-actions-menu-active')).toBeTruthy(),
  );

  fireEvent.press(screen.getByTestId('connection-actions-menu-active'));

  const title = screen.getByTestId('actions-menu-title');
  expect(title.props.numberOfLines).toBe(2);
  expect(title.props.ellipsizeMode).toBe('tail');
  expect(StyleSheet.flatten(title.props.style)).toMatchObject({
    flex: 1,
    flexShrink: 1,
    minWidth: 0,
  });
  expect(screen.getByTestId('actions-menu-close')).toBeTruthy();
  expect(screen.queryByText('Close')).toBeNull();
});

test('routes both open and closed card presses independently from action icons', async () => {
  const { screen, props } = renderScreen();
  await screen.findByTestId('connection-new-session-active');

  fireEvent.press(screen.getByTestId('connection-card-active'));
  fireEvent.press(screen.getByTestId('connection-card-closed'));

  expect(props.onConnectionCardPress).toHaveBeenNthCalledWith(1, records[1]);
  expect(props.onConnectionCardPress).toHaveBeenNthCalledWith(2, records[0]);
  expect(props.onOpenConnection).not.toHaveBeenCalled();
});

test.each([0, 1, 3])('shows all %i cards without a collapse control', async (count) => {
  const connections = Array.from({ length: count }, (_, index) => ({
    ...records[0], id: `server-${index}`, lastUsedAt: index,
  }));
  const { screen } = renderScreen({ connections });
  await waitFor(() => expect(screen.getByLabelText('New connection')).toBeTruthy());
  expect(screen.queryByTestId('home-connections-toggle')).toBeNull();
  for (const record of connections) expect(screen.getByTestId(`connection-card-${record.id}`)).toBeTruthy();
});

test('defaults to three recent cards and expands/collapses through the footer', async () => {
  const connections = Array.from({ length: 5 }, (_, index) => ({
    ...records[0], id: `server-${index}`, lastUsedAt: index,
  }));
  const onCollapse = jest.fn();
  const { screen } = renderScreen({ connections, onCollapse });
  await waitFor(() => expect(screen.getByLabelText('New connection')).toBeTruthy());
  for (const index of [4, 3, 2]) expect(screen.getByTestId(`connection-card-server-${index}`)).toBeTruthy();
  expect(screen.queryByTestId('connection-card-server-1')).toBeNull();
  expect(screen.getByLabelText('Show all 5 connections').props.accessibilityState.expanded).toBe(false);
  fireEvent.press(screen.getByTestId('home-connections-toggle'));
  expect(screen.getByTestId('connection-card-server-0')).toBeTruthy();
  expect(screen.getByLabelText('Show fewer').props.accessibilityState.expanded).toBe(true);
  fireEvent.press(screen.getByTestId('home-connections-toggle'));
  expect(screen.queryByTestId('connection-card-server-0')).toBeNull();
  expect(onCollapse).toHaveBeenCalledTimes(1);
});

const workBridge = {
  kind: 'bridge', id: 'work', name: 'Work', lastUsedAt: 4,
  bridgeUrl: 'https://work.example', serverId: 'work-server', serverName: 'Work',
  pairingToken: null, authenticationProfileId: 'https://login.example/|public',
} as const;

function bridgeCards() {
  return {
    connections: [workBridge, records[0], records[1]],
    onBridgeLogin: jest.fn(async (_url: string) => {}),
    bridgeAuthManager: { bridgeProfile: jest.fn().mockResolvedValue({issuer: 'https://login.example/'}) },
  };
}

test('both card actions are real pins and direct and menu actions keep the selected target', async () => {
  const cards = bridgeCards();
  const { screen, props } = renderScreen(cards);
  const bar = within(screen.getByTestId('connection-card-work')).getByTestId('actions-menu-pinned-viewport');
  const login = await within(bar).findByLabelText('Log in to bridge https://work.example');
  await act(async () => fireEvent.press(login));
  expect(cards.onBridgeLogin).toHaveBeenCalledWith(workBridge.bridgeUrl);
  fireEvent.press(within(bar).getByLabelText('New session on Work'));
  expect(props.onNewSession).toHaveBeenCalledWith(workBridge);
  fireEvent.press(screen.getByTestId('connection-actions-menu-active'));
  expect(screen.queryByTestId('actions-menu-action-bridgeLogin')).toBeNull();
  fireEvent.press(screen.getByLabelText('Unpin Health check'));
  fireEvent.press(screen.getByTestId('actions-menu-close'));
  expect(screen.getByTestId('connection-bridge-login-work')).toBeTruthy();
  fireEvent.press(screen.getByTestId('connection-actions-menu-work'));
  fireEvent.press(screen.getByLabelText('Unpin Log in'));
  fireEvent.press(screen.getByLabelText('Unpin New session'));
  fireEvent.press(screen.getByTestId('actions-menu-close'));
  expect(screen.queryByTestId('connection-bridge-login-work')).toBeNull();
  expect(screen.queryByTestId('connection-new-session-work')).toBeNull();
  expect(screen.queryByTestId('connection-new-session-active')).toBeNull();
  expect(props.onConnectionCardPress).not.toHaveBeenCalled();
  expect(props.onOpenConnection).not.toHaveBeenCalled();
  screen.unmount();
  const {screen: reopened, props: next} = renderScreen(cards);
  await reopened.findByTestId('connection-disconnect');
  expect(reopened.queryByTestId('connection-bridge-login-work')).toBeNull();
  expect(reopened.queryByTestId('connection-new-session-closed')).toBeNull();
  fireEvent.press(reopened.getByTestId('connection-actions-menu-work'));
  await act(async () => fireEvent.press(reopened.getByTestId('actions-menu-action-bridgeLogin')));
  expect(cards.onBridgeLogin).toHaveBeenNthCalledWith(2, workBridge.bridgeUrl);
  fireEvent.press(reopened.getByTestId('connection-actions-menu-closed'));
  fireEvent.press(reopened.getByTestId('actions-menu-action-newSession'));
  expect(next.onNewSession).toHaveBeenCalledWith(records[0]);
  expect(next.onConnectionCardPress).not.toHaveBeenCalled();
  expect(next.onOpenConnection).not.toHaveBeenCalled();
  fireEvent.press(reopened.getByTestId('connection-actions-menu-work'));
  fireEvent.press(reopened.getByLabelText('Pin Log in'));
  fireEvent.press(reopened.getByLabelText('Pin New session'));
  fireEvent.press(reopened.getByTestId('actions-menu-close'));
  expect(reopened.getByTestId('connection-bridge-login-work')).toBeTruthy();
  expect(reopened.getByTestId('connection-new-session-closed')).toBeTruthy();
});

test.each(['[]', '["open"]'])('preserves a stored card layout %s when login becomes available', async layout => {
  await AsyncStorage.setItem('clc_pinned_connection_card_actions_v1', layout);
  const cards = bridgeCards();
  const {screen} = renderScreen({ ...cards, connections: [{...workBridge, authenticationProfileId: undefined}] });
  fireEvent.press(screen.getByTestId('connection-actions-menu-work'));
  await screen.findByTestId('actions-menu-action-bridgeLogin');
  expect(screen.getByLabelText('Pin Log in')).toBeTruthy();
  expect(screen.getByLabelText('Pin New session')).toBeTruthy();
  fireEvent.press(screen.getByTestId('actions-menu-close'));
  expect(screen.queryByTestId('connection-bridge-login-work')).toBeNull();
  expect(screen.queryByTestId('connection-new-session-work')).toBeNull();
  expect(Boolean(screen.queryByTestId('connection-open'))).toBe(layout !== '[]');
  expect(await AsyncStorage.getItem('clc_pinned_connection_card_actions_v1')).toBe(layout);
});

test.each(['local_open', 'static_server_token'])('a %s bridge has no login pin or menu item', async mode => {
  const fetchImpl = jest.fn(async (url: string | URL | Request) => new Response(JSON.stringify(
    String(url).endsWith('/bridge/v1/capabilities')
      ? {protocol_version: 1, authentication: {version: 1, path: '/bridge/v1/authentication'}}
      : {version: 1, authentication: {mode}, pairing: {mode: 'required'}},
  ), {headers: {'content-type': 'application/json'}}));
  const {screen} = renderScreen({
    connections: [{...workBridge, authenticationProfileId: mode}],
    bridgeAuthManager: new MobileBridgeAuthManager({ fetchImpl: fetchImpl as typeof fetch }),
    onBridgeLogin: jest.fn(),
  });
  await waitFor(() => expect(fetchImpl).toHaveBeenCalledTimes(2));
  expect(screen.queryByTestId('connection-bridge-login-work')).toBeNull();
  fireEvent.press(screen.getByTestId('connection-actions-menu-work'));
  expect(screen.queryByTestId('actions-menu-action-bridgeLogin')).toBeNull();
  expect(screen.queryByTestId('actions-menu-pin-bridgeLogin')).toBeNull();
  expect(screen.getByTestId('actions-menu-action-newSession')).toBeEnabled();
});
