import { describe, expect, it } from "vitest";

import { selectSessionScopedActionElements } from "./actionSources";
import { buildApplicationActionsByKey } from "./applicationActions";
import {
  normalizeSessionBrowserAuthElements,
  resolveApplicationBrowserAuthElement,
  resolveInvokedSessionBrowserAuthElement,
} from "./sessionBrowserAuth";

const actionsByKey = buildApplicationActionsByKey([
  { plugin: "auth", id: "start" },
  { plugin: "auth", id: "status" },
  { plugin: "auth", id: "cancel" },
  { plugin: "auth", id: "complete" },
]);

function browserElement() {
  return {
    ui_type: "session_browser_auth",
    plugin: "auth",
    id: "browser-login",
    label: "Sign in in browser",
    order: 20,
    start: {
      action_id: "start",
      fixed_params: { method: "browser" },
      result_condition: {
        path: "auth_status.method",
        eq: "browser",
      },
    },
    authorization_url_path: "auth_status.verification_url",
    foreground: {
      attempt_id_path: "auth_status.login_id",
      state_path: "auth_status.state",
      expires_at_path: "auth_status.expires_at",
      pending_states: ["pending"],
      success_states: ["authenticated"],
      failure_states: ["failed"],
      cancelled_states: ["canceled"],
      expired_states: ["expired"],
      poll_interval_seconds: 0.5,
      status: {
        action_id: "status",
        attempt_param: "login_id",
      },
      cancel: {
        action_id: "cancel",
        attempt_param: "login_id",
      },
    },
    callback: {
      plugin: "auth",
      element_id: "browser-callback",
    },
    loopback_receiver: {
      owner: "ui",
      bind_host: "127.0.0.1",
      advertised_host: "localhost",
      ports: [1455, 1457],
      path: "/auth/callback",
      bind_before_start: true,
      redirect_uri_param: "redirect_uri",
      one_shot: true,
    },
    presentation: {
      ios: {
        kind: "as_web_authentication_session",
        prefers_ephemeral: false,
      },
      android: {
        kind: "custom_tabs",
      },
      macos: {
        kind: "default_system_browser",
      },
    },
  };
}

function callbackElement(overrides: Record<string, unknown> = {}) {
  return {
    ui_type: "session_action_callback",
    plugin: "auth",
    id: "browser-callback",
    label: "Complete browser login",
    action_id: "complete",
    param_map: { redirect_url: "$callback.redirect_url" },
    ...overrides,
  };
}

describe("session_browser_auth", () => {
  it("resolves only one exact invoke_ui_element target", () => {
    const normalized = normalizeSessionBrowserAuthElements({
      actionsByKey,
      elements: [browserElement(), callbackElement()],
    }).elements;
    const action = {
      kind: "invoke_ui_element" as const,
      id: "login",
      label: "Sign in",
      plugin: "auth",
      element_id: "browser-login",
      ui_type: "session_browser_auth",
    };

    expect(resolveInvokedSessionBrowserAuthElement(action, normalized)?.id).toBe(
      "browser-login",
    );
    expect(
      resolveInvokedSessionBrowserAuthElement(
        { ...action, plugin: "other" },
        normalized,
      ),
    ).toBeNull();
    expect(
      resolveInvokedSessionBrowserAuthElement(
        { ...action, ui_type: "session_action" },
        normalized,
      ),
    ).toBeNull();
    expect(
      resolveInvokedSessionBrowserAuthElement(action, [
        ...normalized,
        normalized[0],
      ]),
    ).toBeNull();
  });

  it("discovers an ordered element only after every action and callback binding validates", () => {
    const result = normalizeSessionBrowserAuthElements({
      actionsByKey,
      elements: [
        { ...browserElement(), id: "later", order: 30 },
        callbackElement(),
        browserElement(),
      ],
    });

    expect(result.diagnostics).toEqual([]);
    expect(result.elements.map((element) => element.id)).toEqual([
      "browser-login",
      "later",
    ]);
    expect(result.elements[0].loopback_receiver).toMatchObject({
      owner: "ui",
      bind_host: "127.0.0.1",
      advertised_host: "localhost",
      ports: [1455, 1457],
      bind_before_start: true,
      one_shot: true,
    });
  });

  it("ignores a condition-false browser element without reporting a malformed contract", () => {
    const result = normalizeSessionBrowserAuthElements({
      actionsByKey,
      context: { config: { browser_login_enabled: false } },
      elements: [
        {
          ...browserElement(),
          condition: {
            path: "config.browser_login_enabled",
            eq: true,
          },
        },
        callbackElement(),
      ],
    });

    expect(result).toEqual({ elements: [], diagnostics: [] });
  });

  it("does not promote browser orchestration into ordinary session actions", () => {
    const selected = selectSessionScopedActionElements({
      uiSchemaElements: [
        browserElement(),
        {
          ui_type: "session_action",
          plugin: "auth",
          id: "device-code",
          label: "Use device code",
          action_id: "start",
          fixed_params: { method: "device-code" },
        },
      ],
      uiType: "session_action",
    });

    expect(selected.map((element) => element.id)).toEqual(["device-code"]);
  });

  it.each([
    [
      "requires strict UI-owned loopback receiver fields",
      {
        loopback_receiver: {
          ...browserElement().loopback_receiver,
          bind_host: "0.0.0.0",
        },
      },
    ],
    [
      "requires unique valid ports",
      {
        loopback_receiver: {
          ...browserElement().loopback_receiver,
          ports: [1455, 1455],
        },
      },
    ],
    [
      "requires unprivileged ports",
      {
        loopback_receiver: {
          ...browserElement().loopback_receiver,
          ports: [80],
        },
      },
    ],
    [
      "requires a bounded unambiguous callback path",
      {
        loopback_receiver: {
          ...browserElement().loopback_receiver,
          path: "/auth\\callback",
        },
      },
    ],
    [
      "requires disjoint terminal states",
      {
        foreground: {
          ...browserElement().foreground,
          failure_states: ["pending"],
        },
      },
    ],
    [
      "requires application-owned action bindings",
      {
        start: {
          ...browserElement().start,
          action_owner: "provider_extension",
        },
      },
    ],
    [
      "requires the approved primary browser surfaces",
      {
        presentation: {
          ...browserElement().presentation,
          android: { kind: "webview" },
        },
      },
    ],
    [
      "requires the default system browser when macOS is declared",
      {
        presentation: {
          ...browserElement().presentation,
          macos: { kind: "embedded_webview" },
        },
      },
    ],
  ])("%s", (_name, override) => {
    const result = normalizeSessionBrowserAuthElements({
      actionsByKey,
      elements: [{ ...browserElement(), ...override }, callbackElement()],
    });

    expect(result.elements).toEqual([]);
    expect(result.diagnostics).toHaveLength(1);
    expect(result.diagnostics[0].code).toBe("invalid_session_browser_auth");
  });

  it("keeps declarations without macOS presentation valid for backward compatibility", () => {
    const withoutMacOS = browserElement();
    delete (withoutMacOS.presentation as Record<string, unknown>).macos;

    const result = normalizeSessionBrowserAuthElements({
      actionsByKey,
      elements: [withoutMacOS, callbackElement()],
    });

    expect(result.diagnostics).toEqual([]);
    expect(result.elements).toHaveLength(1);
    expect(result.elements[0].presentation.macos).toBeUndefined();
  });

  it("rejects a missing start, status, or cancel action binding", () => {
    const result = normalizeSessionBrowserAuthElements({
      actionsByKey,
      elements: [
        {
          ...browserElement(),
          foreground: {
            ...browserElement().foreground,
            status: {
              action_id: "missing-status",
              attempt_param: "login_id",
            },
          },
        },
        callbackElement(),
      ],
    });

    expect(result.elements).toEqual([]);
    expect(result.diagnostics).toMatchObject([
      {
        code: "missing_session_browser_auth_action",
        actionId: "missing-status",
      },
    ]);
  });

  it("rejects missing, ambiguous, disabled, and actionless callback bindings", () => {
    const missing = normalizeSessionBrowserAuthElements({
      actionsByKey,
      elements: [browserElement()],
    });
    expect(missing.diagnostics[0].code).toBe(
      "missing_session_browser_auth_callback",
    );

    const ambiguous = normalizeSessionBrowserAuthElements({
      actionsByKey,
      elements: [browserElement(), callbackElement(), callbackElement()],
    });
    expect(ambiguous.diagnostics[0].code).toBe(
      "ambiguous_session_browser_auth_callback",
    );

    const disabled = normalizeSessionBrowserAuthElements({
      actionsByKey,
      elements: [
        browserElement(),
        callbackElement({
          disabled: true,
          disabled_reason: "Callback unavailable",
        }),
      ],
    });
    expect(disabled.diagnostics).toMatchObject([
      {
        code: "unavailable_session_browser_auth_callback",
        message: "Callback unavailable",
      },
    ]);

    const actionless = normalizeSessionBrowserAuthElements({
      actionsByKey,
      elements: [
        browserElement(),
        callbackElement({ action_id: "missing-complete" }),
      ],
    });
    expect(actionless.diagnostics).toMatchObject([
      {
        code: "invalid_session_browser_auth_callback",
        actionId: "missing-complete",
      },
    ]);
  });
});


describe('application browser login target', () => {
  const target = {...browserElement(), ui_type: 'application_browser_auth', callback: {plugin: 'auth', action_id: 'complete'}};
  const resolve = (elements: typeof target[]) => resolveApplicationBrowserAuthElement('auth', target.id, {elements, actionsByKey});
  it('resolves one available declaration and checks every action against the application', () => {
    expect(resolve([target])).toBe(target);
    expect(resolve([target, target])).toBeNull();
    expect(resolve([{...target, callback: {plugin: 'other', action_id: 'complete'}}])).toBeNull();
    expect(resolve([{...target, callback: {plugin: 'auth', action_id: 'absent'}}])).toBeNull();
    expect(resolveApplicationBrowserAuthElement('auth', target.id, {elements: [{...target, disabled:true}], actionsByKey})).toBeNull();
    expect(resolveApplicationBrowserAuthElement('auth', target.id, {elements: [browserElement()], actionsByKey})).toBeNull();
  });
});
