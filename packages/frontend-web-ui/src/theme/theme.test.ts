import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { expect, it } from 'vitest';

import {
  cssVariableTheme,
  referenceLightTheme,
  THEME_COLOR_ROLES,
  THEME_TEXT_STEPS,
  themeColorVariableName,
  themeFontSizeVariableName,
  themeLineHeightVariableName,
} from './theme';

// Resolved from the package directory: the test runner starts there, and the
// DOM test environment does not give test files a file URL.
const tokens = readFileSync(resolve(process.cwd(), 'src/styles/tokens.css'), 'utf8');

function tokenValue(name: string): string | undefined {
  const match = new RegExp(`(?:^|\\n)\\s*${name}:\\s*([^;]+);`).exec(tokens);
  return match?.[1]?.trim();
}

function normalize(value: string): string {
  return value.toLowerCase().replace(/\s+/g, '');
}

it('declares every color role with the reference light value', () => {
  for (const role of THEME_COLOR_ROLES) {
    expect(
      normalize(tokenValue(themeColorVariableName(role)) ?? `missing token for ${role}`),
      role,
    ).toBe(normalize(referenceLightTheme[role]));
  }
});

it('declares every typography step with the reference font size and line height', () => {
  for (const step of THEME_TEXT_STEPS) {
    expect(tokenValue(themeFontSizeVariableName(step)), step).toBe(
      `${referenceLightTheme.typography.fontSize[step]}px`,
    );
    expect(tokenValue(themeLineHeightVariableName(step)), step).toBe(
      `${referenceLightTheme.typography.lineHeight[step]}px`,
    );
  }
});

it('the default theme refers to the declared custom properties', () => {
  for (const role of THEME_COLOR_ROLES) {
    expect(cssVariableTheme[role], role).toBe(`var(${themeColorVariableName(role)})`);
  }
  for (const step of THEME_TEXT_STEPS) {
    expect(cssVariableTheme.typography.fontSize[step], step).toBe(
      `var(${themeFontSizeVariableName(step)})`,
    );
  }
});

it('every theme role has a reference value', () => {
  for (const role of THEME_COLOR_ROLES) {
    expect(typeof referenceLightTheme[role], role).toBe('string');
    expect(referenceLightTheme[role].length, role).toBeGreaterThan(0);
  }
});
