import http from "node:http";

import {
  buildApplicationActionsByKey,
  normalizeSessionBrowserAuthElements,
  resolveInvokedSessionBrowserAuthElement,
  SessionBrowserAuthController,
  type ActionDisplayInvokeUiElementAction,
  type SessionBrowserAuthNativeAdapter,
  type SessionBrowserAuthNativeEvent,
} from "@crystal-lattice/frontend-sdk";

import {
  createMobileComponentSession,
  startMobileComponentBackend,
  type StartedMobileComponentBackend,
} from "./support/mobileComponentBackend";

function jwt(payload: Record<string, unknown>): string {
  const encode = (value: Record<string, unknown>) =>
    Buffer.from(JSON.stringify(value)).toString("base64url");
  return `${encode({ alg: "none", typ: "JWT" })}.${encode(payload)}.sig`;
}

async function startOAuthFixture() {
  const tokenRequests: Array<Record<string, string>> = [];
  const server = http.createServer((request, response) => {
    if (request.method !== "POST" || request.url !== "/oauth/token") {
      response.writeHead(404).end();
      return;
    }
    const chunks: Buffer[] = [];
    request.on("data", (chunk) => chunks.push(Buffer.from(chunk)));
    request.on("end", () => {
      const form = new URLSearchParams(Buffer.concat(chunks).toString("utf8"));
      tokenRequests.push(Object.fromEntries(form.entries()));
      const body = JSON.stringify({
        id_token: jwt({
          "https://api.openai.com/auth": {
            chatgpt_account_id: "acct-fixture",
            chatgpt_plan_type: "plus",
            email: "fixture@example.test",
          },
        }),
        access_token: "access-fixture",
        refresh_token: "refresh-fixture",
        token_type: "Bearer",
        expires_in: 3600,
      });
      response.writeHead(200, {
        "Content-Type": "application/json",
        "Content-Length": Buffer.byteLength(body),
      });
      response.end(body);
    });
  });
  await new Promise<void>((resolve) => {
    server.listen(0, "127.0.0.1", resolve);
  });
  const address = server.address();
  if (!address || typeof address === "string") {
    throw new Error("OAuth fixture did not bind");
  }
  return {
    issuer: `http://127.0.0.1:${address.port}`,
    tokenRequests,
    stop: async () =>
      await new Promise<void>((resolve, reject) => {
        server.close((error) => (error ? reject(error) : resolve()));
      }),
  };
}

async function startAnthropicOAuthFixture() {
  const tokenRequests: Array<Record<string, unknown>> = [];
  const server = http.createServer((request, response) => {
    if (request.method !== "POST" || request.url !== "/v1/oauth/token") {
      response.writeHead(404).end();
      return;
    }
    const chunks: Buffer[] = [];
    request.on("data", (chunk) => chunks.push(Buffer.from(chunk)));
    request.on("end", () => {
      const payload = JSON.parse(
        Buffer.concat(chunks).toString("utf8"),
      ) as Record<string, unknown>;
      tokenRequests.push(payload);
      const body = JSON.stringify({
        access_token: "anthropic-access-fixture",
        refresh_token: "anthropic-refresh-fixture",
        token_type: "Bearer",
        expires_in: 3600,
      });
      response.writeHead(200, {
        "Content-Type": "application/json",
        "Content-Length": Buffer.byteLength(body),
      });
      response.end(body);
    });
  });
  await new Promise<void>((resolve) => {
    server.listen(0, "127.0.0.1", resolve);
  });
  const address = server.address();
  if (!address || typeof address === "string") {
    throw new Error("Anthropic OAuth fixture did not bind");
  }
  return {
    issuer: `http://127.0.0.1:${address.port}`,
    tokenRequests,
    stop: async () =>
      await new Promise<void>((resolve, reject) => {
        server.close((error) => (error ? reject(error) : resolve()));
      }),
  };
}

class FixtureNativeAdapter implements SessionBrowserAuthNativeAdapter {
  listener: ((event: SessionBrowserAuthNativeEvent) => void) | null = null;
  authorizationUrl: string | null = null;
  callbackUrl: string | null = null;

  constructor(
    private readonly redirectUri = "http://localhost:1455/auth/callback",
  ) {}

  getAvailability() {
    return { available: true };
  }

  async prepare() {
    return {
      flowId: "fixture-flow",
      redirectUri: this.redirectUri,
    };
  }

  async present(options: { authorizationUrl: string }) {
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
    this.listener?.({ type: "callback_ready", flowId: "fixture-flow" });
  }
}

async function waitFor(
  condition: () => boolean,
  timeoutMs = 10_000,
): Promise<void> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (condition()) return;
    await new Promise((resolve) => setTimeout(resolve, 20));
  }
  throw new Error("condition not reached");
}

async function waitForAsync(
  condition: () => Promise<boolean>,
  timeoutMs = 10_000,
): Promise<void> {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    if (await condition()) return;
    await new Promise((resolve) => setTimeout(resolve, 20));
  }
  throw new Error("condition not reached");
}

describe("mobile browser auth through the production backend adapter", () => {
  let started: StartedMobileComponentBackend | null = null;
  let oauth: Awaited<ReturnType<typeof startOAuthFixture>> | null = null;
  let anthropicOAuth: Awaited<
    ReturnType<typeof startAnthropicOAuthFixture>
  > | null = null;

  afterEach(async () => {
    if (started) {
      await started.stop();
      started = null;
    }
    if (oauth) {
      await oauth.stop();
      oauth = null;
    }
    if (anthropicOAuth) {
      await anthropicOAuth.stop();
      anthropicOAuth = null;
    }
  });

  it("discovers, starts, and completes through RestAgentBackend and the callback element route", async () => {
    oauth = await startOAuthFixture();
    started = await startMobileComponentBackend({
      config: {
        providers: {
          openai: {
            provider: "openai_responses",
            provider_transport: "requests",
            api_key: "fixture-key",
            model: "gpt-5",
            auth_mode: "auto",
            chatgpt_base_url: "https://chatgpt.example.test/backend-api/codex",
          },
        },
        plugins: [
          "path:${env:BUILTIN_PLUGINS}/chatgpt-auth-app",
          "path:${env:BUILTIN_PLUGINS}/openai_responses",
        ],
        agents: {
          default: {
            provider: "openai",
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
    const sessionId = await createMobileComponentSession(backend);
    const actions = await backend.listApplicationActions();
    expect(
      actions.find(
        (action) =>
          action.plugin === "chatgpt_auth" &&
          action.id === "sync_auth_notification",
      )?.trigger,
    ).toEqual(["request_prepare", "request_error", "request_complete"]);
    await backend.appendMessage(sessionId, {
      role: "user",
      content: "Trigger the authentication-required lifecycle.",
    });
    await backend.patchSessionOverrides(sessionId, {
      auth_mode: "chatgpt",
    });
    await backend.send(sessionId);
    let notifications = await backend.listSessionNotifications!(sessionId);
    try {
      await waitForAsync(async () => {
        notifications = await backend.listSessionNotifications!(sessionId);
        return notifications.length === 1;
      }, 30_000);
    } catch {
      const events = await backend.listEvents({ sessionId });
      throw new Error(
        `auth notification not published: ${JSON.stringify(events.events)}`,
      );
    }
    const invokeAction = notifications[0].display.actions?.find(
      (action): action is ActionDisplayInvokeUiElementAction =>
        action.kind === "invoke_ui_element",
    );
    expect(invokeAction).toMatchObject({
      plugin: "chatgpt_auth",
      element_id: "chatgpt_auth_browser_login",
      ui_type: "session_browser_auth",
    });

    const elements = await backend.getSessionApplicationUiSchema(sessionId);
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
    const invokedElement = resolveInvokedSessionBrowserAuthElement(
      invokeAction!,
      normalized.elements,
    );
    expect(invokedElement).not.toBeNull();

    const native = new FixtureNativeAdapter();
    const controller = new SessionBrowserAuthController({
      nativeAdapter: native,
      hasConnection: (connectionId) => connectionId === "direct-fixture",
      getBackendForConnection: (connectionId) =>
        connectionId === "direct-fixture" ? backend : null,
    });
    await controller.start({
      connectionId: "direct-fixture",
      sessionId,
      element: invokedElement!,
    });
    expect(controller.getSnapshot().status).toBe("pending");
    expect(native.authorizationUrl).toBeTruthy();

    const authorization = new URL(native.authorizationUrl!);
    const state = authorization.searchParams.get("state");
    expect(state).toBeTruthy();
    expect(authorization.searchParams.get("redirect_uri")).toBe(
      "http://localhost:1455/auth/callback",
    );
    native.complete(
      `http://localhost:1455/auth/callback?code=fixture-code&state=${state}`,
    );

    await waitFor(() => controller.getSnapshot().status === "authenticated");
    expect(oauth.tokenRequests).toHaveLength(1);
    expect(oauth.tokenRequests[0]).toMatchObject({
      grant_type: "authorization_code",
      code: "fixture-code",
      redirect_uri: "http://localhost:1455/auth/callback",
    });
    const serialized = JSON.stringify(controller.getSnapshot());
    expect(serialized).not.toContain("fixture-code");
    expect(serialized).not.toContain(state);
    expect(serialized).not.toContain("access-fixture");
    await waitForAsync(async () => {
      notifications = await backend.listSessionNotifications!(sessionId);
      return notifications.length === 0;
    });
    controller.close();
  }, 120_000);

  it("completes Anthropic login through the contributed mobile browser-auth element", async () => {
    anthropicOAuth = await startAnthropicOAuthFixture();
    started = await startMobileComponentBackend({
      config: {
        providers: {
          anthropic: {
            provider: "anthropic",
            provider_transport: "requests",
            auth_mode: "oauth",
            base_url: "https://api.anthropic.com",
            model: "fixture-model",
          },
        },
        plugins: [
          "path:${env:BUILTIN_PLUGINS}/anthropic-compatible",
          "path:${env:BUILTIN_PLUGINS}/anthropic-auth-app",
        ],
        agents: {
          default: {
            provider: "anthropic",
          },
        },
        application: {
          anthropic_auth: {
            login_timeout_seconds: 60,
            fixture: {
              client_id: "fixture-client",
              scopes: ["scope:one"],
              authorize_endpoint: `${anthropicOAuth.issuer}/authorize`,
              token_endpoint: `${anthropicOAuth.issuer}/v1/oauth/token`,
              callback_port: 53692,
            },
          },
        },
      },
      startupTimeoutMs: 60_000,
    });
    const backend = started.backend;
    const sessionId = await createMobileComponentSession(backend);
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
    expect(normalized.elements[0]).toMatchObject({
      plugin: "anthropic_auth",
      id: "anthropic_browser_login",
      loopback_receiver: {
        ports: [53692],
        path: "/callback",
      },
    });

    const redirectUri = "http://localhost:53692/callback";
    const native = new FixtureNativeAdapter(redirectUri);
    const controller = new SessionBrowserAuthController({
      nativeAdapter: native,
      hasConnection: (connectionId) => connectionId === "direct-fixture",
      getBackendForConnection: (connectionId) =>
        connectionId === "direct-fixture" ? backend : null,
    });
    await controller.start({
      connectionId: "direct-fixture",
      sessionId,
      element: normalized.elements[0],
    });
    expect(controller.getSnapshot().status).toBe("pending");
    expect(native.authorizationUrl).toBeTruthy();

    const authorization = new URL(native.authorizationUrl!);
    const state = authorization.searchParams.get("state");
    expect(state).toBeTruthy();
    expect(authorization.searchParams.get("redirect_uri")).toBe(redirectUri);
    native.complete(
      `${redirectUri}?code=anthropic-fixture-code&state=${state}`,
    );

    await waitFor(() => controller.getSnapshot().status === "authenticated");
    expect(anthropicOAuth.tokenRequests).toHaveLength(1);
    expect(anthropicOAuth.tokenRequests[0]).toMatchObject({
      grant_type: "authorization_code",
      client_id: "fixture-client",
      code: "anthropic-fixture-code",
      state,
      redirect_uri: redirectUri,
    });
    expect(anthropicOAuth.tokenRequests[0].code_verifier).toEqual(
      expect.any(String),
    );
    const serialized = JSON.stringify(controller.getSnapshot());
    expect(serialized).not.toContain("anthropic-fixture-code");
    expect(serialized).not.toContain(state);
    expect(serialized).not.toContain("anthropic-access-fixture");
    controller.close();
  }, 120_000);
});
