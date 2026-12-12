import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import React from 'react';
import { act, fireEvent, render, screen, waitFor } from '@testing-library/react-native';

import {
  UnavailableSessionBrowserAuthNativeAdapter,
  FetchTransport,
  RestAgentBackend,
  emitDisplayPresentation,
  normalizeDisplayEnvelope,
  runApplicationAction,
  type ActionUiElement,
} from '@crystal-lattice/frontend-sdk';
jest.mock('react-native/Libraries/Utilities/Platform', () => ({
  default: { OS: 'macos', select: (values: any) => values.macos ?? values.default },
}));
jest.mock('@crystal-lattice/frontend-rn-components', () => ({
  ...jest.requireActual('@crystal-lattice/frontend-rn-components'),
}));
jest.mock('../src/windows/desktopWindowManager', () => ({
  DesktopWindowManager: {
    openReactWindow: jest.fn(), closeReactWindow: jest.fn(),
    openApplicationActionDialogWindow: jest.fn(), closeApplicationActionDialogWindow: jest.fn(),
    openApplicationActionDialogPopover: jest.fn(), closeApplicationActionDialogPopover: jest.fn(),
  },
  desktopWindowEvents: null,
}));
import { ThemeProvider } from '@crystal-lattice/frontend-rn-components';
import { startBackendServer, type StartedServer } from '../../../packages/frontend-sdk/src/integration/harness';

import { DesktopHomeView } from '../src/home/DesktopHomeView';
import { DesktopSessionBrowserAuthProvider } from '../src/browserAuth/DesktopSessionBrowserAuthContext';
import { getActiveBrowserAuthStatusWindow } from '../src/windows/browserAuthStatusWindowCoordinator';
import { buildDesktopTheme } from '../src/theme/buildDesktopTheme';
import {
  DesktopConnectionDisplayRail,
  DesktopGlobalDisplayLayer,
} from '../src/ui/DesktopGlobalDisplayLayer';
import { DesktopSessionNotificationRail } from '../src/ui/DesktopSessionNotificationRail';
import { ApplicationActionDialogWindow } from '../src/windows/ApplicationActionDialogWindow';
import { clearActiveApplicationActionDialog } from '../src/windows/applicationActionDialogCoordinator';

const CONFIG = {
  providers: {
    echo: { provider: 'echo_openai_like', model: 'test-model' },
  },
  agents: { default: { provider: 'echo' } },
  plugins: [
    'plugins.echo_openai_like_provider.EchoOpenAILikeProvider',
    'path:${env:REPO_ROOT}/plugins/dummy-application-notification-app',
    'path:${env:REPO_ROOT}/plugins/dummy-session-notification-app',
    'path:${env:REPO_ROOT}/plugins/dummy-action-display-form-app',
  ],
};

let started: StartedServer | null = null;

afterEach(async () => {
  clearActiveApplicationActionDialog();
  await started?.stop();
  started = null;
});

test('submits a neutral follow-up through the production desktop dialog and real HTTP backend', async () => {
  started = await startBackendServer({ config: CONFIG, startupTimeoutMs: 30000 });
  const backend = new RestAgentBackend({ transport: new FetchTransport({ baseUrl: started.baseUrl }) });
  const created = await backend.createSession({ agentId: 'default' });
  const sessionId = created.session.session_id;
  const schema = await backend.getSessionApplicationUiSchema(sessionId, {
    pluginId: 'dummy_action_display_form_app',
  });
  const shown = await runApplicationAction({
    backend,
    element: schema.find((item: any) => item.id === 'dummy_show_followup_dialog') as ActionUiElement,
    actionsById: {}, context: { sessionId },
  });
  const rendered = render(
    <ThemeProvider theme={buildDesktopTheme(null)}>
      <DesktopGlobalDisplayLayer
        openConnectionsById={{ local: { status: 'open', baseUrl: started.baseUrl, backend } }}
        connectionNameById={{ local: 'Fixture backend' }}
      >
        <DesktopConnectionDisplayRail />
        <ApplicationActionDialogWindow presentation="window" />
      </DesktopGlobalDisplayLayer>
    </ThemeProvider>,
  );
  act(() => emitDisplayPresentation(backend, normalizeDisplayEnvelope({
    source: 'action_response', connectionId: 'local', sessionId,
    ownershipScope: 'connection', display: shown.display!,
  })));
  fireEvent.press(screen.getByText('Enter value'));
  fireEvent.changeText(screen.getByTestId('action-form-input-value'), 'Desktop HTTP value');
  fireEvent.press(screen.getByTestId('application-action-dialog-primary'));
  await waitFor(() => expect(screen.getByText('Follow-up submitted')).toBeTruthy());
  expect(screen.getByText('Value: Desktop HTTP value\nNote: ')).toBeTruthy();
  rendered.unmount();
}, 60000);

test(
  'hydrates and dismisses a real application notification in the desktop rail',
  async () => {
    started = await startBackendServer({ config: CONFIG, startupTimeoutMs: 30000 });
    const backend = new RestAgentBackend({
      transport: new FetchTransport({ baseUrl: started.baseUrl }),
    });
    await backend.executeAction({
      pluginId: 'dummy_application_notification',
      actionId: 'emit_application_notification',
      inputs: { presentation: 'banner', variant: 'success' },
    });
    const renderRail = () =>
      render(
      <ThemeProvider theme={buildDesktopTheme(null)}>
        <DesktopGlobalDisplayLayer
          openConnectionsById={{
            local: {
              status: 'open',
              baseUrl: started.baseUrl,
              backend,
            },
          }}
          connectionNameById={{ local: 'Local integration server' }}
        >
          <DesktopConnectionDisplayRail />
        </DesktopGlobalDisplayLayer>
      </ThemeProvider>,
    );

    const rendered = renderRail();
    expect(
      await screen.findByText('Application notification demo', {}, { timeout: 10000 }),
    ).toBeTruthy();
    expect(screen.getByText('Local integration server')).toBeTruthy();
    fireEvent.press(screen.getByLabelText('Dismiss notification'));
    await waitFor(async () => {
      expect(await backend.listApplicationNotifications!()).toEqual([]);
      expect(screen.queryByText('Application notification demo')).toBeNull();
    });

    rendered.unmount();
    const reopened = renderRail();
    await waitFor(() => {
      expect(screen.queryByText('Application notification demo')).toBeNull();
    });

    const modalResponse = await backend.executeAction({
      pluginId: 'dummy_application_notification',
      actionId: 'emit_application_notification',
      inputs: { presentation: 'modal', variant: 'warning' },
    });
    expect(modalResponse.status).toBe('ok');
    expect(
      await screen.findByText(
        'warning notification using modal presentation.',
        {},
        { timeout: 10000 },
      ),
    ).toBeTruthy();
    reopened.unmount();
  },
  60000,
);

test(
  'hydrates and dismisses a real session notification with desktop inline fallback',
  async () => {
    started = await startBackendServer({ config: CONFIG, startupTimeoutMs: 30000 });
    const backend = new RestAgentBackend({
      transport: new FetchTransport({ baseUrl: started.baseUrl }),
    });
    const created = await backend.createSession({ agentId: 'default' });
    const sessionId = created.session.session_id;
    await backend.executeSessionAction!({
      sessionId,
      pluginId: 'dummy_session_notification',
      actionId: 'emit_session_notification',
      actionOwner: 'application',
      inputs: { presentation: 'modal', variant: 'warning' },
    });
    const renderRail = () =>
      render(
        <ThemeProvider theme={buildDesktopTheme(null)}>
          <DesktopSessionNotificationRail
            backend={backend}
            connectionId="local"
            sessionId={sessionId}
            sessionSummary={null}
          />
        </ThemeProvider>,
      );

    const rendered = renderRail();
    expect(
      await screen.findByText(
        'warning notification using modal presentation.',
        {},
        { timeout: 10000 },
      ),
    ).toBeTruthy();
    fireEvent.press(screen.getByText('Close'));
    await waitFor(async () => {
      expect(await backend.listSessionNotifications!(sessionId)).toEqual([]);
      expect(
        screen.queryByText('warning notification using modal presentation.'),
      ).toBeNull();
    });

    rendered.unmount();
    const reopened = renderRail();
    await waitFor(() => {
      expect(
        screen.queryByText('warning notification using modal presentation.'),
      ).toBeNull();
    });
    reopened.unmount();
  },
  60000,
);

test('Home shows the server login banner and prepares the Desktop receiver without a chat session', async () => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'cl-desktop-login-'));
  try {
    started = await startBackendServer({ config: {
      ...CONFIG, plugins: [...CONFIG.plugins, 'path:${env:REPO_ROOT}/plugins/bridge-auth-app'],
      application: { bridge_url: 'http://127.0.0.1:1', bridge_auth: {credentials_path: path.join(temp, 'credential')} },
    }, startupTimeoutMs: 30000 });
    const backend = new RestAgentBackend({ transport: new FetchTransport({baseUrl: started.baseUrl}) });
    await backend.executeAction({pluginId: 'bridge_auth', actionId: 'logout', inputs: {}});
    const adapter = new UnavailableSessionBrowserAuthNativeAdapter();
    jest.spyOn(adapter, 'getAvailability').mockReturnValue({available: true});
    const prepare = jest.spyOn(adapter, 'prepare').mockRejectedValue(new Error('ports occupied'));
    const rendered = render(
      <ThemeProvider theme={buildDesktopTheme(null)}>
        <DesktopSessionBrowserAuthProvider connections={[{id:'source',name:'Server',kind:'manual',host:'127.0.0.1',port:1,lastUsedAt:0}]}
          getBackend={id => id === 'source' ? backend : null} nativeAdapter={adapter}>
          <DesktopGlobalDisplayLayer openConnectionsById={{source: {status:'open', baseUrl: started.baseUrl, backend}}}
            connectionNameById={{source:'Server'}}>
            <DesktopHomeView
              collections={{ watchlist: [], recent: [] }}
              statuses={{}}
              doubleClickAction="preview"
              onOpenSession={jest.fn()}
              onToggleWatch={jest.fn()}
              onEditNote={jest.fn()}
              onMoveWatchlistItem={jest.fn()}
            />
          </DesktopGlobalDisplayLayer>
        </DesktopSessionBrowserAuthProvider>
      </ThemeProvider>
    );
    try {
      fireEvent.press(await screen.findByLabelText('Log in to bridge', {}, {timeout: 10000}));
      await waitFor(() => expect(getActiveBrowserAuthStatusWindow()?.snapshot).toMatchObject({
        status: 'failed', errorCode: 'receiver_prepare_failed', connectionId: 'source', sessionId: null,
      }));
      expect(prepare).toHaveBeenCalledTimes(1);
    } finally { rendered.unmount(); }
  } finally { fs.rmSync(temp, {recursive:true, force:true}); }
}, 60000);
