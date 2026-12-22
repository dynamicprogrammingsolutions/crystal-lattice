import React from 'react';

const mockDesktopWindowListeners = new Map<
  string,
  Set<(...args: any[]) => void>
>();

jest.mock('../src/windows/desktopWindowManager', () => ({
  DesktopWindowManager: {
    openReactWindow: jest.fn(),
    closeReactWindow: jest.fn(),
    closeActionsPopover: jest.fn(),
  },
  desktopWindowEvents: {
    addListener: (event: string, listener: (...args: any[]) => void) => {
      const listeners =
        mockDesktopWindowListeners.get(event) ??
        new Set<(...args: any[]) => void>();
      listeners.add(listener);
      mockDesktopWindowListeners.set(event, listeners);
      return {
        remove: () => listeners.delete(listener),
      };
    },
    emit: (event: string, payload: any) => {
      for (const listener of mockDesktopWindowListeners.get(event) ?? []) {
        listener(payload);
      }
    },
  },
}));

import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react-native';
import type {
  PreparedSessionBrowserAuthReceiver,
  SessionBrowserAuthNativeAdapter,
  SessionBrowserAuthNativeEvent,
} from '@crystal-lattice/frontend-sdk';

import { DesktopRichSessionUiHarness } from '../src/testing/DesktopRichSessionUiHarness';
import { BrowserAuthStatusWindow } from '../src/windows/BrowserAuthStatusWindow';
import { clearActiveBrowserAuthStatusWindow } from '../src/windows/browserAuthStatusWindowCoordinator';
import {
  desktopWindowEvents,
  DesktopWindowManager,
} from '../src/windows/desktopWindowManager';

class FakeDesktopBrowserAuthAdapter implements SessionBrowserAuthNativeAdapter {
  listener: ((event: SessionBrowserAuthNativeEvent) => void) | null = null;
  calls: string[] = [];
  presentedUrl: string | null = null;
  callbackUrl =
    'http://localhost:1455/auth/callback?code=callback-secret&state=state-secret';

  getAvailability() {
    return { available: true };
  }

  async prepare(): Promise<PreparedSessionBrowserAuthReceiver> {
    this.calls.push('prepare');
    return {
      flowId: 'desktop-flow',
      redirectUri: 'http://localhost:1455/auth/callback',
    };
  }

  async present(options: { authorizationUrl: string }) {
    this.calls.push('present');
    this.presentedUrl = options.authorizationUrl;
  }

  async consumeCallback() {
    this.calls.push('consume');
    return { redirectUrl: this.callbackUrl };
  }

  async close() {
    this.calls.push('close');
  }

  subscribe(listener: (event: SessionBrowserAuthNativeEvent) => void) {
    this.listener = listener;
    return () => {
      this.listener = null;
    };
  }

  complete() {
    this.listener?.({ type: 'callback_ready', flowId: 'desktop-flow' });
  }
}

function renderBrowserAuthHarness(
  props: React.ComponentProps<typeof DesktopRichSessionUiHarness>,
) {
  return render(
    <>
      <DesktopRichSessionUiHarness {...props} />
      <BrowserAuthStatusWindow />
    </>,
  );
}

afterEach(() => {
  clearActiveBrowserAuthStatusWindow();
  mockDesktopWindowListeners.clear();
  jest.clearAllMocks();
});

test('desktop discovers browser auth in Session actions and completes opaquely', async () => {
  const native = new FakeDesktopBrowserAuthAdapter();
  const rendered = renderBrowserAuthHarness({
    browserAuthNativeAdapter: native,
  });

  const action = await screen.findByTestId(
    'action-menu-item-session_browser_auth:browser-login',
  );
  expect(action.props.accessibilityState?.disabled).toBe(false);
  fireEvent.press(action);

  await waitFor(() =>
    expect(DesktopWindowManager?.openReactWindow).toHaveBeenCalledWith({
      windowKey: expect.stringMatching(/^browserAuthStatus(?::[0-9]+)?$/),
      moduleName: 'BrowserAuthStatusWindow',
      title: 'Sign in in browser',
      width: 460,
      height: 240,
    }),
  );
  expect(DesktopWindowManager?.closeActionsPopover).not.toHaveBeenCalled();
  await waitFor(() =>
    expect(native.calls.slice(0, 2)).toEqual(['prepare', 'present']),
  );
  expect(
    screen.getByTestId('desktop-rich-session-ui-last-action').props.children,
  ).toBe('start:http://localhost:1455/auth/callback');
  expect(native.presentedUrl).toContain('authorization-secret');
  expect(
    screen.getByTestId('desktop-session-browser-auth-status-message').props
      .children,
  ).toBe('Complete sign-in in the system browser.');

  await act(async () => {
    native.complete();
    await Promise.resolve();
  });
  await waitFor(() =>
    expect(
      screen.getByTestId('desktop-session-browser-auth-status-message').props
        .children,
    ).toBe('Browser login completed.'),
  );
  expect(
    screen.getByTestId('desktop-rich-session-ui-last-action').props.children,
  ).toBe('callback:received');
  expect(screen.queryByText(native.callbackUrl)).toBeNull();
  expect(screen.queryByText(native.presentedUrl!)).toBeNull();
  expect(screen.queryByText('callback-secret')).toBeNull();
  expect(screen.queryByText('state-secret')).toBeNull();
  expect(screen.queryByText('authorization-secret')).toBeNull();

  await act(async () => {
    fireEvent.press(screen.getByTestId('desktop-session-browser-auth-close'));
    await Promise.resolve();
  });
  await waitFor(() =>
    expect(
      screen.queryByTestId('desktop-session-browser-auth-close'),
    ).toBeNull(),
  );
  rendered.unmount();
});

test('desktop invokes a notification UI-element follow-up through bind-before-start', async () => {
  const native = new FakeDesktopBrowserAuthAdapter();
  render(
    <DesktopRichSessionUiHarness
      browserAuthNativeAdapter={native}
      browserAuthNotification
    />,
  );

  fireEvent.press(await screen.findByText('Continue browser sign-in'));

  await waitFor(() =>
    expect(native.calls.slice(0, 2)).toEqual(['prepare', 'present']),
  );
  expect(
    screen.getByTestId('desktop-rich-session-ui-last-action').props.children,
  ).toBe('start:http://localhost:1455/auth/callback');
});

test('desktop cancellation closes the receiver before canceling the attempt', async () => {
  const native = new FakeDesktopBrowserAuthAdapter();
  renderBrowserAuthHarness({ browserAuthNativeAdapter: native });
  fireEvent.press(
    await screen.findByTestId(
      'action-menu-item-session_browser_auth:browser-login',
    ),
  );
  await screen.findByTestId('desktop-session-browser-auth-cancel');

  fireEvent.press(screen.getByTestId('desktop-session-browser-auth-cancel'));
  await waitFor(() =>
    expect(
      screen.getByTestId('desktop-rich-session-ui-last-action').props.children,
    ).toBe('cancel:attempt'),
  );
  expect(native.calls).toContain('close');
  expect(
    screen.getByTestId('desktop-session-browser-auth-status-message').props
      .children,
  ).toBe('Browser login canceled.');
});

test('desktop connection loss closes locally and cancels only after that connection recovers', async () => {
  const native = new FakeDesktopBrowserAuthAdapter();
  const rendered = renderBrowserAuthHarness({
    browserAuthNativeAdapter: native,
    browserAuthBackendAvailable: true,
  });
  fireEvent.press(
    await screen.findByTestId(
      'action-menu-item-session_browser_auth:browser-login',
    ),
  );
  await screen.findByTestId('desktop-session-browser-auth-cancel');

  rendered.rerender(
    <>
      <DesktopRichSessionUiHarness
        browserAuthNativeAdapter={native}
        browserAuthBackendAvailable={false}
      />
      <BrowserAuthStatusWindow />
    </>,
  );
  await waitFor(() => expect(native.calls).toContain('close'));
  await waitFor(() =>
    expect(
      screen.getByTestId('desktop-session-browser-auth-status-message').props
        .children,
    ).toBe(
      'Cancellation is pending. Reconnect to the same server before this login expires.',
    ),
  );
  expect(
    screen.getByTestId('desktop-rich-session-ui-last-action').props.children,
  ).toBe('start:http://localhost:1455/auth/callback');

  rendered.rerender(
    <>
      <DesktopRichSessionUiHarness
        browserAuthNativeAdapter={native}
        browserAuthBackendAvailable
      />
      <BrowserAuthStatusWindow />
    </>,
  );
  await waitFor(() =>
    expect(
      screen.getByTestId('desktop-rich-session-ui-last-action').props.children,
    ).toBe('cancel:attempt'),
  );
  await waitFor(() =>
    expect(
      screen.getByTestId('desktop-session-browser-auth-status-message').props
        .children,
    ).toBe('Browser login canceled.'),
  );
});

test('closing the native status window cancels the active login without reopening a React modal', async () => {
  const native = new FakeDesktopBrowserAuthAdapter();
  renderBrowserAuthHarness({ browserAuthNativeAdapter: native });
  fireEvent.press(
    await screen.findByTestId(
      'action-menu-item-session_browser_auth:browser-login',
    ),
  );
  await screen.findByTestId('desktop-session-browser-auth-cancel');

  act(() => {
    desktopWindowEvents?.emit('reactWindowCancelled', {
      windowKey: (DesktopWindowManager?.openReactWindow as jest.Mock).mock.calls.at(-1)[0].windowKey,
    });
  });

  await waitFor(() =>
    expect(
      screen.getByTestId('desktop-rich-session-ui-last-action').props.children,
    ).toBe('cancel:attempt'),
  );
  expect(native.calls).toContain('close');
  expect(
    screen.queryByTestId('desktop-session-browser-auth-status'),
  ).toBeNull();
  expect(DesktopWindowManager?.openReactWindow).toHaveBeenCalledTimes(1);
});


test.each([false, true])('a delayed close event cannot cancel a later login (rapid reopen: %s)', async (rapid) => {
  const native = new FakeDesktopBrowserAuthAdapter();
  renderBrowserAuthHarness({ browserAuthNativeAdapter: native });
  const action = await screen.findByTestId('action-menu-item-session_browser_auth:browser-login');
  fireEvent.press(action);
  await screen.findByTestId('desktop-session-browser-auth-cancel');
  const oldKey = (DesktopWindowManager?.openReactWindow as jest.Mock).mock.calls.at(-1)[0].windowKey;
  act(() => native.complete());
  const close = await screen.findByTestId('desktop-session-browser-auth-close');
  if (rapid) {
    act(() => { fireEvent.press(close); fireEvent.press(action); });
  } else {
    fireEvent.press(close);
    await waitFor(() => expect(screen.queryByTestId('desktop-session-browser-auth-status')).toBeNull());
    fireEvent.press(action);
  }
  await screen.findByTestId('desktop-session-browser-auth-cancel');
  const newKey = (DesktopWindowManager?.openReactWindow as jest.Mock).mock.calls.at(-1)[0].windowKey;
  expect(newKey).not.toBe(oldKey);
  act(() => desktopWindowEvents?.emit('reactWindowCancelled', { windowKey: oldKey }));
  expect(screen.getByTestId('desktop-session-browser-auth-cancel')).toBeTruthy();
  expect(screen.getByTestId('desktop-rich-session-ui-last-action').props.children).not.toBe('cancel:attempt');
  act(() => desktopWindowEvents?.emit('reactWindowCancelled', { windowKey: newKey }));
  await waitFor(() => expect(screen.getByTestId('desktop-rich-session-ui-last-action').props.children).toBe('cancel:attempt'));
});
