import React from 'react';
import { fireEvent, screen, waitFor } from '@testing-library/react-native';
import { AppState } from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import type {
  AgentBackend,
  SessionBrowserAuthNativeAdapter,
  SessionBrowserAuthNativeEvent,
} from '@crystal-lattice/frontend-sdk';
import { ChatWorkspaceProvider } from '@crystal-lattice/frontend-sdk-react';

jest.mock('@crystal-lattice/frontend-rn-components', () => {
  const actual = jest.requireActual('@crystal-lattice/frontend-rn-components');
  const ReactModule = require('react');
  const { Text, TouchableOpacity, View } = require('react-native');
  return {
    ...actual,
    SessionActionsBar: ({ extraActions, onAction, isActionDisabled }: any) =>
      ReactModule.createElement(
        View,
        null,
        (extraActions ?? []).map((action: any) =>
          ReactModule.createElement(
            TouchableOpacity,
            {
              key: action.key,
              testID: `fixture-session-action-${action.key}`,
              disabled: isActionDisabled?.(action.key) ?? false,
              onPress: () => onAction(action.key),
            },
            ReactModule.createElement(Text, null, action.label)
          )
        )
      ),
  };
});

import { ApplicationPluginsProvider } from '../src/ApplicationPluginsContext';
import { SessionBrowserAuthProvider } from '../src/browserAuth/SessionBrowserAuthContext';
import GlobalDisplayLayer from '../src/components/GlobalDisplayLayer';
import { PinnedActionsProvider } from '../src/PinnedActionsContext';
import SessionChatScreen from '../src/SessionChatScreen';
import { renderWithMobileProviders } from '../src/testUtils/renderWithMobileProviders';

const session = {
  session_id: 'session-1',
  modified: 1,
  preview: '',
  metadata: {},
};

function sessionWithBrowserNotification() {
  return {
    ...session,
    metadata: {
      notifications: {
        items: [
          {
            id: 'notification-1',
            key: 'chatgpt-auth:authentication-required',
            kind: 'notification' as const,
            status: 'pending' as const,
            revision: 1,
            severity: 'warning' as const,
            title: 'Authentication required',
            body: 'Sign in to continue.',
            created_at: '2026-01-01T00:00:00Z',
            updated_at: '2026-01-01T00:00:00Z',
            source: { plugin: 'chatgpt_auth' },
            display: {
              format: 'text' as const,
              title: 'Authentication required',
              body: 'Sign in to continue.',
              presentation: 'inline' as const,
              actions: [
                {
                  kind: 'invoke_ui_element' as const,
                  id: 'continue-browser-login',
                  label: 'Continue browser sign-in',
                  plugin: 'chatgpt_auth',
                  element_id: 'chatgpt_auth_browser_login',
                  ui_type: 'session_browser_auth',
                },
              ],
            },
            model_visibility: 'hidden' as const,
          },
        ],
      },
    },
  };
}

const browserElement = {
  ui_type: 'session_browser_auth',
  plugin: 'chatgpt_auth',
  id: 'chatgpt_auth_browser_login',
  label: 'Sign in with ChatGPT in browser',
  icon: 'log-in',
  order: 4,
  start: {
    action_id: 'login_start',
    fixed_params: { method: 'browser' },
    result_condition: {
      path: 'auth_status.method',
      eq: 'browser',
    },
  },
  authorization_url_path: 'auth_status.verification_url',
  foreground: {
    attempt_id_path: 'auth_status.login_id',
    state_path: 'auth_status.state',
    expires_at_path: 'auth_status.expires_at',
    pending_states: ['pending'],
    success_states: ['authenticated'],
    failure_states: ['failed'],
    cancelled_states: ['canceled'],
    expired_states: ['expired'],
    poll_interval_seconds: 60,
    status: {
      action_id: 'check_status',
      attempt_param: 'login_id',
    },
    cancel: {
      action_id: 'cancel_login',
      attempt_param: 'login_id',
    },
  },
  callback: {
    plugin: 'chatgpt_auth',
    element_id: 'chatgpt_browser_oauth_callback',
  },
  loopback_receiver: {
    owner: 'ui',
    bind_host: '127.0.0.1',
    advertised_host: 'localhost',
    ports: [1455, 1457],
    path: '/auth/callback',
    bind_before_start: true,
    redirect_uri_param: 'redirect_uri',
    one_shot: true,
  },
  presentation: {
    ios: {
      kind: 'as_web_authentication_session',
      prefers_ephemeral: false,
    },
    android: {
      kind: 'custom_tabs',
    },
  },
};

const callbackElement = {
  ui_type: 'session_action_callback',
  plugin: 'chatgpt_auth',
  id: 'chatgpt_browser_oauth_callback',
  label: 'Complete browser login',
  action_id: 'complete_browser_login',
  param_map: {
    redirect_url: '$callback.redirect_url',
  },
};

const deviceElement = {
  ui_type: 'session_action',
  plugin: 'chatgpt_auth',
  id: 'chatgpt_auth_login_start',
  label: 'Sign in with ChatGPT using device code',
  action_id: 'login_start',
  fixed_params: {
    method: 'device-code',
  },
  dialog: {
    kind: 'none',
  },
  order: 5,
};

function result(method: 'browser' | 'device-code', state = 'pending') {
  return {
    status: 'ok' as const,
    plugin: 'chatgpt_auth',
    action_id: 'login_start',
    result: {
      auth_status: {
        method,
        state,
        login_id: 'login-1',
        expires_at: new Date(Date.now() + 60_000).toISOString(),
        verification_url:
          method === 'browser'
            ? 'https://auth.example/authorize?state=authorization-secret'
            : 'https://auth.example/device',
        user_code: method === 'device-code' ? 'ABCD-EFGH' : undefined,
      },
    },
  };
}

function makeBackend(
  applicationUiSchema: object[] = [
    browserElement,
    callbackElement,
    deviceElement,
  ],
  sessionSummary: typeof session = session,
  callOrder: string[] = [],
) {
  const executeSessionAction = jest.fn(async (params: any) => {
    if (params.actionId === 'login_start') {
      callOrder.push('start');
      return result(params.inputs.method);
    }
    if (params.actionId === 'check_status') {
      return result('browser');
    }
    if (params.actionId === 'cancel_login') {
      return result('browser', 'canceled');
    }
    throw new Error('unexpected action');
  });
  const executeSessionActionCallback = jest.fn(async () =>
    result('browser', 'authenticated')
  );
  const backend = {
    kind: 'fixture',
    getCapabilities: () => ({
      applicationActions: true,
      sessionUiSchema: true,
    }),
    listSessions: async () => [sessionSummary],
    listAgents: async () => ['default'],
    getSessionAgent: async () => 'default',
    listMessages: async () => ({
      messages: [],
      cursorEventId: '0',
      activeRequestId: null,
    }),
    getSessionSummary: async () => sessionSummary,
    getSelectedSessionSnapshot: async () => null,
    listSessionSnapshots: async () => [],
    listSessionPlugins: async () => [],
    getSessionUiSchema: async () => [],
    getSessionApplicationUiSchema: async () => applicationUiSchema,
    getSessionOverrides: async () => ({}),
    getSessionConfigSchema: async () => [],
    getSessionBaseConfig: async () => ({}),
    getSessionEffectiveConfig: async () => ({}),
    listApplicationActions: async () => [
      { plugin: 'chatgpt_auth', id: 'login_start', inputs: {} },
      { plugin: 'chatgpt_auth', id: 'check_status', inputs: {} },
      { plugin: 'chatgpt_auth', id: 'cancel_login', inputs: {} },
      { plugin: 'chatgpt_auth', id: 'complete_browser_login', inputs: {} },
    ],
    listApplicationUiSchema: async () => [],
    getLatestEventId: async () => '0',
    listEvents: async () => ({
      events: [],
      latestEventId: '0',
      cursorExpired: false,
    }),
    executeSessionAction,
    executeSessionActionCallback,
  } as unknown as AgentBackend;
  return {
    backend,
    executeSessionAction,
    executeSessionActionCallback,
  };
}

class FakeNativeAdapter implements SessionBrowserAuthNativeAdapter {
  listener: ((event: SessionBrowserAuthNativeEvent) => void) | null = null;
  presentedUrl: string | null = null;
  callbackUrl =
    'http://localhost:1455/auth/callback?code=callback-secret&state=state-secret';

  constructor(private readonly callOrder: string[] = []) {}

  getAvailability() {
    return { available: true };
  }

  async prepare() {
    this.callOrder.push('prepare');
    return {
      flowId: 'flow-1',
      redirectUri: 'http://localhost:1455/auth/callback',
    };
  }

  async present(options: { authorizationUrl: string }) {
    this.presentedUrl = options.authorizationUrl;
  }

  async consumeCallback() {
    return { redirectUrl: this.callbackUrl };
  }

  async close() {}

  subscribe(listener: (event: SessionBrowserAuthNativeEvent) => void) {
    this.listener = listener;
    return () => {
      this.listener = null;
    };
  }

  emitCallback() {
    this.listener?.({ type: 'callback_ready', flowId: 'flow-1' });
  }
}

function renderChat(
  backend: AgentBackend,
  nativeAdapter?: SessionBrowserAuthNativeAdapter,
  connectionId = 'fixture',
  sessionSummary: typeof session = session,
) {
  return renderWithMobileProviders(
    <GlobalDisplayLayer backend={backend} connectionId={connectionId}>
      <PinnedActionsProvider>
        <ChatWorkspaceProvider>
          <SessionBrowserAuthProvider
            connections={[
              {
                id: connectionId,
                kind: 'manual',
                name: 'Fixture',
                host: '127.0.0.1',
                port: 9000,
                lastUsedAt: 1,
              } as any,
            ]}
            activeConnectionId={connectionId}
            backend={backend}
            nativeAdapter={nativeAdapter}
          >
            <ApplicationPluginsProvider
              backend={backend}
              connectionId={connectionId}
            >
              <SessionChatScreen
                backend={backend}
                connectionId={connectionId}
                isActive
                sessionId={session.session_id}
                sessionSummary={sessionSummary}
                cachedMessages={[]}
                lastLoadedAt={null}
                cachedEventsCursorId={null}
                cachedActiveRequestId={null}
                onUpdateCache={jest.fn()}
                onBack={jest.fn()}
                initialComposeText=""
                initialScrollAnchor={null}
                initialRangeStartText="-50"
                initialRangeEndText=""
                onSaveComposeText={jest.fn()}
                onSaveScrollAnchor={jest.fn()}
                onSaveHistoryRange={jest.fn()}
                debugTimeline={[]}
                onAppendDebugTimelineEntry={jest.fn()}
              />
            </ApplicationPluginsProvider>
          </SessionBrowserAuthProvider>
        </ChatWorkspaceProvider>
      </PinnedActionsProvider>
    </GlobalDisplayLayer>
  );
}

describe('mobile session browser-auth UI', () => {
  beforeEach(async () => {
    AppState.currentState = 'active';
    await AsyncStorage.clear();
  });

  it('shows browser and device code as separate actions while native support is unavailable', async () => {
    const fixture = makeBackend();
    renderChat(fixture.backend);

    const browser = await screen.findByTestId(
      'fixture-session-action-session_browser_auth:chatgpt_auth_browser_login'
    );
    const device = screen.getByTestId(
      'fixture-session-action-chatgpt_auth_login_start'
    );
    expect(
      browser.props.accessibilityState?.disabled ?? browser.props.disabled
    ).toBe(true);
    expect(device.props.disabled).not.toBe(true);

    fireEvent.press(device);
    await waitFor(() => {
      expect(fixture.executeSessionAction).toHaveBeenCalledWith(
        expect.objectContaining({
          sessionId: 'session-1',
          actionId: 'login_start',
          inputs: { method: 'device-code' },
        })
      );
    });
  });

  it('runs browser auth through the abstract adapter and renders no callback secrets', async () => {
    const fixture = makeBackend();
    const native = new FakeNativeAdapter();
    renderChat(fixture.backend, native);

    fireEvent.press(
      await screen.findByTestId(
        'fixture-session-action-session_browser_auth:chatgpt_auth_browser_login'
      )
    );
    await waitFor(() => {
      expect(
        screen.getByTestId('session-browser-auth-status-message')
      ).toHaveTextContent('Complete sign-in in the system browser.');
    });
    expect(native.presentedUrl).toContain('authorization-secret');
    expect(fixture.executeSessionAction).toHaveBeenCalledWith(
      expect.objectContaining({
        sessionId: 'session-1',
        pluginId: 'chatgpt_auth',
        actionId: 'login_start',
        inputs: {
          method: 'browser',
          redirect_uri: 'http://localhost:1455/auth/callback',
        },
      })
    );

    native.emitCallback();
    await waitFor(() => {
      expect(
        screen.getByTestId('session-browser-auth-status-message')
      ).toHaveTextContent('Browser login completed.');
    });
    expect(fixture.executeSessionActionCallback).toHaveBeenCalledWith({
      sessionId: 'session-1',
      pluginId: 'chatgpt_auth',
      callbackElementId: 'chatgpt_browser_oauth_callback',
      redirectUrl: native.callbackUrl,
    });
    expect(screen.queryByText(/callback-secret/)).toBeNull();
    expect(screen.queryByText(/state-secret/)).toBeNull();
    expect(screen.queryByText(/authorization-secret/)).toBeNull();
    const persisted = JSON.stringify(
      await AsyncStorage.multiGet(await AsyncStorage.getAllKeys())
    );
    expect(persisted).not.toContain('callback-secret');
    expect(persisted).not.toContain('state-secret');
    expect(persisted).not.toContain('authorization-secret');
  });

  it('invokes a notification UI-element follow-up through bind-before-start', async () => {
    const callOrder: string[] = [];
    const notificationSession = sessionWithBrowserNotification();
    const fixture = makeBackend(
      [browserElement, callbackElement, deviceElement],
      notificationSession,
      callOrder,
    );
    const native = new FakeNativeAdapter(callOrder);
    renderChat(fixture.backend, native, 'fixture', notificationSession);

    fireEvent.press(
      await screen.findByTestId(
        'action-display-action-continue-browser-login',
      ),
    );

    await waitFor(() => {
      expect(callOrder.slice(0, 2)).toEqual(['prepare', 'start']);
    });
    expect(fixture.executeSessionAction).toHaveBeenCalledWith(
      expect.objectContaining({
        actionId: 'login_start',
        inputs: {
          method: 'browser',
          redirect_uri: 'http://localhost:1455/auth/callback',
        },
      }),
    );
  });

  it('does not expose browser login without a backend session_browser_auth element', async () => {
    const fixture = makeBackend([callbackElement, deviceElement]);
    renderChat(
      fixture.backend,
      new FakeNativeAdapter(),
      'fixture-without-browser'
    );

    await screen.findByTestId(
      'fixture-session-action-chatgpt_auth_login_start'
    );
    expect(
      screen.queryByTestId(
        'fixture-session-action-session_browser_auth:chatgpt_auth_browser_login'
      )
    ).toBeNull();
  });
});
