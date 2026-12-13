import type { ConfigSchemaEntry, UiSchemaElement } from '@crystal-lattice/frontend-sdk';

import type {
  ConfigSchemaByKey,
  SessionSettingItem,
  SessionSettingSource,
  SessionSettingTagLabel,
} from './types';

function hasOwn(obj: unknown, key: string): boolean {
  return Object.prototype.hasOwnProperty.call(obj, key);
}

function looseEqual(a: unknown, b: unknown): boolean {
  if (a === b) return true;
  if (a == null || b == null) return a === b;
  if (typeof a === 'object' && typeof b === 'object') {
    try {
      return JSON.stringify(a) === JSON.stringify(b);
    } catch {
      return false;
    }
  }
  return false;
}

function resolveDottedPath(obj: unknown, path: string): { found: boolean; value: unknown } {
  if (!obj || typeof obj !== 'object' || typeof path !== 'string' || !path) {
    return { found: false, value: undefined };
  }

  const parts = path.split('.').filter(Boolean);
  if (!parts.length) {
    return { found: false, value: undefined };
  }

  let current: unknown = obj;
  for (const part of parts) {
    if (!current || typeof current !== 'object' || !hasOwn(current, part)) {
      return { found: false, value: undefined };
    }
    current = (current as Record<string, unknown>)[part];
  }

  return { found: true, value: current };
}

export function filterConfigUiSchemaElements(elements: UiSchemaElement[]): UiSchemaElement[] {
  return (Array.isArray(elements) ? elements : []).filter((element) => {
    if (!element || typeof element !== 'object') {
      return false;
    }

    const key = (element as any).key;
    if (typeof key !== 'string' || !key) {
      return false;
    }

    const uiType = (element as any).ui_type;
    if (uiType === 'config') {
      return true;
    }

    return uiType === undefined || uiType === null || uiType === '';
  }) as UiSchemaElement[];
}

export function buildConfigSchemaByKey(schema: ConfigSchemaEntry[]): ConfigSchemaByKey {
  const byKey: ConfigSchemaByKey = {};
  (Array.isArray(schema) ? schema : []).forEach((entry) => {
    if (!entry || typeof entry !== 'object') {
      return;
    }

    const key = (entry as any).key;
    if (typeof key !== 'string' || !key || byKey[key]) {
      return;
    }

    byKey[key] = entry;
  });
  return byKey;
}

interface ResolvedSettingValue {
  hasOverride: boolean;
  overrideValue: unknown;
  baseHasValue: boolean;
  baseValue: unknown;
  schemaDefaultValue: unknown;
  pluginDefaultValue: unknown;
  nullable: boolean;
  canUseDefault: boolean;
  source: SessionSettingSource;
  tagLabel: SessionSettingTagLabel;
  effectiveValue: unknown;
}

/**
 * Resolve what a setting shows and where the value comes from.
 *
 * Order: explicit override → server-resolved effective value (the config a
 * request sent now would use; `rule` when a variant rule produced or changed
 * it, `config` when it is the plain agent config value) → plugin default (UI
 * element default, then schema default) → none.
 *
 * `null` is a value only for `nullable` keys. Otherwise a `null` override
 * means "use the plugin default for this session instead of the inherited
 * value" and a `null` effective value is treated as unset.
 */
function resolveValue(params: {
  element: UiSchemaElement;
  key: string;
  overrides: Record<string, unknown>;
  baseConfig: Record<string, unknown>;
  effectiveConfig: Record<string, unknown>;
  schemaByKey: ConfigSchemaByKey;
}): ResolvedSettingValue {
  const { element, key, overrides, baseConfig, effectiveConfig, schemaByKey } = params;

  const hasOverride = hasOwn(overrides, key);
  const overrideValue = hasOverride ? overrides[key] : undefined;

  const baseHasValue = hasOwn(baseConfig, key);
  const baseValue = baseHasValue ? baseConfig[key] : undefined;

  const configPath = typeof (element as any).config_path === 'string' ? ((element as any).config_path as string) : '';
  const nestedBase = resolveDottedPath(baseConfig, configPath);

  const schemaEntry = schemaByKey[key];
  const schemaHasDefault =
    schemaEntry && hasOwn(schemaEntry, 'default') && (schemaEntry as any).default !== undefined;
  const schemaDefaultValue = schemaHasDefault ? (schemaEntry as any).default : undefined;
  const uiHasDefault = hasOwn(element, 'default') && (element as any).default !== undefined;
  const uiDefaultValue = uiHasDefault ? (element as any).default : undefined;
  const pluginDefaultValue = uiHasDefault ? uiDefaultValue : schemaDefaultValue;

  const elementNullable = (element as any).nullable;
  const nullable =
    typeof elementNullable === 'boolean' ? elementNullable : Boolean(schemaEntry && schemaEntry.nullable === true);

  const pluginDefaultSource: SessionSettingSource = uiHasDefault
    ? 'ui_default'
    : schemaHasDefault
      ? 'schema_default'
      : 'none';
  const pluginDefaultTag: SessionSettingTagLabel = pluginDefaultValue === undefined ? null : 'default';

  const inheritedBaseValue = baseHasValue ? baseValue : nestedBase.found ? nestedBase.value : undefined;
  const inheritedBaseFound = baseHasValue || nestedBase.found;

  const resolvedDefault = (): ResolvedSettingValue => ({
    hasOverride,
    overrideValue,
    baseHasValue,
    baseValue,
    schemaDefaultValue,
    pluginDefaultValue,
    nullable,
    canUseDefault: false,
    source: pluginDefaultSource,
    tagLabel: pluginDefaultTag,
    effectiveValue: pluginDefaultValue,
  });

  if (hasOverride) {
    if (overrideValue === null && !nullable) {
      // Explicit "use the plugin default for this session": the inherited
      // value is masked, so show the default it resolves to.
      return resolvedDefault();
    }
    return {
      hasOverride,
      overrideValue,
      baseHasValue,
      baseValue,
      schemaDefaultValue,
      pluginDefaultValue,
      nullable,
      canUseDefault: false,
      source: 'override',
      tagLabel: 'session',
      effectiveValue: overrideValue,
    };
  }

  // The server-resolved value. Callers without an effective config (server
  // settings forms) fall back to the plain base value, which is what the
  // server would resolve for them anyway.
  const effectiveHas = hasOwn(effectiveConfig, key);
  const resolvedHas = effectiveHas || inheritedBaseFound;
  const resolvedValue = effectiveHas ? effectiveConfig[key] : inheritedBaseValue;

  if (resolvedHas && (resolvedValue !== null || nullable)) {
    // A variant rule produced or changed the value when the effective value
    // is not the plain agent config value.
    const fromRule =
      effectiveHas && !(inheritedBaseFound && looseEqual(inheritedBaseValue, resolvedValue));
    const matchesDefault =
      (schemaHasDefault && looseEqual(resolvedValue, schemaDefaultValue)) ||
      (uiHasDefault && looseEqual(resolvedValue, uiDefaultValue));
    return {
      hasOverride,
      overrideValue,
      baseHasValue,
      baseValue,
      schemaDefaultValue,
      pluginDefaultValue,
      nullable,
      // Pointless when the inherited value already is the plugin default.
      canUseDefault: !nullable && !matchesDefault,
      source: fromRule ? 'rule' : 'config',
      tagLabel: matchesDefault ? 'default' : fromRule ? 'rule' : 'config',
      effectiveValue: resolvedValue,
    };
  }

  return resolvedDefault();
}

export function buildSessionSettingItems(params: {
  elements: UiSchemaElement[];
  overrides: Record<string, unknown>;
  baseConfig: Record<string, unknown>;
  /** Server-resolved config; omitted only for callers without a backend. */
  effectiveConfig?: Record<string, unknown>;
  schemaByKey: ConfigSchemaByKey;
}): SessionSettingItem[] {
  const { elements, overrides, baseConfig, schemaByKey } = params;
  const effectiveConfig = params.effectiveConfig ?? {};
  const safeElements = Array.isArray(elements) ? elements : [];

  return safeElements
    .map((element) => {
      if (!element || typeof element !== 'object') {
        return null;
      }

      const key = (element as any).key;
      if (typeof key !== 'string' || !key) {
        return null;
      }

      const type =
        typeof (element as any).type === 'string' && (element as any).type
          ? ((element as any).type as string)
          : 'text';
      const label =
        typeof (element as any).label === 'string' && (element as any).label
          ? ((element as any).label as string)
          : key;
      const description =
        typeof (element as any).description === 'string' ? ((element as any).description as string) : '';
      const disabled = Boolean((element as any).disabled);

      const resolved = resolveValue({
        element,
        key,
        overrides,
        baseConfig,
        effectiveConfig,
        schemaByKey,
      });
      return {
        key,
        type,
        element,
        label,
        description,
        disabled,
        hasOverride: resolved.hasOverride,
        effectiveValue: resolved.effectiveValue,
        source: resolved.source,
        tagLabel: resolved.tagLabel,
        nullable: resolved.nullable,
        pluginDefaultValue: resolved.pluginDefaultValue,
        canUseDefault: resolved.canUseDefault,
        overrideValue: resolved.hasOverride ? resolved.overrideValue : undefined,
        baseValue: resolved.baseHasValue ? resolved.baseValue : undefined,
        schemaDefaultValue: resolved.schemaDefaultValue,
      } satisfies SessionSettingItem;
    })
    .filter((value) => value !== null) as SessionSettingItem[];
}
