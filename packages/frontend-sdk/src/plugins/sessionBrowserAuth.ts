import type {
  ActionDisplayInvokeUiElementAction,
  ApplicationActionDefinition,
  ApplicationUiElement,
} from "../types/plugins";
import { evaluateCondition } from "../utils/uiSchema";
import { applicationActionKey } from "./applicationActions";

export interface SessionBrowserAuthActionBinding {
  action_id: string;
  plugin?: string;
  action_owner?: "application";
}

export interface SessionBrowserAuthStartBinding extends SessionBrowserAuthActionBinding {
  fixed_params?: Record<string, unknown>;
  result_condition: {
    path: string;
    eq: unknown;
  };
}

export interface SessionBrowserAuthAttemptBinding extends SessionBrowserAuthActionBinding {
  attempt_param: string;
}

export interface SessionBrowserAuthForeground {
  attempt_id_path: string;
  state_path: string;
  expires_at_path: string;
  pending_states: string[];
  success_states: string[];
  failure_states: string[];
  cancelled_states: string[];
  expired_states: string[];
  poll_interval_seconds: number;
  status: SessionBrowserAuthAttemptBinding;
  cancel: SessionBrowserAuthAttemptBinding;
}

export interface SessionBrowserAuthCallbackBinding {
  plugin: string;
  element_id: string;
}

export interface SessionBrowserAuthLoopbackReceiver {
  owner: "ui";
  bind_host: "127.0.0.1";
  advertised_host: "localhost";
  ports: number[];
  path: string;
  bind_before_start: true;
  redirect_uri_param: string;
  one_shot: true;
}

export interface SessionBrowserAuthPresentation {
  ios: {
    kind: "as_web_authentication_session";
    prefers_ephemeral: boolean;
  };
  android: {
    kind: "custom_tabs";
  };
  macos?: {
    kind: "default_system_browser";
  };
}

interface BrowserAuthElement {
  plugin: string;
  id: string;
  label: string;
  icon?: string;
  order?: number;
  condition?: unknown;
  disabled?: boolean;
  disabled_reason?: string;
  start: SessionBrowserAuthStartBinding;
  authorization_url_path: string;
  foreground: SessionBrowserAuthForeground;
  loopback_receiver: SessionBrowserAuthLoopbackReceiver;
  presentation: SessionBrowserAuthPresentation;
  [key: string]: unknown;
}

export interface SessionBrowserAuthElement extends BrowserAuthElement {
  ui_type: "session_browser_auth";
  callback: SessionBrowserAuthCallbackBinding;
}

export interface ApplicationBrowserAuthElement extends BrowserAuthElement {
  ui_type: "application_browser_auth";
  callback: { plugin: string; action_id: string };
}

export interface SessionBrowserAuthDiagnostic {
  code:
    | "invalid_session_browser_auth"
    | "missing_session_browser_auth_action"
    | "missing_session_browser_auth_callback"
    | "ambiguous_session_browser_auth_callback"
    | "unavailable_session_browser_auth_callback"
    | "invalid_session_browser_auth_callback";
  message: string;
  plugin?: string;
  elementId?: string;
  actionId?: string;
  callbackElementId?: string;
}

export interface SessionBrowserAuthNormalizationOptions {
  elements: readonly ApplicationUiElement[];
  actionsByKey: Record<string, ApplicationActionDefinition>;
  context?: object | null;
}

export interface SessionBrowserAuthNormalizationResult {
  elements: SessionBrowserAuthElement[];
  diagnostics: SessionBrowserAuthDiagnostic[];
}

export function resolveInvokedSessionBrowserAuthElement(
  action: ActionDisplayInvokeUiElementAction,
  elements: readonly SessionBrowserAuthElement[],
): SessionBrowserAuthElement | null {
  if (action.ui_type !== "session_browser_auth") {
    return null;
  }
  const matches = elements.filter(
    (element) =>
      element.plugin === action.plugin && element.id === action.element_id,
  );
  return matches.length === 1 ? matches[0] : null;
}

const STATE_FIELDS = [
  "pending_states",
  "success_states",
  "failure_states",
  "cancelled_states",
  "expired_states",
] as const;

function isRecord(value: unknown): value is Record<string, any> {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

function isNonEmptyString(value: unknown): value is string {
  return typeof value === "string" && value.length > 0;
}

function isStringList(value: unknown): value is string[] {
  return (
    Array.isArray(value) && value.length > 0 && value.every(isNonEmptyString)
  );
}

function validActionBinding(
  value: unknown,
): value is SessionBrowserAuthActionBinding {
  return (
    isRecord(value) &&
    isNonEmptyString(value.action_id) &&
    (value.plugin === undefined || isNonEmptyString(value.plugin)) &&
    (value.action_owner === undefined || value.action_owner === "application")
  );
}

function validStartBinding(
  value: unknown,
): value is SessionBrowserAuthStartBinding {
  if (!validActionBinding(value)) {
    return false;
  }
  const candidate = value as Record<string, any>;
  return (
    (candidate.fixed_params === undefined ||
      isRecord(candidate.fixed_params)) &&
    isRecord(candidate.result_condition) &&
    isNonEmptyString(candidate.result_condition.path) &&
    Object.prototype.hasOwnProperty.call(candidate.result_condition, "eq")
  );
}

function validAttemptBinding(
  value: unknown,
): value is SessionBrowserAuthAttemptBinding {
  if (!validActionBinding(value)) {
    return false;
  }
  return isNonEmptyString((value as Record<string, any>).attempt_param);
}

function actionBindingExists(
  binding: SessionBrowserAuthActionBinding,
  defaultPlugin: string,
  actionsByKey: Record<string, ApplicationActionDefinition>,
): boolean {
  const plugin = binding.plugin ?? defaultPlugin;
  return Boolean(actionsByKey[applicationActionKey(plugin, binding.action_id)]);
}

function validateShape(raw: Record<string, any>): string | null {
  if (
    !isNonEmptyString(raw.plugin) ||
    !isNonEmptyString(raw.id) ||
    !isNonEmptyString(raw.label)
  ) {
    return "session_browser_auth requires non-empty plugin, id, and label fields.";
  }
  if (raw.disabled !== undefined && typeof raw.disabled !== "boolean") {
    return "session_browser_auth.disabled must be a boolean.";
  }
  if (
    raw.disabled_reason !== undefined &&
    typeof raw.disabled_reason !== "string"
  ) {
    return "session_browser_auth.disabled_reason must be a string.";
  }

  const start = raw.start;
  if (!validStartBinding(start)) {
    return (
      "session_browser_auth.start must bind an action, optional fixed_params, " +
      "and a result_condition with path and eq."
    );
  }
  if (!isNonEmptyString(raw.authorization_url_path)) {
    return "session_browser_auth.authorization_url_path must be a non-empty string.";
  }

  const foreground = raw.foreground;
  if (
    !isRecord(foreground) ||
    !isNonEmptyString(foreground.attempt_id_path) ||
    !isNonEmptyString(foreground.state_path) ||
    !isNonEmptyString(foreground.expires_at_path)
  ) {
    return (
      "session_browser_auth.foreground must declare attempt_id_path, state_path, " +
      "and expires_at_path."
    );
  }
  const allStates: string[] = [];
  for (const field of STATE_FIELDS) {
    if (!isStringList(foreground[field])) {
      return `session_browser_auth.foreground.${field} must be a non-empty string list.`;
    }
    allStates.push(...foreground[field]);
  }
  if (new Set(allStates).size !== allStates.length) {
    return "session_browser_auth foreground state lists must be disjoint.";
  }
  if (
    typeof foreground.poll_interval_seconds !== "number" ||
    !Number.isFinite(foreground.poll_interval_seconds) ||
    foreground.poll_interval_seconds < 0.1 ||
    foreground.poll_interval_seconds > 60
  ) {
    return "session_browser_auth.foreground.poll_interval_seconds must be between 0.1 and 60.";
  }
  for (const field of ["status", "cancel"] as const) {
    if (!validAttemptBinding(foreground[field])) {
      return (
        `session_browser_auth.foreground.${field} must bind an action ` +
        "and a non-empty attempt_param."
      );
    }
  }

  const callback = raw.callback;
  if (
    !isRecord(callback) ||
    !isNonEmptyString(callback.plugin) ||
    !isNonEmptyString(raw.ui_type === "application_browser_auth" ? callback.action_id : callback.element_id)
  ) {
    return "Browser authentication requires a plugin and a callback binding for its scope.";
  }

  const receiver = raw.loopback_receiver;
  if (
    !isRecord(receiver) ||
    receiver.owner !== "ui" ||
    receiver.bind_host !== "127.0.0.1" ||
    receiver.advertised_host !== "localhost" ||
    receiver.bind_before_start !== true ||
    receiver.one_shot !== true ||
    !isNonEmptyString(receiver.redirect_uri_param)
  ) {
    return (
      "session_browser_auth.loopback_receiver must be UI-owned, bind 127.0.0.1, " +
      "advertise localhost, bind before start, and be one-shot."
    );
  }
  if (
    !Array.isArray(receiver.ports) ||
    receiver.ports.length === 0 ||
    receiver.ports.some(
      (port: unknown) =>
        !Number.isInteger(port) || Number(port) < 1024 || Number(port) > 65535,
    ) ||
    new Set(receiver.ports).size !== receiver.ports.length
  ) {
    return (
      "session_browser_auth.loopback_receiver.ports must contain unique " +
      "unprivileged TCP ports."
    );
  }
  if (
    !isNonEmptyString(receiver.path) ||
    !receiver.path.startsWith("/") ||
    receiver.path.length > 1024 ||
    receiver.path.includes("?") ||
    receiver.path.includes("#") ||
    receiver.path.includes("\\") ||
    /[\u0000-\u0020\u007f]/u.test(receiver.path)
  ) {
    return (
      "session_browser_auth.loopback_receiver.path must be a bounded absolute " +
      "path without whitespace, controls, backslashes, a query, or a fragment."
    );
  }

  const presentation = raw.presentation;
  if (
    !isRecord(presentation) ||
    !isRecord(presentation.ios) ||
    presentation.ios.kind !== "as_web_authentication_session" ||
    typeof presentation.ios.prefers_ephemeral !== "boolean" ||
    !isRecord(presentation.android) ||
    presentation.android.kind !== "custom_tabs" ||
    (presentation.macos !== undefined &&
      (!isRecord(presentation.macos) ||
        presentation.macos.kind !== "default_system_browser"))
  ) {
    return (
      "session_browser_auth.presentation must declare ASWebAuthenticationSession " +
      "for iOS and Custom Tabs for Android; optional macOS presentation must " +
      "use the default system browser."
    );
  }
  return null;
}

export function normalizeSessionBrowserAuthElements(
  options: SessionBrowserAuthNormalizationOptions,
): SessionBrowserAuthNormalizationResult {
  const elements: SessionBrowserAuthElement[] = [];
  const diagnostics: SessionBrowserAuthDiagnostic[] = [];

  for (const candidate of options.elements) {
    if (!candidate || (candidate as any).ui_type !== "session_browser_auth") {
      continue;
    }
    const raw = candidate as Record<string, any>;
    const plugin = isNonEmptyString(raw.plugin) ? raw.plugin : undefined;
    const elementId = isNonEmptyString(raw.id) ? raw.id : undefined;
    const shapeError = validateShape(raw);
    if (shapeError) {
      diagnostics.push({
        code: "invalid_session_browser_auth",
        message: shapeError,
        plugin,
        elementId,
      });
      continue;
    }
    if (options.context && !evaluateCondition(raw.condition, options.context)) {
      continue;
    }

    const bindings = [
      raw.start,
      raw.foreground.status,
      raw.foreground.cancel,
    ] as SessionBrowserAuthActionBinding[];
    const missingBinding = bindings.find(
      (binding) =>
        !actionBindingExists(binding, raw.plugin, options.actionsByKey),
    );
    if (missingBinding) {
      const bindingPlugin = missingBinding.plugin ?? raw.plugin;
      diagnostics.push({
        code: "missing_session_browser_auth_action",
        message:
          `No application action definition exists for ` +
          `${bindingPlugin}/${missingBinding.action_id}.`,
        plugin: raw.plugin,
        elementId: raw.id,
        actionId: missingBinding.action_id,
      });
      continue;
    }

    const callbackMatches = options.elements.filter(
      (element) =>
        element &&
        (element as any).ui_type === "session_action_callback" &&
        (element as any).plugin === raw.callback.plugin &&
        (element as any).id === raw.callback.element_id &&
        (!options.context ||
          evaluateCondition((element as any).condition, options.context)),
    ) as Record<string, any>[];
    if (callbackMatches.length === 0) {
      diagnostics.push({
        code: "missing_session_browser_auth_callback",
        message:
          `No applicable session_action_callback exists for ` +
          `${raw.callback.plugin}/${raw.callback.element_id}.`,
        plugin: raw.plugin,
        elementId: raw.id,
        callbackElementId: raw.callback.element_id,
      });
      continue;
    }
    if (callbackMatches.length > 1) {
      diagnostics.push({
        code: "ambiguous_session_browser_auth_callback",
        message:
          `More than one applicable session_action_callback exists for ` +
          `${raw.callback.plugin}/${raw.callback.element_id}.`,
        plugin: raw.plugin,
        elementId: raw.id,
        callbackElementId: raw.callback.element_id,
      });
      continue;
    }

    const callback = callbackMatches[0];
    if (callback.disabled === true) {
      diagnostics.push({
        code: "unavailable_session_browser_auth_callback",
        message:
          callback.disabled_reason ||
          "The referenced session_action_callback is disabled.",
        plugin: raw.plugin,
        elementId: raw.id,
        callbackElementId: raw.callback.element_id,
      });
      continue;
    }
    if (
      !isNonEmptyString(callback.action_id) ||
      !actionBindingExists(
        {
          action_id: callback.action_id,
          plugin: callback.plugin,
          action_owner: callback.action_owner,
        },
        raw.callback.plugin,
        options.actionsByKey,
      )
    ) {
      diagnostics.push({
        code: "invalid_session_browser_auth_callback",
        message:
          "The referenced session_action_callback does not bind an available action.",
        plugin: raw.plugin,
        elementId: raw.id,
        actionId: callback.action_id,
        callbackElementId: raw.callback.element_id,
      });
      continue;
    }

    elements.push(raw as SessionBrowserAuthElement);
  }

  elements.sort((left, right) => (left.order ?? 0) - (right.order ?? 0));
  return { elements, diagnostics };
}

/** Resolve a connection-owned declaration and all of its application actions before binding a receiver. */
export function resolveApplicationBrowserAuthElement(
  plugin: string,
  elementId: string,
  options: SessionBrowserAuthNormalizationOptions,
): ApplicationBrowserAuthElement | null {
  const matches = options.elements.filter(element =>
    element.ui_type === 'application_browser_auth' && element.plugin === plugin && element.id === elementId
  );
  if (matches.length !== 1) return null;
  const raw = matches[0];
  if (validateShape(raw) || raw.disabled || !evaluateCondition(raw.condition, options.context ?? {})) {
    return null;
  }
  const element = raw as ApplicationBrowserAuthElement;
  const bindings = [element.start, element.foreground.status, element.foreground.cancel, element.callback];
  const available = bindings.every(binding =>
    (binding.plugin ?? plugin) === plugin && actionBindingExists(binding, plugin, options.actionsByKey)
  );
  return available ? element : null;
}
