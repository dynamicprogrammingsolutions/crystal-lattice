import { describe, expect, it } from 'vitest';

import type { ConfigSchemaEntry, UiSchemaElement } from '@crystal-lattice/frontend-sdk';

import {
  buildConfigSchemaByKey,
  buildSessionSettingItems,
  filterConfigUiSchemaElements,
} from './logic';

describe('filterConfigUiSchemaElements', () => {
  it('keeps only config (or missing ui_type) with non-empty key', () => {
    const elements = [
      { key: 'a', ui_type: 'config' },
      { key: 'b' },
      { key: 'c', ui_type: '' },
      { key: 'd', ui_type: 'other' },
      { key: '' },
      { ui_type: 'config' },
    ] as UiSchemaElement[];

    const filtered = filterConfigUiSchemaElements(elements);
    const keys = filtered.map((element: any) => element.key);
    expect(keys).toEqual(['a', 'b', 'c']);
  });
});

describe('buildConfigSchemaByKey', () => {
  it('indexes entries by key (first wins)', () => {
    const schema = [
      { key: 'a', default: 1 },
      { key: 'a', default: 2 },
      { key: 'b', default: 3 },
      { key: '' },
      {} as any,
    ] as ConfigSchemaEntry[];

    const byKey = buildConfigSchemaByKey(schema);
    expect(byKey.a.default).toBe(1);
    expect(byKey.b.default).toBe(3);
    expect((byKey as any)['']).toBeUndefined();
  });
});

describe('buildSessionSettingItems', () => {
  it('resolves effective values and tag labels with correct precedence', () => {
    const elements = [
      { key: 'a', label: 'A', type: 'checkbox' },
      { key: 'b' },
      { key: 'c', type: 'select' },
      { key: 'd', type: 'text' },
    ] as UiSchemaElement[];

    const schemaByKey = buildConfigSchemaByKey([
      { key: 'b', default: 'bDefault' },
      { key: 'c', default: 'cDefault' },
    ] as ConfigSchemaEntry[]);

    const items = buildSessionSettingItems({
      elements,
      overrides: { a: true },
      baseConfig: { c: 'cBase' },
      schemaByKey,
    });

    expect(items.map((item) => item.key)).toEqual(['a', 'b', 'c', 'd']);

    const itemA = items[0];
    expect(itemA.type).toBe('checkbox');
    expect(itemA.label).toBe('A');
    expect(itemA.source).toBe('override');
    expect(itemA.tagLabel).toBe('session');
    expect(itemA.canUseDefault).toBe(false);
    expect(itemA.effectiveValue).toBe(true);

    const itemB = items[1];
    expect(itemB.type).toBe('text');
    expect(itemB.label).toBe('b');
    expect(itemB.source).toBe('schema_default');
    expect(itemB.tagLabel).toBe('default');
    expect(itemB.effectiveValue).toBe('bDefault');

    const itemC = items[2];
    expect(itemC.type).toBe('select');
    expect(itemC.source).toBe('config');
    expect(itemC.tagLabel).toBe('config');
    expect(itemC.effectiveValue).toBe('cBase');

    const itemD = items[3];
    expect(itemD.type).toBe('text');
    expect(itemD.source).toBe('none');
    expect(itemD.tagLabel).toBeNull();
    expect(itemD.effectiveValue).toBeUndefined();
  });

  it('resolves nested base config values through config_path before defaults', () => {
    const elements = [
      {
        key: 'request_options__reasoning_history',
        type: 'select',
        config_path: 'request_options.reasoning_history',
        default: 'disabled',
      },
      {
        key: 'request_options__thinking__clear_thinking',
        type: 'checkbox',
        config_path: 'request_options.thinking.clear_thinking',
        default: true,
      },
    ] as UiSchemaElement[];

    const items = buildSessionSettingItems({
      elements,
      overrides: {},
      baseConfig: {
        request_options: {
          reasoning_history: 'preserved',
          thinking: {
            clear_thinking: false,
          },
        },
      },
      schemaByKey: {},
    });

    expect(items[0].source).toBe('config');
    expect(items[0].tagLabel).toBe('config');
    expect(items[0].effectiveValue).toBe('preserved');

    expect(items[1].source).toBe('config');
    expect(items[1].tagLabel).toBe('config');
    expect(items[1].effectiveValue).toBe(false);
  });

  it('falls back to ui element default before schema default', () => {
    const elements = [
      {
        key: 'request_options__reasoning_history',
        type: 'select',
        config_path: 'request_options.reasoning_history',
        default: 'preserved',
      },
    ] as UiSchemaElement[];

    const schemaByKey = buildConfigSchemaByKey([
      { key: 'request_options__reasoning_history', default: 'disabled' },
    ] as ConfigSchemaEntry[]);

    const items = buildSessionSettingItems({
      elements,
      overrides: {},
      baseConfig: {},
      schemaByKey,
    });

    expect(items[0].source).toBe('ui_default');
    expect(items[0].tagLabel).toBe('default');
    expect(items[0].effectiveValue).toBe('preserved');
    expect(items[0].schemaDefaultValue).toBe('disabled');
  });

  it('labels base config values that match defaults as default', () => {
    const elements = [
      { key: 'enable_reasoning', type: 'checkbox', label: 'Enable reasoning', default: true },
      { key: 'reasoning_effort', type: 'select', label: 'Reasoning effort', default: 'medium' },
    ] as UiSchemaElement[];

    const schemaByKey = buildConfigSchemaByKey([
      { key: 'enable_reasoning', default: true },
      { key: 'reasoning_effort', default: 'medium' },
    ] as ConfigSchemaEntry[]);

    const items = buildSessionSettingItems({
      elements,
      overrides: {},
      baseConfig: { enable_reasoning: true, reasoning_effort: 'medium' },
      schemaByKey,
    });

    expect(items[0].source).toBe('config');
    expect(items[0].tagLabel).toBe('default');
    expect(items[0].effectiveValue).toBe(true);
    expect(items[1].source).toBe('config');
    expect(items[1].tagLabel).toBe('default');
    expect(items[1].effectiveValue).toBe('medium');
  });

  it('still prefers flat overrides over nested base config paths', () => {
    const elements = [
      {
        key: 'request_options__thinking__type',
        type: 'select',
        config_path: 'request_options.thinking.type',
        default: 'enabled',
      },
    ] as UiSchemaElement[];

    const items = buildSessionSettingItems({
      elements,
      overrides: { request_options__thinking__type: 'disabled' },
      baseConfig: {
        request_options: {
          thinking: {
            type: 'enabled',
          },
        },
      },
      schemaByKey: {},
    });

    expect(items[0].source).toBe('override');
    expect(items[0].tagLabel).toBe('session');
    expect(items[0].effectiveValue).toBe('disabled');
  });

  it('propagates disabled UI schema state to setting items', () => {
    const items = buildSessionSettingItems({
      elements: [
        { key: 'enabled_control', type: 'checkbox' },
        { key: 'disabled_control', type: 'checkbox', disabled: true },
      ] as UiSchemaElement[],
      overrides: {},
      baseConfig: {},
      schemaByKey: {},
    });

    expect(items[0].disabled).toBe(false);
    expect(items[1].disabled).toBe(true);
  });
});

describe('effective config, variant rules and null overrides', () => {
  const schemaByKey = buildConfigSchemaByKey([
    { key: 'reasoning_effort', default: 'low' },
  ] as ConfigSchemaEntry[]);
  const elements = [
    { key: 'reasoning_context', type: 'select', default: 'auto' },
    { key: 'reasoning_effort', type: 'select' },
    { key: 'nullable_key', type: 'select', nullable: true },
  ] as UiSchemaElement[];
  const baseConfig = { reasoning_effort: 'high', nullable_key: null };
  const effectiveConfig = {
    reasoning_context: 'all_turns',
    reasoning_effort: 'high',
    nullable_key: null,
  };

  it('tags rule-derived values as rule and agent config values as config', () => {
    const [context, effort, nullable] = buildSessionSettingItems({
      elements,
      overrides: {},
      baseConfig,
      effectiveConfig,
      schemaByKey,
    });

    expect(context.source).toBe('rule');
    expect(context.tagLabel).toBe('rule');
    expect(context.effectiveValue).toBe('all_turns');
    expect(context.hasOverride).toBe(false);
    expect(context.canUseDefault).toBe(true);

    expect(effort.source).toBe('config');
    expect(effort.tagLabel).toBe('config');
    expect(effort.effectiveValue).toBe('high');
    expect(effort.canUseDefault).toBe(true);

    // `null` is a real value for nullable keys.
    expect(nullable.nullable).toBe(true);
    expect(nullable.effectiveValue).toBeNull();
    expect(nullable.source).toBe('config');
    expect(nullable.canUseDefault).toBe(false);
  });

  it('tags a rule that overrides an explicit base value as rule', () => {
    const [effort] = buildSessionSettingItems({
      elements: [elements[1]] as UiSchemaElement[],
      overrides: {},
      baseConfig: { reasoning_effort: 'low' },
      effectiveConfig: { reasoning_effort: 'high' },
      schemaByKey,
    });
    expect(effort.source).toBe('rule');
    expect(effort.tagLabel).toBe('rule');
    expect(effort.effectiveValue).toBe('high');
  });

  it('does not offer use-default when the inherited value already is the default', () => {
    const [effort] = buildSessionSettingItems({
      elements: [elements[1]] as UiSchemaElement[],
      overrides: {},
      baseConfig: { reasoning_effort: 'low' },
      effectiveConfig: { reasoning_effort: 'low' },
      schemaByKey,
    });
    expect(effort.source).toBe('config');
    expect(effort.tagLabel).toBe('default');
    expect(effort.canUseDefault).toBe(false);
  });

  it('a null override shows the plugin default tagged default and keeps the override', () => {
    const [context, effort, nullable] = buildSessionSettingItems({
      elements,
      overrides: { reasoning_context: null, reasoning_effort: null, nullable_key: null },
      baseConfig,
      effectiveConfig,
      schemaByKey,
    });

    // UI element default first.
    expect(context.source).toBe('ui_default');
    expect(context.tagLabel).toBe('default');
    expect(context.effectiveValue).toBe('auto');
    expect(context.hasOverride).toBe(true);
    expect(context.overrideValue).toBeNull();
    expect(context.canUseDefault).toBe(false);

    // Then the schema default.
    expect(effort.source).toBe('schema_default');
    expect(effort.tagLabel).toBe('default');
    expect(effort.effectiveValue).toBe('low');
    expect(effort.hasOverride).toBe(true);

    // For a nullable key the null override is the value "None", not a default.
    expect(nullable.source).toBe('override');
    expect(nullable.tagLabel).toBe('session');
    expect(nullable.effectiveValue).toBeNull();
  });

  it('treats a null effective value as unset for non-nullable keys', () => {
    const [effort] = buildSessionSettingItems({
      elements: [elements[1]] as UiSchemaElement[],
      overrides: {},
      baseConfig: { reasoning_effort: null },
      effectiveConfig: { reasoning_effort: null },
      schemaByKey,
    });
    expect(effort.source).toBe('schema_default');
    expect(effort.tagLabel).toBe('default');
    expect(effort.effectiveValue).toBe('low');
    expect(effort.canUseDefault).toBe(false);
  });

  it('resolves plain base values when no effective config is available', () => {
    const [effort] = buildSessionSettingItems({
      elements: [elements[1]] as UiSchemaElement[],
      overrides: {},
      baseConfig,
      schemaByKey,
    });
    expect(effort.source).toBe('config');
    expect(effort.effectiveValue).toBe('high');
  });
});
