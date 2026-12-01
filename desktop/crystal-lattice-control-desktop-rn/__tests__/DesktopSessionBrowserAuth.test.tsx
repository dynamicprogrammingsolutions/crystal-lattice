import React from 'react';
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

test('desktop discovers browser auth in Session actions and completes opaquely', async () => {
  const native = new FakeDesktopBrowserAuthAdapter();
  const rendered = render(
    <DesktopRichSessionUiHarness browserAuthNativeAdapter={native} />,
  );

  const action = await screen.findByTestId(
    'action-menu-item-session_browser_auth:browser-login',
  );
  expect(action.props.accessibilityState?.disabled).toBe(false);
  fireEvent.press(action);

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
  render(<DesktopRichSessionUiHarness browserAuthNativeAdapter={native} />);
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
  const rendered = render(
    <DesktopRichSessionUiHarness
      browserAuthNativeAdapter={native}
      browserAuthBackendAvailable
    />,
  );
  fireEvent.press(
    await screen.findByTestId(
      'action-menu-item-session_browser_auth:browser-login',
    ),
  );
  await screen.findByTestId('desktop-session-browser-auth-cancel');

  rendered.rerender(
    <DesktopRichSessionUiHarness
      browserAuthNativeAdapter={native}
      browserAuthBackendAvailable={false}
    />,
  );
  await waitFor(() => expect(native.calls).toContain('close'));
  expect(
    screen.getByTestId('desktop-session-browser-auth-status-message').props
      .children,
  ).toBe(
    'Cancellation is pending. Reconnect to the same server before this login expires.',
  );
  expect(
    screen.getByTestId('desktop-rich-session-ui-last-action').props.children,
  ).toBe('start:http://localhost:1455/auth/callback');

  rendered.rerender(
    <DesktopRichSessionUiHarness
      browserAuthNativeAdapter={native}
      browserAuthBackendAvailable
    />,
  );
  await waitFor(() =>
    expect(
      screen.getByTestId('desktop-rich-session-ui-last-action').props.children,
    ).toBe('cancel:attempt'),
  );
  expect(
    screen.getByTestId('desktop-session-browser-auth-status-message').props
      .children,
  ).toBe('Browser login canceled.');
});
