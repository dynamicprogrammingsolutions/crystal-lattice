export interface UiSchemaElement {
  ui_type?: string;
  // Config-oriented fields
  key?: string;
  type?: string;
  label?: string;
  icon?: string;
  description?: string;
  /** Keep the element visible but prevent configuration changes. */
  disabled?: boolean;
  options?: any;
  /**
   * The plugin gives `null` a meaning other than "unset" for this key, so the
   * settings UI shows `null` as the value "None" instead of falling back to the
   * plugin default. Display only: what a `null` config value does is decided by
   * the plugin's own code.
   */
  nullable?: boolean;
  // Footer / status bar fields
  data?: string;
  template?: string;
  metadata?: Record<string, any>;
  /** Optional condition (all/any/not + path/eq|exists|empty) evaluated against message; when false, element is hidden. */
  condition?: unknown;
  // Plugin / misc
  plugin?: string;
  [k: string]: any;
}

export interface ConfigSchemaEntry {
  key: string;
  plugin?: string;
  type?: string;
  default?: any;
  description?: string;
  /** Fallback for the UI element's `nullable` flag when the element omits it. */
  nullable?: boolean;
  [k: string]: any;
}
