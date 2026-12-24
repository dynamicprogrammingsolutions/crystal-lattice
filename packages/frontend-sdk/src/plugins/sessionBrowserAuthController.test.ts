import { describe, expect, it, vi } from 'vitest';

import type { AgentBackend } from '../backend/backend';
import type {
  PreparedSessionBrowserAuthReceiver,
  SessionBrowserAuthNativeAdapter,
  SessionBrowserAuthNativeEvent,
} from './sessionBrowserAuthController';
import {
  SessionBrowserAuthController,
  UnavailableSessionBrowserAuthNativeAdapter,
} from './sessionBrowserAuthController';
import type { SessionBrowserAuthElement } from './sessionBrowserAuth';

function element(): SessionBrowserAuthElement {
  return {
    ui_type: 'session_browser_auth',
    plugin: 'auth',
    id: 'browser-login',
    label: 'Sign in in browser',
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
      poll_interval_seconds: 0.5,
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
  };
}

function okResult(state: string, expiresAt = '2029-01-01T00:01:00Z') {
  return {
    status: 'ok' as const,
    plugin: 'auth',
    action_id: 'fixture',
    result: {
      auth_status: {
        method: 'browser',
        login_id: 'login-1',
        state,
        expires_at: expiresAt,
        verification_url: 'https://auth.example/authorize?state=secret-state',
      },
    },
  };
}

class FakeNativeAdapter implements SessionBrowserAuthNativeAdapter {
  available = true;
  prepared: PreparedSessionBrowserAuthReceiver = {
    flowId: 'flow-1',
    redirectUri: 'http://localhost:1455/auth/callback',
  };
  callbackUrl =
    'http://localhost:1455/auth/callback?code=secret-code&state=secret-state';
  calls: string[] = [];
  presentedUrl: string | null = null;
  listener: ((event: SessionBrowserAuthNativeEvent) => void) | null = null;

  getAvailability() {
    return {
      available: this.available,
      reason: this.available ? undefined : 'Unavailable',
    };
  }

  async prepare() {
    this.calls.push('prepare');
    return this.prepared;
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

  emit(event: SessionBrowserAuthNativeEvent) {
    this.listener?.(event);
  }
}

function backend(
  options: {
    status?: string;
    callback?: 'success' | 'throw';
    cancel?: 'success' | 'throw';
  } = {}
): AgentBackend & {
  executeSessionAction: ReturnType<typeof vi.fn>;
  executeSessionActionCallback: ReturnType<typeof vi.fn>;
} {
  const executeSessionAction = vi.fn(async (params: any) => {
    if (params.actionId === 'start') {
      return okResult('pending');
    }
    if (params.actionId === 'status') {
      return okResult(options.status ?? 'pending');
    }
    if (params.actionId === 'cancel') {
      if (options.cancel === 'throw') {
        throw new Error('cancel transport unavailable');
      }
      return okResult('canceled');
    }
    throw new Error('unexpected action');
  });
  const executeSessionActionCallback = vi.fn(async () => {
    if (options.callback === 'throw') {
      throw new Error('transport unavailable');
    }
    return okResult('authenticated');
  });
  return {
    executeAction: vi.fn(),
    executeSessionAction,
    executeSessionActionCallback,
  } as unknown as AgentBackend & {
    executeSessionAction: ReturnType<typeof vi.fn>;
    executeSessionActionCallback: ReturnType<typeof vi.fn>;
  };
}

async function waitUntil(condition: () => boolean) {
  for (let attempt = 0; attempt < 20; attempt += 1) {
    if (condition()) return;
    await new Promise((resolve) => setTimeout(resolve, 0));
  }
  throw new Error('condition not reached');
}

describe('SessionBrowserAuthController', () => {
  it('closes an application receiver after server-validated denial without exposing callback details', async () => {
    const native = new FakeNativeAdapter();
    native.callbackUrl = 'http://localhost:1455/auth/callback?error=access_denied&state=secret';
    const service = backend();
    service.executeAction = async ({actionId}) => {
      if (actionId !== 'complete') return okResult('pending');
      const denied = okResult('failed');
      return {...denied, result: {auth_status: {...denied.result.auth_status, error: 'access_denied'}}};
    };
    const controller = new SessionBrowserAuthController({ nativeAdapter: native, hasConnection: () => true,
      getBackendForConnection: () => service, now: () => Date.parse('2029-01-01T00:00:00Z'),
    });
    try {
      await controller.start({connectionId: 'source', sessionId: null, element: {
        ...element(), ui_type: 'application_browser_auth', callback: {plugin: 'auth', action_id: 'complete'},
      }});
      native.emit({type: 'callback_ready', flowId: 'flow-1'});
      await waitUntil(() => controller.getSnapshot().status === 'failed');
      expect(native.calls).toContain('close');
      expect(controller.getSnapshot().message).toContain('denied');
      expect(JSON.stringify(controller.getSnapshot())).not.toContain('secret');
    } finally { controller.close(); }
  });

  it('keeps an application callback on the initiating connection through reconnect', async () => {
    const native = new FakeNativeAdapter();
    const service = backend();
    const send = vi.fn(async ({ actionId }: {actionId: string}) => okResult(actionId === 'complete' ? 'authenticated' : 'pending'));
    service.executeAction = send;
    let online = true;
    const controller = new SessionBrowserAuthController({ nativeAdapter: native, hasConnection: () => true,
      getBackendForConnection: id => online && id === 'source' ? service : null,
      now: () => Date.parse('2029-01-01T00:00:00Z'),
    });
    try {
      await controller.start({connectionId: 'source', sessionId: null, element: {
        ...element(), ui_type: 'application_browser_auth', callback: {plugin: 'auth', action_id: 'complete'},
      }});
      online = false;
      controller.notifyConnectionUnavailable('source');
      native.emit({type: 'callback_ready', flowId: 'flow-1'});
      await waitUntil(() => native.calls.includes('consume') && controller.getSnapshot().status === 'awaiting_reconnect');
      online = true;
      controller.notifyConnectionAvailable('other');
      expect(send).toHaveBeenCalledTimes(1);
      controller.notifyConnectionAvailable('source');
      await waitUntil(() => controller.getSnapshot().status === 'authenticated');
      expect(send).toHaveBeenLastCalledWith({pluginId: 'auth', actionId: 'complete',
        inputs: {login_id: 'login-1', redirect_url: native.callbackUrl}});
      expect(service.executeSessionActionCallback).not.toHaveBeenCalled();
    } finally { controller.close(); }
  });

  it('binds before start and forwards one opaque callback to the exact named session', async () => {
    const native = new FakeNativeAdapter();
    const first = backend();
    const second = backend();
    const backends = new Map<string, AgentBackend>([
      ['connection-a', first],
      ['connection-b', second],
    ]);
    const controller = new SessionBrowserAuthController({
      nativeAdapter: native,
      hasConnection: (connectionId) => backends.has(connectionId),
      getBackendForConnection: (connectionId) =>
        backends.get(connectionId) ?? null,
      now: () => Date.parse('2029-01-01T00:00:00Z'),
    });

    await controller.start({
      connectionId: 'connection-a',
      sessionId: 'session-a',
      element: element(),
    });

    expect(native.calls.slice(0, 2)).toEqual(['prepare', 'present']);
    expect(first.executeSessionAction).toHaveBeenNthCalledWith(
      1,
      expect.objectContaining({
        sessionId: 'session-a',
        pluginId: 'auth',
        actionId: 'start',
        inputs: {
          method: 'browser',
          redirect_uri: 'http://localhost:1455/auth/callback',
        },
      })
    );
    expect(native.presentedUrl).toContain('state=secret-state');

    native.emit({ type: 'callback_ready', flowId: 'flow-1' });
    await waitUntil(() => controller.getSnapshot().status === 'authenticated');

    expect(first.executeSessionActionCallback).toHaveBeenCalledWith({
      sessionId: 'session-a',
      pluginId: 'auth',
      callbackElementId: 'browser-callback',
      redirectUrl: native.callbackUrl,
    });
    expect(second.executeSessionActionCallback).not.toHaveBeenCalled();
    expect(controller.getSnapshot()).toMatchObject({
      status: 'authenticated',
      connectionId: 'connection-a',
      sessionId: 'session-a',
      errorCode: null,
    });
    const publicState = JSON.stringify(controller.getSnapshot());
    expect(publicState).not.toContain('secret-code');
    expect(publicState).not.toContain('secret-state');
    expect(publicState).not.toContain('verification_url');
    controller.close();
  });

  it('coalesces duplicate callback events and availability notifications while forwarding', async () => {
    const native = new FakeNativeAdapter();
    const fixtureBackend = backend();
    let resolveCallback:
      | ((value: ReturnType<typeof okResult>) => void)
      | undefined;
    fixtureBackend.executeSessionActionCallback = vi.fn(
      () =>
        new Promise<ReturnType<typeof okResult>>((resolve) => {
          resolveCallback = resolve;
        })
    );
    const controller = new SessionBrowserAuthController({
      nativeAdapter: native,
      hasConnection: () => true,
      getBackendForConnection: () => fixtureBackend,
      now: () => Date.parse('2029-01-01T00:00:00Z'),
    });

    await controller.start({
      connectionId: 'connection-a',
      sessionId: 'session-a',
      element: element(),
    });

    native.emit({ type: 'callback_ready', flowId: 'flow-1' });
    native.emit({ type: 'callback_ready', flowId: 'flow-1' });
    await waitUntil(
      () => fixtureBackend.executeSessionActionCallback.mock.calls.length === 1
    );
    expect(controller.getSnapshot().status).toBe('forwarding');

    controller.notifyConnectionAvailable('connection-a');
    controller.notifyConnectionAvailable('connection-a');
    controller.notifyConnectionAvailable('connection-a');
    await new Promise((resolve) => setTimeout(resolve, 0));

    expect(native.calls.filter((call) => call === 'consume')).toHaveLength(1);
    expect(fixtureBackend.executeSessionActionCallback).toHaveBeenCalledTimes(
      1
    );
    expect(
      fixtureBackend.executeSessionAction.mock.calls.filter(
        ([params]: [any]) => params.actionId === 'cancel'
      )
    ).toHaveLength(0);

    resolveCallback?.(okResult('authenticated'));
    await waitUntil(() => controller.getSnapshot().status === 'authenticated');
    expect(fixtureBackend.executeSessionActionCallback).toHaveBeenCalledTimes(
      1
    );
    expect(controller.getSnapshot().status).toBe('authenticated');
    controller.close();
  });

  it('does not call a backend when the native adapter is unavailable', async () => {
    const fixtureBackend = backend();
    const controller = new SessionBrowserAuthController({
      nativeAdapter: new UnavailableSessionBrowserAuthNativeAdapter(),
      hasConnection: () => true,
      getBackendForConnection: () => fixtureBackend,
    });

    await controller.start({
      connectionId: 'connection-a',
      sessionId: 'session-a',
      element: element(),
    });

    expect(controller.getSnapshot()).toMatchObject({
      status: 'failed',
      errorCode: 'native_unavailable',
      canCancel: false,
    });
    expect(fixtureBackend.executeSessionAction).not.toHaveBeenCalled();
    controller.close();
  });

  it('retains one opaque callback only until the exact connection returns', async () => {
    const native = new FakeNativeAdapter();
    const first = backend({ status: 'pending' });
    const wrong = backend();
    let connectedBackend: AgentBackend | null = first;
    const controller = new SessionBrowserAuthController({
      nativeAdapter: native,
      hasConnection: (connectionId) =>
        connectionId === 'connection-a' || connectionId === 'connection-b',
      getBackendForConnection: (connectionId) => {
        if (connectionId === 'connection-a') return connectedBackend;
        if (connectionId === 'connection-b') return wrong;
        return null;
      },
      now: () => Date.parse('2029-01-01T00:00:00Z'),
    });
    await controller.start({
      connectionId: 'connection-a',
      sessionId: 'session-a',
      element: element(),
    });

    connectedBackend = null;
    native.emit({ type: 'callback_ready', flowId: 'flow-1' });
    await waitUntil(
      () => controller.getSnapshot().status === 'awaiting_reconnect'
    );
    expect(controller.getSnapshot()).toMatchObject({
      status: 'awaiting_reconnect',
      waitingForConnection: true,
    });

    controller.notifyConnectionAvailable('connection-b');
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(wrong.executeSessionActionCallback).not.toHaveBeenCalled();

    connectedBackend = first;
    controller.notifyConnectionAvailable('connection-a');
    await waitUntil(
      () => first.executeSessionActionCallback.mock.calls.length === 1
    );
    expect(first.executeSessionAction).toHaveBeenCalledWith(
      expect.objectContaining({
        sessionId: 'session-a',
        actionId: 'status',
        inputs: { login_id: 'login-1' },
      })
    );
    expect(first.executeSessionActionCallback).toHaveBeenCalledTimes(1);
    controller.close();
  });

  it('reconciles an uncertain callback response before retrying', async () => {
    const native = new FakeNativeAdapter();
    const fixtureBackend = backend({
      callback: 'throw',
      status: 'authenticated',
    });
    const controller = new SessionBrowserAuthController({
      nativeAdapter: native,
      hasConnection: () => true,
      getBackendForConnection: () => fixtureBackend,
      now: () => Date.parse('2029-01-01T00:00:00Z'),
    });
    await controller.start({
      connectionId: 'connection-a',
      sessionId: 'session-a',
      element: element(),
    });

    native.emit({ type: 'callback_ready', flowId: 'flow-1' });
    await waitUntil(
      () => controller.getSnapshot().status === 'awaiting_reconnect'
    );
    expect(controller.getSnapshot().status).toBe('awaiting_reconnect');

    controller.notifyConnectionAvailable('connection-a');
    await waitUntil(() => controller.getSnapshot().status === 'authenticated');
    expect(controller.getSnapshot().status).toBe('authenticated');
    expect(fixtureBackend.executeSessionActionCallback).toHaveBeenCalledTimes(
      1
    );
    controller.close();
  });

  it('queues one attempt-scoped cancel while disconnected and flushes it once', async () => {
    const native = new FakeNativeAdapter();
    const fixtureBackend = backend();
    let connected = true;
    const controller = new SessionBrowserAuthController({
      nativeAdapter: native,
      hasConnection: () => true,
      getBackendForConnection: () => (connected ? fixtureBackend : null),
      now: () => Date.parse('2029-01-01T00:00:00Z'),
    });
    await controller.start({
      connectionId: 'connection-a',
      sessionId: 'session-a',
      element: element(),
    });

    connected = false;
    await controller.cancel();
    expect(controller.getSnapshot()).toMatchObject({
      status: 'awaiting_reconnect',
      message:
        'Cancellation is pending. Reconnect to the same server before this login expires.',
      canCancel: false,
      waitingForConnection: true,
    });
    expect(
      fixtureBackend.executeSessionAction.mock.calls.filter(
        ([params]: [any]) => params.actionId === 'cancel'
      )
    ).toHaveLength(0);

    controller.dismiss();
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(controller.getSnapshot()).toMatchObject({
      status: 'awaiting_reconnect',
      flowId: 'flow-1',
    });

    connected = true;
    controller.notifyConnectionAvailable('connection-a');
    controller.notifyConnectionAvailable('connection-a');
    await waitUntil(() => {
      const delivered =
        fixtureBackend.executeSessionAction.mock.calls.filter(
          ([params]: [any]) => params.actionId === 'cancel'
        ).length === 1;
      return delivered && controller.getSnapshot().status === 'canceled';
    });
    expect(
      fixtureBackend.executeSessionAction.mock.calls.filter(
        ([params]: [any]) => params.actionId === 'cancel'
      )
    ).toHaveLength(1);
    controller.close();
  });

  it('reconciles an uncertain cancel delivery without sending it twice', async () => {
    const native = new FakeNativeAdapter();
    const fixtureBackend = backend({
      cancel: 'throw',
      status: 'canceled',
    });
    const controller = new SessionBrowserAuthController({
      nativeAdapter: native,
      hasConnection: () => true,
      getBackendForConnection: () => fixtureBackend,
      now: () => Date.parse('2029-01-01T00:00:00Z'),
    });
    await controller.start({
      connectionId: 'connection-a',
      sessionId: 'session-a',
      element: element(),
    });

    await controller.cancel();
    expect(controller.getSnapshot().status).toBe('awaiting_reconnect');
    controller.notifyConnectionAvailable('connection-a');
    controller.notifyConnectionAvailable('connection-a');
    await waitUntil(() => controller.getSnapshot().status === 'canceled');

    expect(
      fixtureBackend.executeSessionAction.mock.calls.filter(
        ([params]: [any]) => params.actionId === 'cancel'
      )
    ).toHaveLength(1);
    expect(fixtureBackend.executeSessionAction).toHaveBeenCalledWith(
      expect.objectContaining({
        actionId: 'status',
        inputs: { login_id: 'login-1' },
      })
    );
    controller.close();
  });

  it('keeps failFlow cancellation pending until the backend returns', async () => {
    const native = new FakeNativeAdapter();
    const fixtureBackend = backend();
    let connected = true;
    native.present = async () => {
      connected = false;
      throw new Error('presentation failed');
    };
    const controller = new SessionBrowserAuthController({
      nativeAdapter: native,
      hasConnection: () => true,
      getBackendForConnection: () => (connected ? fixtureBackend : null),
      now: () => Date.parse('2029-01-01T00:00:00Z'),
    });

    await controller.start({
      connectionId: 'connection-a',
      sessionId: 'session-a',
      element: element(),
    });
    expect(controller.getSnapshot()).toMatchObject({
      status: 'awaiting_reconnect',
      canCancel: false,
    });
    controller.dismiss();
    expect(controller.getSnapshot().flowId).toBe('flow-1');

    connected = true;
    controller.notifyConnectionAvailable('connection-a');
    await waitUntil(() => controller.getSnapshot().status === 'canceled');
    expect(
      fixtureBackend.executeSessionAction.mock.calls.filter(
        ([params]: [any]) => params.actionId === 'cancel'
      )
    ).toHaveLength(1);
    controller.close();
  });

  it('polls the declared status action and closes on a terminal result', async () => {
    const native = new FakeNativeAdapter();
    const fixtureBackend = backend({ status: 'authenticated' });
    const timers: Array<{ callback: () => void; delayMs: number }> = [];
    const controller = new SessionBrowserAuthController({
      nativeAdapter: native,
      hasConnection: () => true,
      getBackendForConnection: () => fixtureBackend,
      now: () => Date.parse('2029-01-01T00:00:00Z'),
      setTimer: (callback, delayMs) => {
        const timer = { callback, delayMs };
        timers.push(timer);
        return timer;
      },
      clearTimer: (handle) => {
        const index = timers.indexOf(handle as any);
        if (index >= 0) timers.splice(index, 1);
      },
    });
    await controller.start({
      connectionId: 'connection-a',
      sessionId: 'session-a',
      element: element(),
    });

    const poll = timers.find((timer) => timer.delayMs === 500);
    expect(poll).toBeTruthy();
    poll!.callback();
    await waitUntil(() => controller.getSnapshot().status === 'authenticated');
    expect(fixtureBackend.executeSessionAction).toHaveBeenCalledWith(
      expect.objectContaining({
        sessionId: 'session-a',
        actionId: 'status',
        inputs: { login_id: 'login-1' },
      })
    );
    expect(native.calls).toContain('close');
    controller.close();
  });

  it('expires a disconnected pending cancellation without delivering it later', async () => {
    const native = new FakeNativeAdapter();
    const fixtureBackend = backend();
    let connected = true;
    let now = Date.parse('2029-01-01T00:00:00Z');
    const timers: Array<{ callback: () => void; delayMs: number }> = [];
    const controller = new SessionBrowserAuthController({
      nativeAdapter: native,
      hasConnection: () => true,
      getBackendForConnection: () => (connected ? fixtureBackend : null),
      now: () => now,
      setTimer: (callback, delayMs) => {
        const timer = { callback, delayMs };
        timers.push(timer);
        return timer;
      },
      clearTimer: (handle) => {
        const index = timers.indexOf(handle as any);
        if (index >= 0) timers.splice(index, 1);
      },
    });
    await controller.start({
      connectionId: 'connection-a',
      sessionId: 'session-a',
      element: {
        ...element(),
        foreground: {
          ...element().foreground,
          poll_interval_seconds: 60,
        },
      },
    });

    connected = false;
    await controller.cancel();
    expect(controller.getSnapshot().status).toBe('awaiting_reconnect');
    now = Date.parse('2029-01-01T00:01:00Z');
    const expiry = timers.find((timer) => timer.delayMs >= 60_000);
    expect(expiry).toBeTruthy();
    expiry!.callback();
    await waitUntil(() => controller.getSnapshot().status === 'expired');

    connected = true;
    controller.notifyConnectionAvailable('connection-a');
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(
      fixtureBackend.executeSessionAction.mock.calls.filter(
        ([params]: [any]) => params.actionId === 'cancel'
      )
    ).toHaveLength(0);
    controller.close();
  });

  it('expires disconnected callback memory and ignores later reconnects', async () => {
    const native = new FakeNativeAdapter();
    const fixtureBackend = backend();
    let connected = true;
    let now = Date.parse('2029-01-01T00:00:00Z');
    const timers: Array<{ callback: () => void; delayMs: number }> = [];
    const controller = new SessionBrowserAuthController({
      nativeAdapter: native,
      hasConnection: () => true,
      getBackendForConnection: () => (connected ? fixtureBackend : null),
      now: () => now,
      setTimer: (callback, delayMs) => {
        const timer = { callback, delayMs };
        timers.push(timer);
        return timer;
      },
      clearTimer: (handle) => {
        const index = timers.indexOf(handle as any);
        if (index >= 0) timers.splice(index, 1);
      },
    });
    await controller.start({
      connectionId: 'connection-a',
      sessionId: 'session-a',
      element: {
        ...element(),
        foreground: {
          ...element().foreground,
          poll_interval_seconds: 60,
        },
      },
    });

    connected = false;
    native.emit({ type: 'callback_ready', flowId: 'flow-1' });
    await waitUntil(
      () => controller.getSnapshot().status === 'awaiting_reconnect'
    );
    now = Date.parse('2029-01-01T00:01:00Z');
    const expiry = timers.find((timer) => timer.delayMs >= 60_000);
    expect(expiry).toBeTruthy();
    expiry!.callback();
    await waitUntil(() => controller.getSnapshot().status === 'expired');
    expect(controller.getSnapshot().status).toBe('expired');

    connected = true;
    controller.notifyConnectionAvailable('connection-a');
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(fixtureBackend.executeSessionActionCallback).not.toHaveBeenCalled();
    controller.close();
  });

  it('ends pending cancellation when the named connection is removed', async () => {
    const native = new FakeNativeAdapter();
    const fixtureBackend = backend();
    let exists = true;
    let connected = true;
    const controller = new SessionBrowserAuthController({
      nativeAdapter: native,
      hasConnection: () => exists,
      getBackendForConnection: () =>
        exists && connected ? fixtureBackend : null,
      now: () => Date.parse('2029-01-01T00:00:00Z'),
    });
    await controller.start({
      connectionId: 'connection-a',
      sessionId: 'session-a',
      element: element(),
    });
    connected = false;
    await controller.cancel();
    expect(controller.getSnapshot().status).toBe('awaiting_reconnect');

    exists = false;
    await controller.notifyConnectionRemoved('connection-a');
    expect(controller.getSnapshot().status).toBe('canceled');

    exists = true;
    connected = true;
    controller.notifyConnectionAvailable('connection-a');
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(
      fixtureBackend.executeSessionAction.mock.calls.filter(
        ([params]: [any]) => params.actionId === 'cancel'
      )
    ).toHaveLength(0);
    expect(fixtureBackend.executeSessionActionCallback).not.toHaveBeenCalled();
    controller.close();
  });

  it('drops all flow state when the controller closes', async () => {
    const native = new FakeNativeAdapter();
    const fixtureBackend = backend();
    const controller = new SessionBrowserAuthController({
      nativeAdapter: native,
      hasConnection: () => true,
      getBackendForConnection: () => fixtureBackend,
      now: () => Date.parse('2029-01-01T00:00:00Z'),
    });
    await controller.start({
      connectionId: 'connection-a',
      sessionId: 'session-a',
      element: element(),
    });

    controller.close();

    expect(controller.getSnapshot()).toEqual({
      status: 'idle',
      flowId: null,
      connectionId: null,
      sessionId: null,
      elementId: null,
      label: null,
      expiresAt: null,
      errorCode: null,
      message: null,
      canCancel: false,
      waitingForConnection: false,
    });
    expect(native.listener).toBeNull();
  });
});
