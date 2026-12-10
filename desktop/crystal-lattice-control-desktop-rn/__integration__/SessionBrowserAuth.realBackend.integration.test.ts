import http from 'node:http';

import {
  buildApplicationActionsByKey,
  FetchTransport,
  normalizeSessionBrowserAuthElements,
  RestAgentBackend,
  SessionBrowserAuthController,
  type Transport,
  type SessionBrowserAuthNativeAdapter,
  type SessionBrowserAuthNativeEvent,
} from '@crystal-lattice/frontend-sdk';
import {
  startBackendServer,
  type StartedServer,
} from '../../../packages/frontend-sdk/src/integration/harness';

interface StartedDesktopComponentBackend extends StartedServer {
  transport: Transport;
  backend: RestAgentBackend;
}

async function startDesktopComponentBackend(
  options: Parameters<typeof startBackendServer>[0],
): Promise<StartedDesktopComponentBackend> {
  const started = await startBackendServer(options);
  const transport = new FetchTransport({ baseUrl: started.baseUrl });
  const backend = new RestAgentBackend({ transport });
  return { ...started, transport, backend };
}

function jwt(payload: Record<string, unknown>): string {
  const encode = (value: Record<string, unknown>) =>
    Buffer.from(JSON.stringify(value)).toString('base64url');
  return `${encode({ alg: 'none', typ: 'JWT' })}.${encode(payload)}.sig`;
}

async function startOAuthFixture() {
  const tokenRequests: Array<Record<string, string>> = [];
  const server = http.createServer((request, response) => {
    if (request.method !== 'POST' || request.url !== '/oauth/token') {
      response.writeHead(404).end();
      return;
    }
    const chunks: Buffer[] = [];
    request.on('data', chunk => chunks.push(Buffer.from(chunk)));
    request.on('end', () => {
      const form = new URLSearchParams(Buffer.concat(chunks).toString('utf8'));
      tokenRequests.push(Object.fromEntries(form.entries()));
      const body = JSON.stringify({
        id_token: jwt({
          'https://api.openai.com/auth': {
            chatgpt_account_id: 'acct-desktop-fixture',
            chatgpt_plan_type: 'plus',
            email: 'desktop@example.test',
          },
        }),
        access_token: 'desktop-access-fixture',
        refresh_token: 'desktop-refresh-fixture',
        token_type: 'Bearer',
        expires_in: 3600,
      });
      response.writeHead(200, {
        'Content-Type': 'application/json',
        'Content-Length': Buffer.byteLength(body),
      });
      response.end(body);
    });
  });
  await new Promise<void>(resolve => {
    server.listen(0, '127.0.0.1', resolve);
  });
  const address = server.address();
  if (!address || typeof address === 'string') {
    throw new Error('OAuth fixture did not bind');
  }
  return {
    issuer: `http://127.0.0.1:${address.port}`,
    tokenRequests,
    stop: async () =>
      await new Promise<void>((resolve, reject) => {
        server.close(error => (error ? reject(error) : resolve()));
      }),
  };
}

class DesktopFixtureNativeAdapter implements SessionBrowserAuthNativeAdapter {
  listener: ((event: SessionBrowserAuthNativeEvent) => void) | null = null;
  authorizationUrl: string | null = null;
  callbackUrl: string | null = null;
  prepared = false;

  getAvailability() {
    return { available: true };
  }

  async prepare() {
    this.prepared = true;
    return {
      flowId: 'desktop-fixture-flow',
      redirectUri: 'http://localhost:1455/auth/callback',
    };
  }

  async present(
    options: Parameters<SessionBrowserAuthNativeAdapter['present']>[0],
  ) {
    expect(this.prepared).toBe(true);
    expect(options.presentation.macos).toEqual({
      kind: 'default_system_browser',
    });
    this.authorizationUrl = options.authorizationUrl;
  }

  async consumeCallback() {
    return this.callbackUrl ? { redirectUrl: this.callbackUrl } : null;
  }

  async close() {}

  subscribe(listener: (event: SessionBrowserAuthNativeEvent) => void) {
    this.listener = listener;
    return () => {
      this.listener = null;
    };
  }

  complete(callbackUrl: string) {
    this.callbackUrl = callbackUrl;
    this.listener?.({
      type: 'callback_ready',
      flowId: 'desktop-fixture-flow',
    });
  }
}

async function waitFor(
  condition: () => boolean,
  timeoutMs = 10_000,
): Promise<void> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (condition()) return;
    await new Promise(resolve => setTimeout(resolve, 20));
  }
  throw new Error('condition not reached');
}

describe('desktop browser auth through production RestAgentBackend', () => {
  let started: StartedDesktopComponentBackend | null = null;
  let oauth: Awaited<ReturnType<typeof startOAuthFixture>> | null = null;

  afterEach(async () => {
    if (started) {
      await started.stop();
      started = null;
    }
    if (oauth) {
      await oauth.stop();
      oauth = null;
    }
  });

  it('discovers macOS presentation and completes the public callback-element route', async () => {
    oauth = await startOAuthFixture();
    started = await startDesktopComponentBackend({
      config: {
        providers: {
          openai: {
            provider: 'openai_responses',
            provider_transport: 'requests',
            api_key: 'fixture-key',
            model: 'gpt-5',
            auth_mode: 'auto',
            chatgpt_base_url: 'https://chatgpt.example.test/backend-api/codex',
          },
        },
        plugins: [
          'path:${env:BUILTIN_PLUGINS}/chatgpt-auth-app',
          'path:${env:BUILTIN_PLUGINS}/openai_responses',
        ],
        agents: {
          default: {
            provider: 'openai',
          },
        },
        application: {
          chatgpt_auth: {
            issuer: oauth.issuer,
            authorize_endpoint: `${oauth.issuer}/oauth/authorize`,
            token_exchange_endpoint: `${oauth.issuer}/oauth/token`,
            login_timeout_seconds: 60,
            http_timeout_seconds: 5,
          },
        },
      },
      startupTimeoutMs: 60_000,
    });
    const backend = started.backend;
    const created = await backend.createSession({ agentId: 'default' });
    const sessionId = created.session.session_id;
    const [actions, elements] = await Promise.all([
      backend.listApplicationActions(),
      backend.getSessionApplicationUiSchema(sessionId),
    ]);
    const normalized = normalizeSessionBrowserAuthElements({
      elements,
      actionsByKey: buildApplicationActionsByKey(actions),
      context: {
        session_id: sessionId,
        metadata: {},
      },
    });
    expect(normalized.diagnostics).toEqual([]);
    expect(normalized.elements).toHaveLength(1);
    expect(normalized.elements[0].presentation.macos).toEqual({
      kind: 'default_system_browser',
    });

    const native = new DesktopFixtureNativeAdapter();
    const controller = new SessionBrowserAuthController({
      nativeAdapter: native,
      hasConnection: connectionId => connectionId === 'desktop-direct',
      getBackendForConnection: connectionId =>
        connectionId === 'desktop-direct' ? backend : null,
    });
    await controller.start({
      connectionId: 'desktop-direct',
      sessionId,
      element: normalized.elements[0],
    });
    expect(controller.getSnapshot().status).toBe('pending');
    expect(native.authorizationUrl).toBeTruthy();

    const authorization = new URL(native.authorizationUrl!);
    const state = authorization.searchParams.get('state');
    expect(state).toBeTruthy();
    expect(authorization.searchParams.get('redirect_uri')).toBe(
      'http://localhost:1455/auth/callback',
    );
    native.complete(
      `http://localhost:1455/auth/callback?code=desktop-fixture-code&state=${state}`,
    );

    await waitFor(() => controller.getSnapshot().status === 'authenticated');
    expect(oauth.tokenRequests).toHaveLength(1);
    expect(oauth.tokenRequests[0]).toMatchObject({
      grant_type: 'authorization_code',
      code: 'desktop-fixture-code',
      redirect_uri: 'http://localhost:1455/auth/callback',
    });
    const publicSnapshot = JSON.stringify(controller.getSnapshot());
    expect(publicSnapshot).not.toContain('desktop-fixture-code');
    expect(publicSnapshot).not.toContain(state);
    expect(publicSnapshot).not.toContain('desktop-access-fixture');
    controller.close();
  }, 120_000);
});
