import React, { useMemo, useState } from 'react';
import { Button, StyleSheet, Text, View } from 'react-native';

import { ThemeProvider } from '@crystal-lattice/frontend-rn-components';
import type {
  AgentBackend,
  ExecuteActionResponse,
  SessionBrowserAuthNativeAdapter,
  SessionSummary,
} from '@crystal-lattice/frontend-sdk';
import { ApplicationPluginsProvider } from '@crystal-lattice/frontend-sdk-react';

import { ChatPane } from '../chat/ChatPane';
import { useDesktopTheme } from '../theme/useDesktopTheme';
import MessageActionsBar from '../chat/MessageActionsBar';
import menuLabelActions from '../../../../test/fixture/action-menu-labels.json';
import { DesktopSessionBrowserAuthProvider } from '../browserAuth/DesktopSessionBrowserAuthContext';

const SESSION_ID = 'desktop-rich-session-ui';

function actionResponse(actionId: string): ExecuteActionResponse {
  return {
    status: 'ok',
    plugin: 'rich_session_ui',
    action_id: actionId,
    result: {
      mutations: {
        created_session_ids: [],
        updated_session_ids: [SESSION_ID],
        deleted_session_ids: [],
      },
      ui_effects: {
        reload_session_ids: [SESSION_ID],
      },
    },
  };
}

function browserAuthNotificationMetadata(): Record<string, unknown> {
  return {
    notifications: {
      items: [
        {
          id: 'browser-auth-notification',
          key: 'auth:required',
          kind: 'notification',
          status: 'pending',
          revision: 1,
          severity: 'warning',
          title: 'Authentication required',
          body: 'Sign in to continue.',
          created_at: '2026-01-01T00:00:00Z',
          updated_at: '2026-01-01T00:00:00Z',
          source: { plugin: 'auth' },
          display: {
            format: 'text',
            title: 'Authentication required',
            body: 'Sign in to continue.',
            presentation: 'inline',
            actions: [
              {
                kind: 'invoke_ui_element',
                id: 'continue-browser-login',
                label: 'Continue browser sign-in',
                plugin: 'auth',
                element_id: 'browser-login',
                ui_type: 'session_browser_auth',
              },
            ],
          },
          model_visibility: 'hidden',
        },
      ],
    },
  };
}

function createHarnessBackend(options: {
  onModelChange: (value: string) => void;
  onAction: (value: string) => void;
  onSummaryChange: (summary: SessionSummary) => void;
  activeRequestId: string | null;
  browserAuthEnabled: boolean;
  browserAuthNotification: boolean;
}): AgentBackend {
  let overrides: Record<string, unknown> = {};
  let summary: SessionSummary = {
    session_id: SESSION_ID,
    modified: 1,
    preview: 'Desktop rich UI harness',
    metadata: {
      enabled: false,
      status: 'todo',
      ...(options.browserAuthNotification
        ? browserAuthNotificationMetadata()
        : {}),
    },
  };

  return {
    kind: 'inProcess',
    getCapabilities: () => ({
      featureCompletions: false,
      sessionUiSchema: true,
      sessionConfigOverrides: true,
      sessionPlugins: false,
      applicationActions: true,
      applicationConfig: false,
    }),
    listAgents: async () => ['anthropic'],
    listSessions: async () => [summary],
    getSessionSummary: async () => summary,
    getSessionAgent: async () => 'anthropic',
    switchSessionAgent: async () => {},
    listMessages: async () => ({
      messages: [],
      cursorEventId: '0',
      activeRequestId: options.activeRequestId,
    }),
    getLatestEventId: async () => '0',
    listEvents: async () => ({
      events: [],
      latestEventId: '0',
      cursorExpired: false,
    }),
    getSessionUiSchema: async () => [
      {
        ui_type: 'config',
        plugin: 'anthropic',
        type: 'dropdown',
        key: 'model',
        label: 'Model',
        icon: 'cpu',
        options: [
          { value: 'claude-a', label: 'Claude A' },
          { value: 'claude-b', label: 'Claude B' },
        ],
        placeholder: 'Search models or enter a model ID',
        custom_value: {
          enabled: true,
          pattern: '^[^\\s]+$',
          option_label: "Use '{value}' as a custom model ID",
        },
        rich_ui: {
          kind: 'dropdown',
          label: 'Model',
          show_label: false,
          options: [
            { value: 'claude-a', label: 'Claude A' },
            { value: 'claude-b', label: 'Claude B' },
          ],
          placeholder: 'Search models or enter a model ID',
          custom_value: {
            enabled: true,
            pattern: '^[^\\s]+$',
            option_label: "Use '{value}' as a custom model ID",
          },
          placements: ['composer'],
          default_pinned: true,
        },
      },
      {
        ui_type: 'config',
        plugin: 'anthropic',
        type: 'select',
        key: 'reasoning_effort',
        label: 'Reasoning effort',
        icon: 'sliders',
        options: [
          { value: 'medium', label: 'Medium' },
          { value: 'high', label: 'High' },
        ],
        rich_ui: {
          kind: 'dropdown',
          label: 'Reasoning effort',
          show_label: false,
          show_icon: false,
          options: [
            { value: 'medium', label: 'Medium' },
            { value: 'high', label: 'High' },
          ],
          placements: ['composer'],
          default_pinned: true,
        },
      },
      {
        ui_type: 'config',
        plugin: 'claude_web_search_tool',
        type: 'checkbox',
        key: 'web_search_enabled',
        label: 'Enable web search',
        icon: 'globe',
        rich_ui: {
          kind: 'toggle',
          label: 'Web search',
          show_label: false,
          placements: ['composer'],
          default_pinned: true,
          options: [
            {
              value: false,
              label: 'Off',
              icon: 'globe',
              tone: 'primary',
            },
            {
              value: true,
              label: 'On',
              icon: 'globe',
              tone: 'success',
            },
          ],
        },
      },
      {
        ui_type: 'composer_attachment',
        plugin: 'rich_session_ui',
        key: 'harness-file',
        attachment_type: 'file',
        display_placement: 'below',
        label: 'Attach file',
        icon: 'paperclip',
      },
    ],
    getSessionApplicationUiSchema: async () => [
      {
        ui_type: 'session_action',
        plugin: 'rich_session_ui',
        id: 'toggle_feature',
        label: 'Toggle feature',
        icon: 'zap',
        action_id: 'toggle_feature',
        dialog: { kind: 'none' },
        rich_ui: {
          kind: 'toggle',
          value_path: 'metadata.enabled',
          missing_value: false,
          active_value: true,
          default_pinned: true,
          placements: ['session_header'],
          appearance: {
            active: { tone: 'success' },
            inactive: { tone: 'muted' },
          },
        },
      },
      {
        ui_type: 'session_action',
        plugin: 'rich_session_ui',
        id: 'set_status',
        label: 'Set status',
        icon: 'circle',
        action_id: 'set_status',
        param_map: { status: '$dialog.status' },
        dialog: {
          kind: 'form',
          inputs: [
            {
              name: 'status',
              type: 'select',
              options: [
                { value: 'todo', label: 'To do' },
                { value: 'done', label: 'Done' },
              ],
            },
          ],
        },
        rich_ui: {
          kind: 'list',
          value_path: 'metadata.status',
          missing_value: 'todo',
          input_name: 'status',
          default_pinned: true,
          placements: ['composer'],
          options: [
            { value: 'todo', label: 'To do', tone: 'muted' },
            { value: 'done', label: 'Done', tone: 'success' },
          ],
        },
      },
      ...(options.browserAuthEnabled
        ? [
            {
              ui_type: 'session_browser_auth',
              plugin: 'auth',
              id: 'browser-login',
              label: 'Sign in in browser',
              icon: 'log-in',
              order: 4,
              start: {
                action_id: 'start',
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
                  action_id: 'status',
                  attempt_param: 'login_id',
                },
                cancel: {
                  action_id: 'cancel',
                  attempt_param: 'login_id',
                },
              },
              callback: {
                plugin: 'auth',
                element_id: 'browser-callback',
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
                macos: {
                  kind: 'default_system_browser',
                },
              },
            },
            {
              ui_type: 'session_action_callback',
              plugin: 'auth',
              id: 'browser-callback',
              label: 'Complete browser login',
              action_id: 'complete',
              param_map: {
                redirect_url: '$callback.redirect_url',
              },
            },
          ]
        : []),
    ],
    listApplicationActions: async () => [
      {
        plugin: 'rich_session_ui',
        id: 'toggle_feature',
        label: 'Toggle feature',
        inputs: {},
      },
      {
        plugin: 'rich_session_ui',
        id: 'set_status',
        label: 'Set status',
        inputs: { status: { type: 'string', required: true } },
      },
      ...(options.browserAuthEnabled
        ? [
            { plugin: 'auth', id: 'start', inputs: {} },
            { plugin: 'auth', id: 'status', inputs: {} },
            { plugin: 'auth', id: 'cancel', inputs: {} },
            { plugin: 'auth', id: 'complete', inputs: {} },
          ]
        : []),
    ],
    listApplicationUiSchema: async () => [],
    executeAction: async (params: {
      actionId: string;
      inputs: Record<string, unknown>;
    }) => {
      if (params.actionId === 'toggle_feature') {
        const enabled = summary.metadata?.enabled !== true;
        summary = {
          ...summary,
          modified: summary.modified + 1,
          metadata: { ...summary.metadata, enabled },
        };
        options.onSummaryChange(summary);
        options.onAction(`toggle_feature:${String(enabled)}`);
      } else if (params.actionId === 'set_status') {
        const status =
          typeof params.inputs.status === 'string'
            ? params.inputs.status
            : 'missing';
        summary = {
          ...summary,
          modified: summary.modified + 1,
          metadata: { ...summary.metadata, status },
        };
        options.onSummaryChange(summary);
        options.onAction(`set_status:${status}`);
      }
      return actionResponse(params.actionId);
    },
    executeSessionAction: async (params: {
      actionId: string;
      inputs: Record<string, unknown>;
    }) => {
      if (params.actionId === 'toggle_feature') {
        const enabled = summary.metadata?.enabled !== true;
        summary = {
          ...summary,
          modified: summary.modified + 1,
          metadata: { ...summary.metadata, enabled },
        };
        options.onSummaryChange(summary);
        options.onAction(`toggle_feature:${String(enabled)}`);
        return actionResponse(params.actionId);
      }
      if (params.actionId === 'set_status') {
        const status =
          typeof params.inputs.status === 'string'
            ? params.inputs.status
            : 'missing';
        summary = {
          ...summary,
          modified: summary.modified + 1,
          metadata: { ...summary.metadata, status },
        };
        options.onSummaryChange(summary);
        options.onAction(`set_status:${status}`);
        return actionResponse(params.actionId);
      }
      const state = params.actionId === 'cancel' ? 'canceled' : 'pending';
      options.onAction(
        `${params.actionId}:${
          typeof params.inputs.redirect_uri === 'string'
            ? params.inputs.redirect_uri
            : 'attempt'
        }`,
      );
      return {
        status: 'ok',
        plugin: 'auth',
        action_id: params.actionId,
        result: {
          auth_status: {
            method: 'browser',
            login_id: 'login-1',
            state,
            expires_at: new Date(Date.now() + 60_000).toISOString(),
            verification_url:
              'https://auth.example/authorize?state=authorization-secret',
          },
        },
      };
    },
    executeSessionActionCallback: async (params: {
      redirectUrl: string;
    }) => {
      options.onAction(
        params.redirectUrl.includes('code=')
          ? 'callback:received'
          : 'callback:missing',
      );
      return {
        status: 'ok',
        plugin: 'auth',
        action_id: 'complete',
        result: {
          auth_status: {
            method: 'browser',
            login_id: 'login-1',
            state: 'authenticated',
            expires_at: new Date(Date.now() + 60_000).toISOString(),
          },
        },
      };
    },
    getSessionOverrides: async () => overrides,
    patchSessionOverrides: async (
      _sessionId: string,
      values: Record<string, unknown>,
    ) => {
      overrides = { ...overrides, ...values };
      options.onModelChange(
        typeof overrides.model === 'string' ? overrides.model : 'claude-a',
      );
    },
    deleteSessionOverride: async (_sessionId: string, key: string) => {
      const next = { ...overrides };
      delete next[key];
      overrides = next;
      options.onModelChange('claude-a');
    },
    getSessionConfigSchema: async () => [
      { key: 'model', type: 'string', default: 'claude-a' },
      { key: 'reasoning_effort', type: 'string', default: 'medium' },
      { key: 'web_search_enabled', type: 'boolean', default: false },
    ],
    getSessionBaseConfig: async () => ({
      model: 'claude-a',
      reasoning_effort: 'medium',
      web_search_enabled: false,
    }),
    getSessionEffectiveConfig: async () => ({}),
    listSessionSnapshots: async () => [],
    getSelectedSessionSnapshot: async () => null,
    listSessionNotifications: async () => [],
    listApplicationNotifications: async () => [],
  } as unknown as AgentBackend;
}

export function DesktopRichSessionUiHarness(props: {
  activeRequestId?: string | null;
  composeText?: string;
  browserAuthNativeAdapter?: SessionBrowserAuthNativeAdapter;
  browserAuthBackendAvailable?: boolean;
  browserAuthNotification?: boolean;
}): React.JSX.Element {
  const theme = useDesktopTheme();
  const activeRequestId = props.activeRequestId ?? null;
  const composeText = props.composeText ?? '';
  const [model, setModel] = useState('claude-a');
  const [lastAction, setLastAction] = useState('none');
  const [messagePins, setMessagePins] = useState<string[]>([]);
  const [longMenu, setLongMenu] = useState(false);
  const [watched, setWatched] = useState(false);
  const [noteEditCount, setNoteEditCount] = useState(0);
  const [summary, setSummary] = useState<SessionSummary>({
    session_id: SESSION_ID,
    modified: 1,
    preview: 'Desktop rich UI harness',
    metadata: {
      enabled: false,
      status: 'todo',
      ...(props.browserAuthNotification
        ? browserAuthNotificationMetadata()
        : {}),
    },
  });
  const backend = useMemo(
    () =>
      createHarnessBackend({
        onModelChange: setModel,
        onAction: setLastAction,
        onSummaryChange: setSummary,
        activeRequestId,
        browserAuthEnabled: props.browserAuthNativeAdapter != null,
        browserAuthNotification: props.browserAuthNotification === true,
      }),
    [
      activeRequestId,
      props.browserAuthNativeAdapter,
      props.browserAuthNotification,
    ],
  );

  return (
    <ThemeProvider theme={theme}>
      <DesktopSessionBrowserAuthProvider
        connections={[
          {
            id: 'desktop-rich-session-ui',
            kind: 'manual',
            name: 'Rich UI harness',
            host: '127.0.0.1',
            port: 8080,
            lastUsedAt: 1,
          },
        ]}
        getBackend={() =>
          props.browserAuthBackendAvailable === false ? null : backend
        }
        nativeAdapter={props.browserAuthNativeAdapter}
      >
        <ApplicationPluginsProvider
          backend={backend}
          connectionId="desktop-rich-session-ui"
        >
          <View
            style={styles.root}
            testID="desktop-rich-session-ui-harness-ready"
            accessibilityLabel="Desktop rich session UI harness"
          >
            <View style={styles.statusRow}>
            <Text
              testID="desktop-rich-session-ui-model"
              accessibilityLabel={`Desktop rich model ${model}`}
            >
              {model}
            </Text>
            <View
              accessible
              testID="desktop-rich-session-ui-model-marker"
              accessibilityLabel={`Desktop rich model ${model}`}
              style={styles.accessibilityMarker}
            />
            <Text
              testID="desktop-rich-session-ui-last-action"
              accessibilityLabel={`Desktop rich action ${lastAction}`}
            >
              {lastAction}
            </Text>
            <View
              accessible
              testID="desktop-rich-session-ui-action-marker"
              accessibilityLabel={`Desktop rich action ${lastAction}`}
              style={styles.accessibilityMarker}
            />
            <Text testID="desktop-rich-session-ui-watchlist-state">
              {watched ? 'watched' : 'not-watched'}
            </Text>
            <View
              accessible
              testID="desktop-rich-session-ui-watchlist-marker"
              accessibilityLabel={`Desktop Watchlist ${
                watched ? 'watched' : 'not watched'
              }`}
              style={styles.accessibilityMarker}
            />
            <Text testID="desktop-rich-session-ui-note-state">
              {noteEditCount}
            </Text>
            <Button
              title="Long action menu"
              testID="message-menu-long-list"
              onPress={() => setLongMenu(true)}
            />
            <View
              accessible
              testID="desktop-rich-session-ui-note-marker"
              accessibilityLabel={`Desktop local note edits ${noteEditCount}`}
              style={styles.accessibilityMarker}
            />
            </View>
            <MessageActionsBar
            pinned={messagePins}
            onChangePinned={setMessagePins}
            onAction={setLastAction}
            extraActions={longMenu ? [
              ...menuLabelActions,
              ...Array.from({ length: 18 }, (_, index) => ({
                ...menuLabelActions[1],
                key: `long-${index}`,
              })),
            ] : menuLabelActions}
            />
            <ChatPane
            isVisible
            isActive
            connectionId="desktop-rich-session-ui"
            connectionName="Rich UI harness"
            sessionId={SESSION_ID}
            sessionSummary={summary}
            title="Desktop rich UI harness"
            backend={backend}
            cachedEntry={{
              connectionId: 'desktop-rich-session-ui',
              sessionId: SESSION_ID,
              messages: [],
              cursorEventId: '0',
              activeRequestId,
              lastLoadedAt: 1,
              rangeStartText: '-50',
              rangeEndText: '',
              composeText,
              scrollAnchor: null,
            }}
            sessionWatched={watched}
            sessionNote={noteEditCount > 0 ? 'Harness note' : null}
            onToggleSessionWatchlist={() => setWatched(current => !current)}
            onEditSessionNote={() => setNoteEditCount(current => current + 1)}
            onUpdateCache={() => {}}
            />
          </View>
        </ApplicationPluginsProvider>
      </DesktopSessionBrowserAuthProvider>
    </ThemeProvider>
  );
}

const styles = StyleSheet.create({
  root: {
    flex: 1,
  },
  statusRow: {
    minHeight: 24,
    paddingHorizontal: 8,
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
  accessibilityMarker: {
    width: 1,
    height: 1,
  },
});
