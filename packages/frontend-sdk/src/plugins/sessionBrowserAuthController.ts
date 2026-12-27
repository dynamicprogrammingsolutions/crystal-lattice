import type { AgentBackend } from '../backend/backend';
import type {
  ExecuteActionResponse,
  ExecuteActionResponseOk,
} from '../types/plugins';
import { extractByPath } from '../utils/uiSchema';
import { SimpleSubscribable } from '../util/subscribable';
import type {
  ApplicationBrowserAuthElement,
  SessionBrowserAuthActionBinding,
  SessionBrowserAuthElement,
  SessionBrowserAuthLoopbackReceiver,
  SessionBrowserAuthPresentation,
} from './sessionBrowserAuth';

export type SessionBrowserAuthNativeEvent =
  | { type: 'callback_ready'; flowId: string }
  | { type: 'canceled'; flowId: string }
  | { type: 'failed'; flowId: string };

export interface SessionBrowserAuthNativeAvailability {
  available: boolean;
  reason?: string;
}

export interface PreparedSessionBrowserAuthReceiver {
  flowId: string;
  redirectUri: string;
}

export interface SessionBrowserAuthNativeAdapter {
  getAvailability(): SessionBrowserAuthNativeAvailability;
  prepare(options: {
    receiver: SessionBrowserAuthLoopbackReceiver;
  }): Promise<PreparedSessionBrowserAuthReceiver>;
  present(options: {
    flowId: string;
    authorizationUrl: string;
    presentation: SessionBrowserAuthPresentation;
  }): Promise<void>;
  consumeCallback(flowId: string): Promise<{ redirectUrl: string } | null>;
  close(flowId: string): Promise<void>;
  subscribe(
    listener: (event: SessionBrowserAuthNativeEvent) => void
  ): () => void;
}

export type SessionBrowserAuthFlowStatus =
  | 'idle'
  | 'preparing'
  | 'starting'
  | 'presenting'
  | 'pending'
  | 'forwarding'
  | 'awaiting_reconnect'
  | 'authenticated'
  | 'failed'
  | 'canceled'
  | 'expired';

export interface SessionBrowserAuthFlowSnapshot {
  status: SessionBrowserAuthFlowStatus;
  flowId: string | null;
  connectionId: string | null;
  sessionId: string | null;
  elementId: string | null;
  label: string | null;
  expiresAt: string | null;
  errorCode: string | null;
  message: string | null;
  canCancel: boolean;
  waitingForConnection: boolean;
}

export type StartSessionBrowserAuthOptions = { connectionId: string } & (
  | { sessionId: string; element: SessionBrowserAuthElement }
  | { sessionId: null; element: ApplicationBrowserAuthElement }
);

export interface SessionBrowserAuthControllerOptions {
  nativeAdapter: SessionBrowserAuthNativeAdapter;
  hasConnection: (connectionId: string) => boolean;
  getBackendForConnection: (connectionId: string) => AgentBackend | null;
  now?: () => number;
  setTimer?: (callback: () => void, delayMs: number) => unknown;
  clearTimer?: (handle: unknown) => void;
}

interface ActiveBrowserAuthFlow {
  flowId: string | null;
  connectionId: string;
  sessionId: string | null;
  element: SessionBrowserAuthElement | ApplicationBrowserAuthElement;
  loginId: string | null;
  expiresAt: string | null;
  expiresAtMs: number | null;
  pendingCallbackUrl: string | null;
  callbackWorkInFlight: boolean;
  pendingCancel: boolean;
  cancelSent: boolean;
  cancelNeedsReconcile: boolean;
}

const IDLE_SNAPSHOT: SessionBrowserAuthFlowSnapshot = {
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
};

const MAX_TIMER_DELAY_MS = 2_147_000_000;

function fixedMessage(
  status: SessionBrowserAuthFlowStatus,
  errorCode: string | null
): string | null {
  if (status === 'preparing') return 'Preparing secure browser login…';
  if (status === 'starting') return 'Starting browser login…';
  if (status === 'presenting') return 'Opening the system browser…';
  if (status === 'pending') return 'Complete sign-in in the system browser.';
  if (status === 'forwarding') return 'Finishing browser login…';
  if (status === 'awaiting_reconnect') {
    return 'Reconnect to the same server before this login expires.';
  }
  if (status === 'authenticated') return 'Browser login completed.';
  if (status === 'canceled') return 'Browser login canceled.';
  if (status === 'expired') return 'Browser login expired.';
  if (status === 'failed') {
    if (errorCode === 'access_denied') {
      return 'Sign-in was canceled or access was denied. Try again with an account that has access.';
    }
    if (errorCode === 'native_unavailable') {
      return 'Browser login is not available on this device build. Use device code.';
    }
    if (errorCode === 'unknown_connection') {
      return 'The login connection is no longer available.';
    }
    return 'Browser login could not be completed. Use device code or try again.';
  }
  return null;
}

function terminalStatus(status: SessionBrowserAuthFlowStatus): boolean {
  return (
    status === 'authenticated' ||
    status === 'failed' ||
    status === 'canceled' ||
    status === 'expired'
  );
}

function safeResponseResult(
  response: ExecuteActionResponse
): Record<string, any> | null {
  if (!response || response.status !== 'ok') {
    return null;
  }
  const result = (response as ExecuteActionResponseOk).result;
  return result && typeof result === 'object' ? result : {};
}

export class UnavailableSessionBrowserAuthNativeAdapter
  implements SessionBrowserAuthNativeAdapter
{
  getAvailability(): SessionBrowserAuthNativeAvailability {
    return {
      available: false,
      reason: 'Browser login requires a native system-browser adapter.',
    };
  }

  async prepare(): Promise<PreparedSessionBrowserAuthReceiver> {
    throw new Error('native_adapter_unavailable');
  }

  async present(): Promise<void> {
    throw new Error('native_adapter_unavailable');
  }

  async consumeCallback(): Promise<null> {
    return null;
  }

  async close(): Promise<void> {}

  subscribe(): () => void {
    return () => {};
  }
}

export class SessionBrowserAuthController extends SimpleSubscribable<SessionBrowserAuthFlowSnapshot> {
  private readonly nativeAdapter: SessionBrowserAuthNativeAdapter;
  private readonly hasConnection: (connectionId: string) => boolean;
  private readonly getBackendForConnection: (
    connectionId: string
  ) => AgentBackend | null;
  private readonly now: () => number;
  private readonly setTimer: (callback: () => void, delayMs: number) => unknown;
  private readonly clearTimer: (handle: unknown) => void;
  private readonly unsubscribeNative: () => void;
  private flow: ActiveBrowserAuthFlow | null = null;
  private pollTimer: unknown = null;
  private expiryTimer: unknown = null;
  private closed = false;

  constructor(options: SessionBrowserAuthControllerOptions) {
    super(IDLE_SNAPSHOT);
    this.nativeAdapter = options.nativeAdapter;
    this.hasConnection = options.hasConnection;
    this.getBackendForConnection = options.getBackendForConnection;
    this.now = options.now ?? (() => Date.now());
    this.setTimer =
      options.setTimer ??
      ((callback, delayMs) => setTimeout(callback, delayMs));
    this.clearTimer =
      options.clearTimer ??
      ((handle) => clearTimeout(handle as ReturnType<typeof setTimeout>));
    this.unsubscribeNative = this.nativeAdapter.subscribe((event) => {
      void this.handleNativeEvent(event);
    });
  }

  getAvailability(): SessionBrowserAuthNativeAvailability {
    return this.nativeAdapter.getAvailability();
  }

  async start(
    options: StartSessionBrowserAuthOptions
  ): Promise<SessionBrowserAuthFlowSnapshot> {
    if (this.closed) {
      return this.getSnapshot();
    }
    if (this.flow) {
      await this.cancel();
      await this.retireCurrentFlow();
    }

    const availability = this.nativeAdapter.getAvailability();
    if (!availability.available) {
      this.setSnapshot({
        ...IDLE_SNAPSHOT,
        status: 'failed',
        connectionId: options.connectionId,
        sessionId: options.sessionId,
        elementId: options.element.id,
        label: options.element.label,
        errorCode: 'native_unavailable',
        message: fixedMessage('failed', 'native_unavailable'),
      });
      return this.getSnapshot();
    }
    if (!this.hasConnection(options.connectionId)) {
      this.setSnapshot({
        ...IDLE_SNAPSHOT,
        status: 'failed',
        connectionId: options.connectionId,
        sessionId: options.sessionId,
        elementId: options.element.id,
        label: options.element.label,
        errorCode: 'unknown_connection',
        message: fixedMessage('failed', 'unknown_connection'),
      });
      return this.getSnapshot();
    }
    if (!this.getBackendForConnection(options.connectionId)) {
      this.setSnapshot({
        ...IDLE_SNAPSHOT,
        status: 'failed',
        connectionId: options.connectionId,
        sessionId: options.sessionId,
        elementId: options.element.id,
        label: options.element.label,
        errorCode: 'connection_unavailable',
        message: fixedMessage('failed', 'connection_unavailable'),
      });
      return this.getSnapshot();
    }

    const flow: ActiveBrowserAuthFlow = {
      flowId: null,
      connectionId: options.connectionId,
      sessionId: options.sessionId,
      element: options.element,
      loginId: null,
      expiresAt: null,
      expiresAtMs: null,
      pendingCallbackUrl: null,
      callbackWorkInFlight: false,
      pendingCancel: false,
      cancelSent: false,
      cancelNeedsReconcile: false,
    };
    this.flow = flow;
    this.updateFlowSnapshot(flow, 'preparing');

    let prepared: PreparedSessionBrowserAuthReceiver;
    try {
      prepared = await this.nativeAdapter.prepare({
        receiver: options.element.loopback_receiver,
      });
    } catch {
      await this.failFlow(flow, 'receiver_prepare_failed');
      return this.getSnapshot();
    }
    if (!this.isCurrent(flow) || terminalStatus(this.getSnapshot().status)) {
      if (prepared.flowId) {
        await this.safeCloseNative(prepared.flowId);
      }
      return this.getSnapshot();
    }
    if (
      !prepared.flowId ||
      !this.redirectMatchesReceiver(
        prepared.redirectUri,
        options.element.loopback_receiver
      )
    ) {
      if (prepared.flowId) {
        await this.safeCloseNative(prepared.flowId);
      }
      await this.failFlow(flow, 'invalid_receiver_result');
      return this.getSnapshot();
    }

    flow.flowId = prepared.flowId;
    this.updateFlowSnapshot(flow, 'starting');
    const backend = this.getBackendForConnection(flow.connectionId);
    if (!backend) {
      await this.failFlow(flow, 'connection_unavailable');
      return this.getSnapshot();
    }

    const startInputs: Record<string, unknown> = {
      ...(flow.element.start.fixed_params ?? {}),
      [flow.element.loopback_receiver.redirect_uri_param]: prepared.redirectUri,
    };
    let startResponse: ExecuteActionResponse;
    try {
      startResponse = await this.executeAction(
        backend,
        flow,
        flow.element.start,
        startInputs
      );
    } catch {
      await this.failFlow(flow, 'start_transport_failed');
      return this.getSnapshot();
    }
    const startResult = safeResponseResult(startResponse);
    if (!this.isCurrent(flow) || terminalStatus(this.getSnapshot().status)) {
      const abandonedId = extractByPath(startResult ?? {}, flow.element.foreground.attempt_id_path);
      if (typeof abandonedId === 'string' && abandonedId) {
        await this.executeAttemptAction(backend, { ...flow, loginId: abandonedId }, flow.element.foreground.cancel).catch(() => {});
      }
      return this.getSnapshot();
    }
    if (!startResult) {
      await this.failFlow(flow, 'start_rejected');
      return this.getSnapshot();
    }
    if (
      extractByPath(startResult, flow.element.start.result_condition.path) !==
      flow.element.start.result_condition.eq
    ) {
      await this.failFlow(flow, 'unexpected_start_result');
      return this.getSnapshot();
    }

    const loginId = extractByPath(
      startResult,
      flow.element.foreground.attempt_id_path
    );
    const state = extractByPath(
      startResult,
      flow.element.foreground.state_path
    );
    const expiresAt = extractByPath(
      startResult,
      flow.element.foreground.expires_at_path
    );
    const authorizationUrl = extractByPath(
      startResult,
      flow.element.authorization_url_path
    );
    const expiresAtMs =
      typeof expiresAt === 'string' ? Date.parse(expiresAt) : Number.NaN;
    if (
      typeof loginId !== 'string' ||
      !loginId ||
      typeof state !== 'string' ||
      !flow.element.foreground.pending_states.includes(state) ||
      typeof expiresAt !== 'string' ||
      !Number.isFinite(expiresAtMs) ||
      expiresAtMs <= this.now() ||
      typeof authorizationUrl !== 'string' ||
      !authorizationUrl
    ) {
      await this.failFlow(flow, 'invalid_start_result', true);
      return this.getSnapshot();
    }

    flow.loginId = loginId;
    flow.expiresAt = expiresAt;
    flow.expiresAtMs = expiresAtMs;
    this.scheduleExpiry(flow);
    this.updateFlowSnapshot(flow, 'presenting');
    try {
      await this.nativeAdapter.present({
        flowId: flow.flowId,
        authorizationUrl,
        presentation: flow.element.presentation,
      });
    } catch {
      await this.failFlow(flow, 'presentation_failed', true);
      return this.getSnapshot();
    }
    if (this.isCurrent(flow) && this.getSnapshot().status === 'presenting') {
      this.updateFlowSnapshot(flow, 'pending');
      this.schedulePoll(flow);
    }
    return this.getSnapshot();
  }

  async cancel(): Promise<void> {
    const flow = this.flow;
    if (!flow || terminalStatus(this.getSnapshot().status)) {
      return;
    }
    this.clearPollTimer();
    flow.pendingCallbackUrl = null;
    flow.pendingCancel = Boolean(flow.loginId);
    if (flow.flowId) {
      await this.safeCloseNative(flow.flowId);
    }
    if (!flow.pendingCancel) {
      this.clearTimers();
      this.updateFlowSnapshot(flow, 'canceled');
      return;
    }
    this.updateFlowSnapshot(
      flow,
      this.getBackendForConnection(flow.connectionId)
        ? 'pending'
        : 'awaiting_reconnect'
    );
    await this.flushPendingCancel(flow);
  }

  dismiss(): void {
    if (!terminalStatus(this.getSnapshot().status)) {
      return;
    }
    void this.retireCurrentFlow();
  }

  notifyConnectionUnavailable(connectionId: string): void {
    const flow = this.flow;
    if (
      !flow ||
      flow.connectionId !== connectionId ||
      terminalStatus(this.getSnapshot().status)
    ) {
      return;
    }
    this.clearPollTimer();
    this.updateFlowSnapshot(flow, 'awaiting_reconnect');
  }

  async notifyConnectionRemoved(connectionId: string): Promise<void> {
    const flow = this.flow;
    if (!flow || flow.connectionId !== connectionId) {
      return;
    }
    const active = !terminalStatus(this.getSnapshot().status);
    flow.pendingCallbackUrl = null;
    flow.pendingCancel = false;
    flow.cancelNeedsReconcile = false;
    this.clearTimers();
    if (active) this.updateFlowSnapshot(flow, 'canceled');
    if (flow.flowId) await this.safeCloseNative(flow.flowId);
    const backend = this.getBackendForConnection(connectionId);
    if (active && flow.loginId && backend && flow.element.ui_type === 'application_browser_auth') {
      await this.executeAttemptAction(backend, flow, flow.element.foreground.cancel).catch(() => {});
    }
  }

  notifyConnectionAvailable(connectionId: string): void {
    const flow = this.flow;
    if (!flow || flow.connectionId !== connectionId) {
      return;
    }
    if (!this.hasConnection(connectionId)) {
      void this.notifyConnectionRemoved(connectionId);
      return;
    }
    if (this.isExpired(flow)) {
      void this.expireFlow(flow);
      return;
    }
    if (terminalStatus(this.getSnapshot().status)) return;
    if (flow.pendingCancel) {
      void this.flushPendingCancel(flow);
      return;
    }
    if (flow.pendingCallbackUrl) {
      void this.resumePendingCallback(flow);
      return;
    }
    if (this.getSnapshot().status === 'awaiting_reconnect') {
      void this.pollStatus(flow);
    }
  }

  close(): void {
    if (this.closed) {
      return;
    }
    this.closed = true;
    this.unsubscribeNative();
    const flow = this.flow;
    this.clearTimers();
    if (flow?.flowId) {
      void this.safeCloseNative(flow.flowId);
    }
    if (flow?.loginId && !terminalStatus(this.getSnapshot().status)) {
      const backend = this.getBackendForConnection(flow.connectionId);
      if (backend) {
        void this.executeAttemptAction(
          backend,
          flow,
          flow.element.foreground.cancel
        ).catch(() => {});
      }
    }
    if (flow) {
      flow.pendingCallbackUrl = null;
    }
    this.flow = null;
    this.setSnapshot(IDLE_SNAPSHOT);
  }

  private async handleNativeEvent(
    event: SessionBrowserAuthNativeEvent
  ): Promise<void> {
    const flow = this.flow;
    if (!flow || flow.flowId !== event.flowId || this.isExpired(flow)) {
      return;
    }
    if (event.type === 'canceled') {
      await this.cancel();
      return;
    }
    if (event.type === 'failed') {
      await this.failFlow(flow, 'native_failed', true);
      return;
    }
    if (
      terminalStatus(this.getSnapshot().status) ||
      flow.pendingCallbackUrl !== null ||
      flow.callbackWorkInFlight
    ) {
      return;
    }

    flow.callbackWorkInFlight = true;
    try {
      this.clearPollTimer();
      let callback: { redirectUrl: string } | null = null;
      try {
        callback = await this.nativeAdapter.consumeCallback(event.flowId);
      } catch {
        await this.failFlow(flow, 'callback_consume_failed', true);
        return;
      }
      await this.safeCloseNative(event.flowId);
      if (!this.isCurrent(flow) || flow.pendingCancel || terminalStatus(this.getSnapshot().status)) return;
      if (!callback?.redirectUrl) {
        await this.failFlow(flow, 'callback_unavailable', true);
        return;
      }
      flow.pendingCallbackUrl = callback.redirectUrl;
      this.updateFlowSnapshot(flow, 'forwarding');
      await this.forwardPendingCallback(flow);
    } finally {
      flow.callbackWorkInFlight = false;
    }
  }

  private async resumePendingCallback(
    flow: ActiveBrowserAuthFlow
  ): Promise<void> {
    if (
      !this.isCurrent(flow) ||
      !flow.pendingCallbackUrl ||
      flow.callbackWorkInFlight
    ) {
      return;
    }
    flow.callbackWorkInFlight = true;
    try {
      await this.reconcileThenForward(flow);
    } finally {
      flow.callbackWorkInFlight = false;
    }
  }

  private async forwardPendingCallback(
    flow: ActiveBrowserAuthFlow
  ): Promise<void> {
    if (!this.isCurrent(flow) || !flow.pendingCallbackUrl) {
      return;
    }
    if (this.isExpired(flow)) {
      await this.expireFlow(flow);
      return;
    }
    const backend = this.getBackendForConnection(flow.connectionId);
    if (!backend) {
      this.updateFlowSnapshot(flow, 'awaiting_reconnect');
      return;
    }

    try {
      let response: ExecuteActionResponse;
      if (flow.element.ui_type === 'application_browser_auth') {
        response = await backend.executeAction({
          pluginId: flow.element.callback.plugin,
          actionId: flow.element.callback.action_id,
          inputs: { login_id: flow.loginId, redirect_url: flow.pendingCallbackUrl },
        });
      } else {
        if (!flow.sessionId || !backend.executeSessionActionCallback) {
          this.updateFlowSnapshot(flow, 'awaiting_reconnect');
          return;
        }
        response = await backend.executeSessionActionCallback({
          sessionId: flow.sessionId,
          pluginId: flow.element.callback.plugin,
          callbackElementId: flow.element.callback.element_id,
          redirectUrl: flow.pendingCallbackUrl,
        });
      }
      if (!this.isCurrent(flow) || flow.pendingCancel || terminalStatus(this.getSnapshot().status)) return;
      const result = safeResponseResult(response);
      if (!result) {
        await this.reconcileAfterCallbackRejection(flow);
        return;
      }
      flow.pendingCallbackUrl = null;
      await this.applyActionResult(flow, result);
    } catch {
      if (this.isCurrent(flow)) {
        this.updateFlowSnapshot(flow, 'awaiting_reconnect');
      }
    }
  }

  private async reconcileAfterCallbackRejection(
    flow: ActiveBrowserAuthFlow
  ): Promise<void> {
    const status = await this.fetchStatus(flow);
    if (!this.isCurrent(flow)) {
      return;
    }
    if (status.kind === 'terminal') {
      flow.pendingCallbackUrl = null;
      await this.finishFlow(flow, status.status);
      return;
    }
    if (status.kind === 'pending') {
      flow.pendingCallbackUrl = null;
      await this.failFlow(flow, 'callback_rejected', true);
      return;
    }
    this.updateFlowSnapshot(flow, 'awaiting_reconnect');
  }

  private async reconcileThenForward(
    flow: ActiveBrowserAuthFlow
  ): Promise<void> {
    if (!this.isCurrent(flow) || !flow.pendingCallbackUrl) {
      return;
    }
    const status = await this.fetchStatus(flow);
    if (!this.isCurrent(flow)) {
      return;
    }
    if (status.kind === 'terminal') {
      flow.pendingCallbackUrl = null;
      await this.finishFlow(flow, status.status);
      return;
    }
    if (status.kind === 'pending') {
      this.updateFlowSnapshot(flow, 'forwarding');
      await this.forwardPendingCallback(flow);
      return;
    }
    this.updateFlowSnapshot(flow, 'awaiting_reconnect');
  }

  private async pollStatus(flow: ActiveBrowserAuthFlow): Promise<void> {
    if (
      !this.isCurrent(flow) ||
      terminalStatus(this.getSnapshot().status) ||
      flow.pendingCancel
    ) {
      return;
    }
    if (this.isExpired(flow)) {
      await this.expireFlow(flow);
      return;
    }
    const status = await this.fetchStatus(flow);
    if (!this.isCurrent(flow)) {
      return;
    }
    if (status.kind === 'terminal') {
      await this.finishFlow(flow, status.status);
      return;
    }
    if (status.kind === 'pending') {
      this.updateFlowSnapshot(flow, 'pending');
      this.schedulePoll(flow);
      return;
    }
    this.updateFlowSnapshot(flow, 'awaiting_reconnect');
  }

  private async fetchStatus(
    flow: ActiveBrowserAuthFlow
  ): Promise<
    | { kind: 'pending' }
    | { kind: 'terminal'; status: SessionBrowserAuthFlowStatus }
    | { kind: 'unavailable' }
  > {
    const backend = this.getBackendForConnection(flow.connectionId);
    if (!backend || !flow.loginId) {
      return { kind: 'unavailable' };
    }
    try {
      const response = await this.executeAttemptAction(
        backend,
        flow,
        flow.element.foreground.status
      );
      const result = safeResponseResult(response);
      if (!result) {
        return { kind: 'unavailable' };
      }
      return this.classifyResult(flow, result);
    } catch {
      return { kind: 'unavailable' };
    }
  }

  private async applyActionResult(
    flow: ActiveBrowserAuthFlow,
    result: Record<string, any>
  ): Promise<void> {
    const classified = this.classifyResult(flow, result);
    if (classified.kind === 'terminal') {
      const denied = classified.status === 'failed' && result.auth_status?.error === 'access_denied';
      await this.finishFlow(flow, classified.status, denied ? 'access_denied' : null);
      return;
    }
    if (classified.kind === 'pending') {
      this.updateFlowSnapshot(flow, 'pending');
      this.schedulePoll(flow);
      return;
    }
    await this.failFlow(flow, 'invalid_status_result');
  }

  private classifyResult(
    flow: ActiveBrowserAuthFlow,
    result: Record<string, any>
  ):
    | { kind: 'pending' }
    | { kind: 'terminal'; status: SessionBrowserAuthFlowStatus }
    | { kind: 'unavailable' } {
    const state = extractByPath(result, flow.element.foreground.state_path);
    if (typeof state !== 'string') {
      return { kind: 'unavailable' };
    }
    const foreground = flow.element.foreground;
    if (foreground.pending_states.includes(state)) {
      return { kind: 'pending' };
    }
    if (foreground.success_states.includes(state)) {
      return { kind: 'terminal', status: 'authenticated' };
    }
    if (foreground.failure_states.includes(state)) {
      return { kind: 'terminal', status: 'failed' };
    }
    if (foreground.cancelled_states.includes(state)) {
      return { kind: 'terminal', status: 'canceled' };
    }
    if (foreground.expired_states.includes(state)) {
      return { kind: 'terminal', status: 'expired' };
    }
    return { kind: 'unavailable' };
  }

  private async flushPendingCancel(flow: ActiveBrowserAuthFlow): Promise<void> {
    if (
      !this.isCurrent(flow) ||
      !flow.pendingCancel ||
      flow.cancelSent ||
      !flow.loginId
    ) {
      return;
    }
    const backend = this.getBackendForConnection(flow.connectionId);
    if (!backend) {
      this.updateFlowSnapshot(flow, 'awaiting_reconnect');
      return;
    }
    flow.cancelSent = true;
    if (flow.cancelNeedsReconcile) {
      const status = await this.fetchStatus(flow);
      if (!this.isCurrent(flow) || !flow.pendingCancel) {
        return;
      }
      if (status.kind === 'terminal') {
        flow.cancelSent = false;
        flow.pendingCancel = false;
        flow.cancelNeedsReconcile = false;
        await this.finishFlow(flow, status.status);
        return;
      }
      if (status.kind === 'unavailable') {
        flow.cancelSent = false;
        this.updateFlowSnapshot(flow, 'awaiting_reconnect');
        return;
      }
      flow.cancelNeedsReconcile = false;
    }
    try {
      const response = await this.executeAttemptAction(
        backend,
        flow,
        flow.element.foreground.cancel
      );
      if (!this.isCurrent(flow) || !flow.pendingCancel) {
        return;
      }
      flow.cancelSent = false;
      const result = safeResponseResult(response);
      if (!result) {
        flow.cancelNeedsReconcile = true;
        this.updateFlowSnapshot(flow, 'awaiting_reconnect');
        return;
      }
      const classified = this.classifyResult(flow, result);
      if (classified.kind === 'terminal') {
        flow.pendingCancel = false;
        flow.cancelNeedsReconcile = false;
        await this.finishFlow(flow, classified.status);
        return;
      }
      if (classified.kind === 'pending') {
        flow.pendingCancel = false;
        flow.cancelNeedsReconcile = false;
        this.updateFlowSnapshot(flow, 'pending');
        this.schedulePoll(flow);
        return;
      }
      flow.cancelNeedsReconcile = true;
      this.updateFlowSnapshot(flow, 'awaiting_reconnect');
    } catch {
      flow.cancelSent = false;
      flow.cancelNeedsReconcile = true;
      if (this.isCurrent(flow) && flow.pendingCancel) {
        this.updateFlowSnapshot(flow, 'awaiting_reconnect');
      }
    }
  }

  private async executeAttemptAction(
    backend: AgentBackend,
    flow: ActiveBrowserAuthFlow,
    binding: SessionBrowserAuthElement['foreground']['status']
  ): Promise<ExecuteActionResponse> {
    return this.executeAction(backend, flow, binding, {
      [binding.attempt_param]: flow.loginId,
    });
  }

  private async executeAction(
    backend: AgentBackend,
    flow: ActiveBrowserAuthFlow,
    binding: SessionBrowserAuthActionBinding,
    inputs: Record<string, unknown>
  ): Promise<ExecuteActionResponse> {
    if (flow.element.ui_type === 'application_browser_auth') {
      return backend.executeAction({ pluginId: flow.element.plugin, actionId: binding.action_id, inputs });
    }
    if (!flow.sessionId || typeof backend.executeSessionAction !== 'function') {
      throw new Error('session_actions_unsupported');
    }
    return backend.executeSessionAction({
      sessionId: flow.sessionId,
      pluginId: binding.plugin ?? flow.element.plugin,
      actionId: binding.action_id,
      actionOwner: binding.action_owner,
      inputs,
    });
  }

  private schedulePoll(flow: ActiveBrowserAuthFlow): void {
    this.clearPollTimer();
    const delayMs = flow.element.foreground.poll_interval_seconds * 1000;
    this.pollTimer = this.setTimer(() => {
      this.pollTimer = null;
      void this.pollStatus(flow);
    }, delayMs);
  }

  private scheduleExpiry(flow: ActiveBrowserAuthFlow): void {
    if (this.expiryTimer !== null) {
      this.clearTimer(this.expiryTimer);
    }
    if (flow.expiresAtMs === null) {
      return;
    }
    this.expiryTimer = this.setTimer(() => {
      this.expiryTimer = null;
      if (this.isExpired(flow)) {
        void this.expireFlow(flow);
      } else {
        this.scheduleExpiry(flow);
      }
    }, Math.min(MAX_TIMER_DELAY_MS, Math.max(0, flow.expiresAtMs - this.now())));
  }

  private async expireFlow(flow: ActiveBrowserAuthFlow): Promise<void> {
    if (!this.isCurrent(flow)) {
      return;
    }
    if (terminalStatus(this.getSnapshot().status)) {
      flow.pendingCallbackUrl = null;
      flow.pendingCancel = false;
      flow.cancelNeedsReconcile = false;
      this.clearTimers();
      return;
    }
    flow.pendingCallbackUrl = null;
    flow.pendingCancel = false;
    flow.cancelNeedsReconcile = false;
    this.clearPollTimer();
    if (flow.flowId) {
      await this.safeCloseNative(flow.flowId);
    }
    this.updateFlowSnapshot(flow, 'expired');
  }

  private async finishFlow(
    flow: ActiveBrowserAuthFlow,
    status: SessionBrowserAuthFlowStatus,
    errorCode: string | null = null
  ): Promise<void> {
    if (!this.isCurrent(flow)) {
      return;
    }
    flow.pendingCallbackUrl = null;
    flow.pendingCancel = false;
    flow.cancelNeedsReconcile = false;
    this.clearTimers();
    if (flow.flowId) {
      await this.safeCloseNative(flow.flowId);
    }
    this.updateFlowSnapshot(flow, status, errorCode);
  }

  private async failFlow(
    flow: ActiveBrowserAuthFlow,
    errorCode: string,
    cancelBackend = false
  ): Promise<void> {
    if (!this.isCurrent(flow)) {
      return;
    }
    flow.pendingCallbackUrl = null;
    this.clearPollTimer();
    if (flow.flowId) {
      await this.safeCloseNative(flow.flowId);
    }
    if (cancelBackend && flow.loginId) {
      flow.pendingCancel = true;
      this.updateFlowSnapshot(
        flow,
        this.getBackendForConnection(flow.connectionId)
          ? 'pending'
          : 'awaiting_reconnect'
      );
      await this.flushPendingCancel(flow);
      return;
    }
    this.updateFlowSnapshot(flow, 'failed', errorCode);
  }

  private updateFlowSnapshot(
    flow: ActiveBrowserAuthFlow,
    status: SessionBrowserAuthFlowStatus,
    errorCode: string | null = null
  ): void {
    if (!this.isCurrent(flow)) {
      return;
    }
    this.setSnapshot({
      status,
      flowId: flow.flowId,
      connectionId: flow.connectionId,
      sessionId: flow.sessionId,
      elementId: flow.element.id,
      label: flow.element.label,
      expiresAt: flow.expiresAt,
      errorCode,
      message:
        flow.pendingCancel && status === 'awaiting_reconnect'
          ? 'Cancellation is pending. Reconnect to the same server before this login expires.'
          : flow.pendingCancel
          ? 'Canceling browser login…'
          : fixedMessage(status, errorCode),
      canCancel:
        !flow.pendingCancel && !terminalStatus(status) && Boolean(flow.loginId),
      waitingForConnection: status === 'awaiting_reconnect',
    });
  }

  private redirectMatchesReceiver(
    redirectUri: string,
    receiver: SessionBrowserAuthLoopbackReceiver
  ): boolean {
    return receiver.ports.some(
      (port) =>
        redirectUri ===
        `http://${receiver.advertised_host}:${port}${receiver.path}`
    );
  }

  private isCurrent(flow: ActiveBrowserAuthFlow): boolean {
    return this.flow === flow && !this.closed;
  }

  private isExpired(flow: ActiveBrowserAuthFlow): boolean {
    return flow.expiresAtMs !== null && this.now() >= flow.expiresAtMs;
  }

  private clearPollTimer(): void {
    if (this.pollTimer !== null) {
      this.clearTimer(this.pollTimer);
      this.pollTimer = null;
    }
  }

  private clearTimers(): void {
    this.clearPollTimer();
    if (this.expiryTimer !== null) {
      this.clearTimer(this.expiryTimer);
      this.expiryTimer = null;
    }
  }

  private async safeCloseNative(flowId: string): Promise<void> {
    try {
      await this.nativeAdapter.close(flowId);
    } catch {}
  }

  private async retireCurrentFlow(): Promise<void> {
    const flow = this.flow;
    this.clearTimers();
    if (flow?.flowId) {
      await this.safeCloseNative(flow.flowId);
    }
    if (flow) {
      flow.pendingCallbackUrl = null;
    }
    this.flow = null;
    this.setSnapshot(IDLE_SNAPSHOT);
  }
}
