import type { ReactNode } from 'react';

import type { ConfigSchemaEntry, UiSchemaElement } from '@crystal-lattice/frontend-sdk';

/** `rule`: produced or changed by a configuration variant rule. */
export type SessionSettingSource = 'override' | 'config' | 'rule' | 'ui_default' | 'schema_default' | 'none';

export type SessionSettingTagLabel = 'session' | 'config' | 'rule' | 'default' | null;

export type ConfigSchemaByKey = Record<string, ConfigSchemaEntry>;

export interface SessionSettingItem {
  key: string;
  type: string;
  element: UiSchemaElement;

  label: string;
  description: string;
  disabled: boolean;

  hasOverride: boolean;
  effectiveValue: unknown;

  source: SessionSettingSource;
  tagLabel: SessionSettingTagLabel;

  /** The plugin treats `null` as a real value for this key. */
  nullable: boolean;
  /** The plugin's own unset-default (UI element default, else schema default). */
  pluginDefaultValue?: unknown;
  /**
   * "Use default" applies: the value is inherited (agent config or rule), not
   * nullable, and no override exists. Stores the override `null`.
   */
  canUseDefault: boolean;

  overrideValue?: unknown;
  baseValue?: unknown;
  schemaDefaultValue?: unknown;
}

export interface SessionSettingsActions {
  toggleCheckbox: (key: string, next: boolean) => void | Promise<void>;
  /** `value` is `null` for the "None" option of a nullable select. */
  selectOption: (key: string, value: string | null) => void | Promise<void>;
  saveText: (key: string) => void | Promise<void>;
  revertToDefault: (key: string) => void | Promise<void>;
  /** Store the override `null`: use the plugin default instead of the inherited value. */
  useDefault: (key: string) => void | Promise<void>;
}

export interface SessionSettingRenderCtx {
  item: SessionSettingItem;
  actions: SessionSettingsActions;
  renderFallback: () => ReactNode;
}

export type SessionSettingRenderer = (ctx: SessionSettingRenderCtx) => ReactNode;

export type SessionSettingsRenderers = {
  fallback: SessionSettingRenderer;
} & Partial<Record<string, SessionSettingRenderer>>;

export type SessionSettingsFrameRenderer = (ctx: {
  items: SessionSettingItem[];
  children: ReactNode;
}) => ReactNode;

export type SessionSettingsAfterItemRenderer = (ctx: {
  item: SessionSettingItem;
}) => ReactNode;
