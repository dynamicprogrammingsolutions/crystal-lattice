import React from "react";
import { act, fireEvent, render, waitFor } from "@testing-library/react-native";
import type { SessionBrowserAuthNativeEvent } from "@crystal-lattice/frontend-sdk";

import EmbeddedRuntimeSettingsModal from "../src/embeddedRuntime/EmbeddedRuntimeSettingsModal";
import {
  configureEmbeddedPythonRuntime,
  executeEmbeddedRuntimeApplicationAction,
  getEmbeddedProviderAuthenticationUi,
  getEmbeddedPythonRuntimeConfiguration,
  validateEmbeddedPythonRuntimeConfiguration,
  type EmbeddedRuntimePublicConfiguration,
} from "../src/embeddedRuntime/embeddedPythonRuntime";
import { lightTheme, ThemeProvider } from "../src/theme";
import { NEUTRAL_FOLLOWUP_DISPLAY } from "../../../test/fixture/displayFollowupDialog";

const mockBrowserAuthNativeAdapter = {
  getAvailability: () => ({ available: true }),
  prepare: jest.fn(async ({ receiver }) => ({
    flowId: "embedded-auth-flow",
    redirectUri: `http://localhost:${receiver.ports[0]}${receiver.path}`,
  })),
  present: jest.fn(async () => undefined),
  consumeCallback: jest.fn(
    async (): Promise<{ redirectUrl: string } | null> => null
  ),
  close: jest.fn(async () => undefined),
  subscribe: jest.fn(
    (_listener: (event: SessionBrowserAuthNativeEvent) => void) => () =>
      undefined
  ),
};

jest.mock("../src/browserAuth/iosSessionBrowserAuthNativeAdapter", () => ({
  createProductionSessionBrowserAuthNativeAdapter: () =>
    mockBrowserAuthNativeAdapter,
}));

jest.mock("@crystal-lattice/frontend-rn-components", () => ({
  ...jest.requireActual("@crystal-lattice/frontend-rn-components"),
}));

jest.mock("../src/embeddedRuntime/embeddedPythonRuntime", () => ({
  configureEmbeddedPythonRuntime: jest.fn(),
  executeEmbeddedRuntimeApplicationAction: jest.fn(),
  getEmbeddedProviderAuthenticationUi: jest.fn(),
  getEmbeddedPythonRuntimeConfiguration: jest.fn(),
  validateEmbeddedPythonRuntimeConfiguration: jest.fn(),
}));

const configuration: EmbeddedRuntimePublicConfiguration = {
  version: 3,
  defaultAgent: "openai-codex",
  reviewerVisible: false,
  profileOrder: ["openai", "compatible", "openrouter", "anthropic", "reviewer"],
  proxyUrl: "http://127.0.0.1:3000/v1",
  model: "qwen3.5:0.8b",
  hasApiKey: true,
  providers: {
    compatible: {
      id: "compatible",
      label: "OpenAI-compatible",
      agentId: "compatible-claude",
      toolFamily: "claude-like",
      enabled: false,
      baseUrl: "http://127.0.0.1:3000/v1",
      model: "qwen3.5:0.8b",
      hasApiKey: false,
    },
    reviewer: {
      id: "reviewer",
      label: "OpenAI Responses reviewer",
      agentId: "reviewer-codex",
      toolFamily: "codex-like",
      enabled: true,
      baseUrl: "https://ireland-s1.dynamicprogrammingsolutions.com:3443/v1",
      model: "gpt-5.6-luna",
      tlsCaBundle: "/runtime/reviewer-proxy-ca.pem",
      hasApiKey: true,
    },
    openai: {
      id: "openai",
      label: "OpenAI",
      agentId: "openai-codex",
      toolFamily: "codex-like",
      enabled: false,
      baseUrl: "https://api.openai.com/v1",
      model: "gpt-5.6-luna",
      authMode: "api",
      hasApiKey: false,
    },
    openrouter: {
      id: "openrouter",
      label: "OpenRouter",
      agentId: "openrouter-claude",
      toolFamily: "claude-like",
      enabled: false,
      baseUrl: "https://openrouter.ai/api/v1",
      model: "anthropic/claude-haiku-4.5",
      hasApiKey: false,
    },
    anthropic: {
      id: "anthropic",
      label: "Anthropic",
      agentId: "anthropic-claude",
      toolFamily: "claude-like",
      enabled: false,
      baseUrl: "https://api.anthropic.com",
      model: "claude-haiku-4-5-20251001",
      authMode: "api",
      hasApiKey: false,
    },
  },
};

function providerAuthenticationUi(profileId: "openai" | "anthropic") {
  const plugin = profileId === "openai" ? "chatgpt_auth" : "anthropic_auth";
  const callbackAction =
    profileId === "openai"
      ? "complete_browser_login"
      : "complete_login_callback";
  const callbackElement =
    profileId === "openai"
      ? "chatgpt_browser_oauth_callback"
      : "anthropic_oauth_callback";
  const browserElement =
    profileId === "openai"
      ? "chatgpt_auth_browser_login"
      : "anthropic_browser_login";
  const authorizationUrlPath =
    profileId === "openai"
      ? "auth_status.verification_url"
      : "authorization_url";
  return {
    profile_id: profileId,
    plugin,
    actions: [
      "login_start",
      callbackAction,
      "check_status",
      "cancel_login",
      "logout",
      ...(profileId === "anthropic" ? ["refresh"] : []),
    ].map((id) => ({
      id,
      plugin,
      label: id,
      description: id,
      inputs: {},
    })),
    elements: [
      ...[
        "check_status",
        "cancel_login",
        "logout",
        ...(profileId === "anthropic" ? ["refresh"] : []),
      ].map((actionId) => ({
        ui_type: "session_action",
        id: `${plugin}_${actionId}`,
        plugin,
        label: actionId,
        action_id: actionId,
        dialog: { kind: "none" },
      })),
      ...(profileId === "openai"
        ? [
            {
              ui_type: "session_action",
              id: "chatgpt_auth_login_start",
              plugin,
              label: "Sign in with ChatGPT using device code",
              action_id: "login_start",
              fixed_params: { method: "device-code" },
              dialog: { kind: "none" },
            },
          ]
        : []),
      {
        ui_type: "session_action_callback",
        id: callbackElement,
        plugin,
        label: "Complete login",
        action_id: callbackAction,
        param_map: { redirect_url: "$callback.redirect_url" },
      },
      {
        ui_type: "session_browser_auth",
        id: browserElement,
        plugin,
        label:
          profileId === "openai"
            ? "Sign in with ChatGPT in browser"
            : "Sign in to Anthropic in browser",
        start: {
          action_id: "login_start",
          fixed_params: { method: "browser" },
          result_condition: {
            path: "auth_status.method",
            eq: "browser",
          },
        },
        authorization_url_path: authorizationUrlPath,
        foreground: {
          attempt_id_path: "auth_status.login_id",
          state_path: "auth_status.state",
          expires_at_path: "auth_status.expires_at",
          pending_states: ["pending"],
          success_states: ["authenticated"],
          failure_states: ["failed"],
          cancelled_states: ["canceled"],
          expired_states: ["expired"],
          poll_interval_seconds: 1,
          status: {
            action_id: "check_status",
            attempt_param: "login_id",
          },
          cancel: {
            action_id: "cancel_login",
            attempt_param: "login_id",
          },
        },
        callback: {
          plugin,
          element_id: callbackElement,
        },
        loopback_receiver: {
          owner: "ui",
          bind_host: "127.0.0.1",
          advertised_host: "localhost",
          ports: [profileId === "openai" ? 1455 : 54545],
          path: profileId === "openai" ? "/auth/callback" : "/callback",
          bind_before_start: true,
          redirect_uri_param: "redirect_uri",
          one_shot: true,
        },
        presentation: {
          ios: {
            kind: "as_web_authentication_session",
            prefers_ephemeral: false,
          },
          android: { kind: "custom_tabs" },
        },
      },
    ],
  };
}

function renderModal(onSaved = jest.fn(), onRequestClose = jest.fn()) {
  return {
    onSaved,
    onRequestClose,
    screen: render(
      <ThemeProvider theme={lightTheme}>
        <EmbeddedRuntimeSettingsModal
          visible
          onRequestClose={onRequestClose}
          onSaved={onSaved}
        />
      </ThemeProvider>
    ),
  };
}

beforeEach(() => {
  jest.clearAllMocks();
  jest
    .mocked(getEmbeddedPythonRuntimeConfiguration)
    .mockResolvedValue(configuration);
  jest
    .mocked(getEmbeddedProviderAuthenticationUi)
    .mockImplementation(async (profileId) =>
      providerAuthenticationUi(profileId)
    );
  jest.mocked(validateEmbeddedPythonRuntimeConfiguration).mockResolvedValue({
    status: "ok",
    profile_id: "openai",
    model: "gpt-5.6-luna",
  });
  jest
    .mocked(configureEmbeddedPythonRuntime)
    .mockImplementation(async (update) => ({
      ...configuration,
      defaultAgent: update.defaultAgent ?? configuration.defaultAgent,
      reviewerVisible: update.reviewerVisible ?? configuration.reviewerVisible,
      providers: Object.fromEntries(
        Object.entries(configuration.providers).map(([profileId, profile]) => {
          const profileUpdate =
            update.providers?.[
              profileId as keyof typeof configuration.providers
            ];
          return [
            profileId,
            {
              ...profile,
              enabled: profileUpdate?.enabled ?? profile.enabled,
              baseUrl: profileUpdate?.baseUrl ?? profile.baseUrl,
              model: profileUpdate?.model ?? profile.model,
              authMode: profileUpdate?.authMode ?? profile.authMode,
              hasApiKey:
                profileUpdate?.clearApiKey === true
                  ? false
                  : Boolean(profileUpdate?.apiKey) || profile.hasApiKey,
            },
          ];
        })
      ) as EmbeddedRuntimePublicConfiguration["providers"],
    }));
  jest.mocked(executeEmbeddedRuntimeApplicationAction).mockResolvedValue({
    auth_status: {
      state: "pending",
      verification_url: "https://auth.openai.test/device",
      user_code: "ABCD-EFGH",
    },
    display: {
      format: "markdown",
      title: "ChatGPT Login",
      body: "Open the login URL and enter `ABCD-EFGH`.",
      presentation: "inline",
      actions: [
        {
          kind: "open_url",
          id: "open-chatgpt-login-link",
          label: "Open link",
          url: "https://auth.openai.test/device",
        },
        {
          kind: "copy_text",
          id: "copy-chatgpt-login-code",
          label: "Copy code",
          text: "ABCD-EFGH",
        },
        {
          kind: "run_action",
          id: "check-chatgpt-login-status",
          label: "Check status",
          plugin: "chatgpt_auth",
          action_id: "check_status",
          fixed_params: {},
          preserve_display: true,
        },
      ],
    },
  });
});

test("tests the current candidate without persisting it", async () => {
  const { onSaved, screen } = renderModal();
  await waitFor(() =>
    expect(screen.getByTestId("embedded-provider-openai")).toBeTruthy()
  );

  fireEvent.press(screen.getByTestId("embedded-provider-openai-test"));

  await waitFor(() =>
    expect(validateEmbeddedPythonRuntimeConfiguration).toHaveBeenCalledWith(
      expect.objectContaining({
        profileId: "openai",
        providers: expect.objectContaining({
          openai: expect.objectContaining({
            enabled: true,
            authMode: "api",
          }),
        }),
      })
    )
  );
  expect(configureEmbeddedPythonRuntime).not.toHaveBeenCalled();
  expect(
    screen.getByTestId("embedded-provider-openai-validation").props.children
  ).toBe("Connected to gpt-5.6-luna");
  expect(
    screen.getByTestId("embedded-provider-openai-enabled").props
      .accessibilityState.checked
  ).toBe(false);
  expect(configureEmbeddedPythonRuntime).not.toHaveBeenCalled();
  expect(onSaved).not.toHaveBeenCalled();
});

test("autosaves edits without writing global visibility or default selection", async () => {
  const { onSaved, screen } = renderModal();
  await waitFor(() =>
    expect(screen.getByTestId("embedded-provider-openrouter")).toBeTruthy()
  );

  fireEvent.changeText(
    screen.getByTestId("embedded-provider-openrouter-model"),
    "openrouter/test-model"
  );

  await waitFor(
    () =>
      expect(configureEmbeddedPythonRuntime).toHaveBeenCalledWith(
        expect.objectContaining({
          providers: expect.objectContaining({
            openrouter: expect.objectContaining({
              model: "openrouter/test-model",
            }),
          }),
        })
      ),
    { timeout: 2500 }
  );
  await waitFor(() => expect(onSaved).toHaveBeenCalled());
  const update = jest
    .mocked(configureEmbeddedPythonRuntime)
    .mock.calls.at(-1)![0];
  expect(update).not.toHaveProperty("defaultAgent");
  expect(update).not.toHaveProperty("reviewerVisible");
  expect(
    screen.queryByTestId("embedded-provider-openrouter-default")
  ).toBeNull();
  expect(screen.queryByTestId("embedded-runtime-settings-save")).toBeNull();
});

test("keeps reviewer exposure in global settings and hides the profile until exposed", async () => {
  const { screen } = renderModal();
  await waitFor(() =>
    expect(screen.getByTestId("embedded-provider-openai")).toBeTruthy()
  );
  expect(screen.queryByTestId("embedded-provider-reviewer")).toBeNull();

  expect(screen.queryByTestId("embedded-reviewer-visible")).toBeNull();
});

test("exposes a reviewer enable switch and key last without editable deployment fields", async () => {
  jest.mocked(getEmbeddedPythonRuntimeConfiguration).mockResolvedValue({
    ...configuration,
    reviewerVisible: true,
  });
  const { screen } = renderModal();

  await waitFor(() =>
    expect(screen.getByTestId("embedded-provider-reviewer")).toBeTruthy()
  );
  expect(screen.getByTestId("embedded-provider-reviewer-enabled")).toBeTruthy();
  expect(
    screen.queryByTestId("embedded-provider-reviewer-base-url")
  ).toBeNull();
  expect(screen.queryByTestId("embedded-provider-reviewer-model")).toBeNull();
  expect(
    screen.queryByTestId("embedded-provider-reviewer-tls-ca-bundle")
  ).toBeNull();
  expect(screen.getByTestId("embedded-provider-reviewer-api-key")).toBeTruthy();
  const providerChildren = screen.getByTestId("embedded-provider-list").props
    .children as React.ReactElement<{ testID?: string }>[];
  expect(providerChildren.at(-1)?.props.testID).toBe(
    "embedded-provider-reviewer"
  );

  fireEvent(
    screen.getByTestId("embedded-provider-reviewer-enabled-control"),
    "valueChange",
    false
  );
  await waitFor(
    () =>
      expect(configureEmbeddedPythonRuntime).toHaveBeenCalledWith(
        expect.objectContaining({
          providers: expect.objectContaining({
            reviewer: expect.objectContaining({ enabled: false }),
          }),
        })
      ),
    { timeout: 2500 }
  );
});

test("runs plugin-driven ChatGPT login actions from provider settings", async () => {
  const { screen } = renderModal();
  await waitFor(() =>
    expect(screen.getByTestId("embedded-provider-openai")).toBeTruthy()
  );

  expect(screen.queryByTestId("embedded-provider-openai-auth-auto")).toBeNull();

  expect(screen.getByTestId("embedded-provider-openai-api-key")).toBeTruthy();
  fireEvent.press(screen.getByTestId("embedded-provider-openai-device-login"));

  await waitFor(() =>
    expect(executeEmbeddedRuntimeApplicationAction).toHaveBeenCalledWith({
      pluginId: "chatgpt_auth",
      actionId: "login_start",
      actionOwner: undefined,
      inputs: { method: "device-code" },
    })
  );
  expect(
    screen.getByTestId("embedded-provider-openai-chatgpt-auth-state")
  ).toHaveTextContent("ChatGPT account status: pending");
  expect(
    screen.getByTestId("embedded-provider-openai-chatgpt-login-url")
  ).toHaveTextContent("https://auth.openai.test/device");
  expect(
    screen.getByTestId("embedded-provider-openai-chatgpt-login-code")
  ).toHaveTextContent("ABCD-EFGH");
  expect(
    screen.getByTestId("action-display-action-open-chatgpt-login-link")
  ).toBeTruthy();
  expect(
    screen.getByTestId("action-display-action-copy-chatgpt-login-code")
  ).toBeTruthy();
  expect(configureEmbeddedPythonRuntime).not.toHaveBeenCalled();
  expect(
    screen.getByTestId("embedded-provider-openai-auth-selected")
  ).toHaveTextContent("Default authentication: API key");

  jest.mocked(executeEmbeddedRuntimeApplicationAction).mockResolvedValueOnce({
    auth_status: { state: "authenticated" },
    display: {
      format: "markdown",
      title: "ChatGPT Login Status",
      body: "ChatGPT login is active.",
    },
  });
  fireEvent.press(
    screen.getByTestId("action-display-action-check-chatgpt-login-status")
  );
  await waitFor(() =>
    expect(executeEmbeddedRuntimeApplicationAction).toHaveBeenLastCalledWith({
      pluginId: "chatgpt_auth",
      actionId: "check_status",
      actionOwner: undefined,
      inputs: {},
    })
  );
  await waitFor(() =>
    expect(
      screen.getByTestId("embedded-provider-openai-chatgpt-auth-state")
    ).toHaveTextContent("ChatGPT account status: authenticated")
  );
  expect(
    screen.queryByTestId("embedded-provider-openai-chatgpt-login-code")
  ).toBeNull();
  expect(
    screen.getByTestId("action-display-action-open-chatgpt-login-link")
  ).toBeTruthy();
});

test("starts ChatGPT browser login as the primary local-provider flow", async () => {
  jest.mocked(executeEmbeddedRuntimeApplicationAction).mockResolvedValueOnce({
    auth_status: {
      method: "browser",
      state: "pending",
      login_id: "login-1",
      expires_at: "2099-01-01T00:00:00Z",
      verification_url: "https://auth.openai.test/authorize",
    },
  });
  const { screen } = renderModal();
  await waitFor(() =>
    expect(
      screen.getByTestId("embedded-provider-openai-browser-login")
    ).toBeTruthy()
  );

  fireEvent.press(screen.getByTestId("embedded-provider-openai-browser-login"));

  await waitFor(() =>
    expect(executeEmbeddedRuntimeApplicationAction).toHaveBeenCalledWith({
      pluginId: "chatgpt_auth",
      actionId: "login_start",
      actionOwner: undefined,
      inputs: {
        method: "browser",
        redirect_uri: "http://localhost:1455/auth/callback",
      },
    })
  );
  expect(mockBrowserAuthNativeAdapter.present).toHaveBeenCalledWith({
    flowId: "embedded-auth-flow",
    authorizationUrl: "https://auth.openai.test/authorize",
    presentation: expect.objectContaining({
      ios: expect.objectContaining({
        kind: "as_web_authentication_session",
      }),
    }),
  });
});

test.each([
  {
    profileId: "openai",
    pluginId: "chatgpt_auth",
    callbackAction: "complete_browser_login",
    redirect: "http://localhost:1455/auth/callback",
    accountSlug: "chatgpt",
    accountLabel: "ChatGPT account",
  },
  {
    profileId: "anthropic",
    pluginId: "anthropic_auth",
    callbackAction: "complete_login_callback",
    redirect: "http://localhost:54545/callback",
    accountSlug: "anthropic",
    accountLabel: "Anthropic account",
  },
])(
  "forwards the native $profileId callback to the local provider",
  async ({
    profileId,
    pluginId,
    callbackAction,
    redirect,
    accountSlug,
    accountLabel,
  }) => {
    const redirectUrl = `${redirect}?code=fixture-code&state=fixture-state`;
    const authorizationUrl = "https://auth.example.com/authorize";
    jest
      .mocked(executeEmbeddedRuntimeApplicationAction)
      .mockResolvedValueOnce({
        authorization_url: authorizationUrl,
        auth_status: {
          method: "browser",
          state: "pending",
          login_id: "local-attempt",
          expires_at: "2099-01-01T00:00:00Z",
          verification_url: authorizationUrl,
        },
      })
      .mockResolvedValueOnce({ auth_status: { state: "authenticated" } });
    mockBrowserAuthNativeAdapter.consumeCallback.mockResolvedValueOnce({
      redirectUrl,
    });

    const { screen } = renderModal();
    fireEvent.press(
      await screen.findByTestId(`embedded-provider-${profileId}-browser-login`)
    );
    await waitFor(() =>
      expect(mockBrowserAuthNativeAdapter.present).toHaveBeenCalled()
    );
    await act(async () => {
      mockBrowserAuthNativeAdapter.subscribe.mock.calls[0][0]({
        type: "callback_ready",
        flowId: "embedded-auth-flow",
      });
    });

    expect(executeEmbeddedRuntimeApplicationAction).toHaveBeenLastCalledWith({
      pluginId,
      actionId: callbackAction,
      inputs: { redirect_url: redirectUrl },
    });
    expect(
      screen.getByTestId(
        `embedded-provider-${profileId}-${accountSlug}-auth-state`
      )
    ).toHaveTextContent(`${accountLabel} status: authenticated`);
    expect(
      screen.getByTestId(`embedded-provider-${profileId}-auth-selected`)
    ).toHaveTextContent("Default authentication: API key");
  }
);

test("cancels the local attempt when the native browser is canceled", async () => {
  jest
    .mocked(executeEmbeddedRuntimeApplicationAction)
    .mockResolvedValueOnce({
      authorization_url: "https://auth.example.com/authorize",
      auth_status: {
        method: "browser",
        state: "pending",
        login_id: "local-anthropic-attempt",
        expires_at: "2099-01-01T00:00:00Z",
      },
    })
    .mockResolvedValueOnce({ auth_status: { state: "canceled" } });
  const { screen } = renderModal();
  fireEvent.press(
    await screen.findByTestId("embedded-provider-anthropic-browser-login")
  );
  await waitFor(() =>
    expect(mockBrowserAuthNativeAdapter.present).toHaveBeenCalled()
  );
  await act(async () => {
    mockBrowserAuthNativeAdapter.subscribe.mock.calls[0][0]({
      type: "canceled",
      flowId: "embedded-auth-flow",
    });
  });

  expect(executeEmbeddedRuntimeApplicationAction).toHaveBeenLastCalledWith({
    pluginId: "anthropic_auth",
    actionId: "cancel_login",
    actionOwner: undefined,
    inputs: { login_id: "local-anthropic-attempt" },
  });
  expect(
    screen.getByTestId("embedded-provider-anthropic-anthropic-auth-state")
  ).toHaveTextContent("Anthropic account status: canceled");
});

test("groups ordered authentication controls inside OpenAI and retains both credential paths", async () => {
  const { screen } = renderModal();
  const card = await screen.findByTestId("embedded-provider-openai");
  const authentication = card.findByProps({
    testID: "embedded-openai-auth-settings",
  });
  const children = authentication.findAll(
    (node) =>
      typeof node.type === "string" &&
      [
        "embedded-provider-openai-default-authentication",
        "embedded-provider-openai-api-key-field",
        "embedded-provider-openai-chatgpt-account",
      ].includes(node.props.testID)
  );
  expect(children.map((child) => child.props.testID)).toEqual([
    "embedded-provider-openai-default-authentication",
    "embedded-provider-openai-api-key-field",
    "embedded-provider-openai-chatgpt-account",
  ]);
  expect(screen.getByText("Local provider settings")).toBeTruthy();
  expect(screen.getByTestId("embedded-runtime-settings-viewport")).toBeTruthy();
  expect(screen.getAllByText("Default model")).toHaveLength(4);
  expect(
    screen.getAllByText(
      "Sessions use this authentication method unless overridden in Session Settings."
    )
  ).toHaveLength(2);
  fireEvent.press(screen.getByTestId("embedded-provider-openai-auth-chatgpt"));
  expect(screen.getByTestId("embedded-provider-openai-api-key")).toBeTruthy();
  expect(
    screen.getByTestId("embedded-provider-openai-browser-login")
  ).toBeTruthy();
  expect(
    screen.getByTestId("embedded-provider-openai-device-login")
  ).toBeEnabled();
  await waitFor(() =>
    expect(configureEmbeddedPythonRuntime).toHaveBeenCalledWith(
      expect.objectContaining({
        providers: expect.objectContaining({
          openai: expect.objectContaining({ authMode: "chatgpt" }),
        }),
      })
    )
  );
});

test("offers Anthropic API and browser-login authentication without device code", async () => {
  const { screen } = renderModal();
  await waitFor(() =>
    expect(screen.getByTestId("embedded-provider-anthropic")).toBeTruthy()
  );

  expect(
    screen.getByTestId("embedded-provider-anthropic-auth-api")
  ).toBeTruthy();
  expect(
    screen.getByTestId("embedded-provider-anthropic-auth-oauth")
  ).toBeTruthy();
  expect(
    screen.getByTestId("embedded-provider-anthropic-browser-login")
  ).toBeTruthy();
  expect(
    screen.queryByTestId("embedded-provider-anthropic-device-login")
  ).toBeNull();

  fireEvent.press(screen.getByTestId("embedded-provider-anthropic-auth-oauth"));
  await waitFor(() =>
    expect(configureEmbeddedPythonRuntime).toHaveBeenCalledWith(
      expect.objectContaining({
        providers: expect.objectContaining({
          anthropic: expect.objectContaining({ authMode: "oauth" }),
        }),
      })
    )
  );
  expect(
    screen.getByTestId("embedded-provider-anthropic-auth-selected")
  ).toHaveTextContent("Default authentication: Login");
});

test("starts Anthropic browser login through its contributed UI element", async () => {
  jest.mocked(executeEmbeddedRuntimeApplicationAction).mockResolvedValueOnce({
    authorization_url: "https://claude.ai/oauth/authorize",
    auth_status: {
      method: "browser",
      state: "pending",
      login_id: "anthropic-login-1",
      expires_at: "2099-01-01T00:00:00Z",
    },
  });
  const { screen } = renderModal();
  await waitFor(() =>
    expect(
      screen.getByTestId("embedded-provider-anthropic-browser-login")
    ).toBeTruthy()
  );

  fireEvent.press(
    screen.getByTestId("embedded-provider-anthropic-browser-login")
  );

  await waitFor(() =>
    expect(executeEmbeddedRuntimeApplicationAction).toHaveBeenCalledWith({
      pluginId: "anthropic_auth",
      actionId: "login_start",
      actionOwner: undefined,
      inputs: {
        method: "browser",
        redirect_uri: "http://localhost:54545/callback",
      },
    })
  );
  expect(mockBrowserAuthNativeAdapter.present).toHaveBeenCalledWith({
    flowId: "embedded-auth-flow",
    authorizationUrl: "https://claude.ai/oauth/authorize",
    presentation: expect.objectContaining({
      ios: expect.objectContaining({
        kind: "as_web_authentication_session",
      }),
    }),
  });
});

test("flushes a pending key edit when the window is closed before debounce", async () => {
  const { screen, onSaved, onRequestClose } = renderModal();
  fireEvent.changeText(
    await screen.findByTestId("embedded-provider-openai-api-key"),
    "pending-key"
  );
  fireEvent.press(screen.getByTestId("embedded-runtime-settings-close"));
  await waitFor(() => expect(onRequestClose).toHaveBeenCalled());
  expect(configureEmbeddedPythonRuntime).toHaveBeenCalledWith(
    expect.objectContaining({
      providers: expect.objectContaining({
        openai: expect.objectContaining({ apiKey: "pending-key" }),
      }),
    })
  );
  expect(onSaved).toHaveBeenCalled();
});

test("shows candidate validation failure without persisting it", async () => {
  jest
    .mocked(validateEmbeddedPythonRuntimeConfiguration)
    .mockRejectedValue(new Error("The API key was rejected."));
  const { screen } = renderModal();
  await waitFor(() =>
    expect(screen.getByTestId("embedded-provider-anthropic")).toBeTruthy()
  );

  fireEvent.press(screen.getByTestId("embedded-provider-anthropic-test"));

  await waitFor(() =>
    expect(
      screen.getByTestId("embedded-provider-anthropic-validation").props
        .children
    ).toBe("The API key was rejected.")
  );
  expect(configureEmbeddedPythonRuntime).not.toHaveBeenCalled();
});

test("provider settings use neutral result dialogs and generic parameter mapping", async () => {
  jest.mocked(executeEmbeddedRuntimeApplicationAction).mockResolvedValueOnce({
    display: NEUTRAL_FOLLOWUP_DISPLAY,
  });
  const { screen } = renderModal();
  await waitFor(() =>
    expect(screen.getByTestId("embedded-provider-openai")).toBeTruthy()
  );
  fireEvent.press(screen.getByTestId("embedded-provider-openai-auth-chatgpt"));
  fireEvent.press(screen.getByTestId("embedded-provider-openai-device-login"));
  fireEvent.press(await screen.findByText("Enter value"));
  expect(screen.getByText("Edit value")).toBeTruthy();
  fireEvent.press(screen.getByTestId("application-action-dialog-cancel"));
  expect(screen.getByText("Neutral result")).toBeTruthy();
  expect(executeEmbeddedRuntimeApplicationAction).toHaveBeenCalledTimes(1);
  fireEvent.press(screen.getByText("Enter value"));
  fireEvent.changeText(
    screen.getByTestId("action-form-input-value"),
    "settings value"
  );
  fireEvent.press(screen.getByTestId("application-action-dialog-primary"));
  await waitFor(() =>
    expect(executeEmbeddedRuntimeApplicationAction).toHaveBeenLastCalledWith({
      pluginId: "fixture",
      actionId: "save",
      actionOwner: "application",
      inputs: {
        source: "neutral-result",
        value: "settings value",
        cleared: "",
        note: "kept note",
      },
    })
  );
});
