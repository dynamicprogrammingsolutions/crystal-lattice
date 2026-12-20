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
import type { ThemeTextStep } from './theme';

// Resolved from the package directory: the test runner starts there, and the
// DOM test environment does not give test files a file URL.
const tokens = readFileSync(resolve(process.cwd(), 'src/styles/tokens.css'), 'utf8');

function tokenValue(name: string): string | undefined {
  const match = new RegExp(`(?:^|\\n)\\s*${name}:\\s*([^;]+);`).exec(tokens);
  return match?.[1]?.trim();
}

// The text roles are generated from the table; the color tokens no longer carry them.
const typographyTokens = readFileSync(resolve(process.cwd(), 'src/styles/typography.css'), 'utf8');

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

it('declares every typography step, as a rule on its base, in the generated stylesheet', () => {
  // The reference values of the steps are the subject of `typography.test.ts`.
  for (const step of THEME_TEXT_STEPS) {
    expect(typographyTokens.includes(`${themeFontSizeVariableName(step)}: `), step).toBe(true);
    expect(typographyTokens.includes(`${themeLineHeightVariableName(step)}: `), step).toBe(true);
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

/** A CSS color as RGB: `#rrggbb`, or `rgba(r, g, b, a)` composited over an opaque background. */
function rgb(color: string, background: string): [number, number, number] {
  if (color.startsWith('#')) {
    return [1, 3, 5].map((at) => parseInt(color.slice(at, at + 2), 16)) as [number, number, number];
  }
  const parts = color
    .slice(color.indexOf('(') + 1, color.indexOf(')'))
    .split(',')
    .map(Number);
  const base = rgb(background, '#000000');
  return parts
    .slice(0, 3)
    .map((channel, index) => channel * parts[3] + base[index] * (1 - parts[3])) as [
    number,
    number,
    number,
  ];
}

/** WCAG contrast ratio of a foreground color over a background color. */
function contrast(foreground: string, background: string): number {
  const luminance = (channels: [number, number, number]) => {
    const [r, g, b] = channels.map((channel) => {
      const value = channel / 255;
      return value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const a = luminance(rgb(foreground, background));
  const b = luminance(rgb(background, '#000000'));
  return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
}

it('keeps text legible in the default theme', () => {
  // WCAG AA asks 4.5:1 for normal text.
  expect(contrast(referenceLightTheme.text, referenceLightTheme.background)).toBeGreaterThanOrEqual(
    4.5,
  );
  for (const background of [referenceLightTheme.background, referenceLightTheme.surface]) {
    expect(
      contrast(referenceLightTheme.textSecondary, background),
      background,
    ).toBeGreaterThanOrEqual(4.5);
    expect(contrast(referenceLightTheme.textMuted, background), background).toBeGreaterThanOrEqual(
      4.5,
    );
  }
});

it('gives tool and system bubbles an outline that can be seen', () => {
  // WCAG asks 3:1 for a boundary that identifies a block of content.
  for (const background of [referenceLightTheme.background, referenceLightTheme.surface]) {
    expect(
      contrast(referenceLightTheme.bubbleSystemBorder, background),
      background,
    ).toBeGreaterThanOrEqual(3);
  }
});

// The shared React Native theme is the source of the role names and default
// values. It cannot be imported here without React Native, so its source is
// read as text and compared.
const referenceSource = readFileSync(
  resolve(process.cwd(), '../frontend-rn-components/src/theme.ts'),
  'utf8',
);

/** The body of an indented block such as `fontSize: { ... }`. */
function block(text: string, name: string): string {
  const match = text.match(new RegExp(`^ {4}${name}: \\{\\n([\\s\\S]*?)^ {4}\\}`, 'm'));
  if (!match) {
    throw new Error(`Block "${name}" was not found.`);
  }
  return match[1];
}

/** Keys of the six-space-indented members of a block. */
function keys(blockText: string): string[] {
  return Array.from(blockText.matchAll(/^ {6}([a-zA-Z]+):/gm), (match) => match[1]);
}

/** Numeric values of the six-space-indented members of a block. */
function numbers(blockText: string): number[] {
  return Array.from(blockText.matchAll(/^ {6}[a-zA-Z]+: (\d+)[;,]$/gm), (match) =>
    Number(match[1]),
  );
}

const interfaceText = referenceSource.slice(
  referenceSource.indexOf('export interface Theme {'),
  referenceSource.indexOf('const defaultLightTheme'),
);
const valuesText = referenceSource.slice(referenceSource.indexOf('const defaultLightTheme'));

const reference = {
  colorRoles: Array.from(interfaceText.matchAll(/^ {2}([a-zA-Z]+): string;$/gm), (m) => m[1]),
  fontSizeSteps: keys(block(interfaceText, 'fontSize')),
  lineHeightSteps: keys(block(interfaceText, 'lineHeight')),
  colors: Object.fromEntries(
    Array.from(valuesText.matchAll(/^ {2}([a-zA-Z]+): '([^']*)',$/gm), (m) => [m[1], m[2]]),
  ),
  fontSize: numbers(block(valuesText, 'fontSize')),
  lineHeight: numbers(block(valuesText, 'lineHeight')),
};

it('declares the same color roles as the shared React Native theme', () => {
  expect(reference.colorRoles.length).toBeGreaterThan(0);
  expect(THEME_COLOR_ROLES).toEqual(reference.colorRoles);
});

it('declares the same typography steps as the shared React Native theme', () => {
  expect(reference.fontSizeSteps.length).toBeGreaterThan(0);
  expect(THEME_TEXT_STEPS).toEqual(reference.fontSizeSteps);
  expect(reference.lineHeightSteps).toEqual(reference.fontSizeSteps);
});

it('uses the React Native default light values', () => {
  for (const role of THEME_COLOR_ROLES) {
    expect(normalize(referenceLightTheme[role]), role).toBe(normalize(reference.colors[role]));
  }
  reference.fontSizeSteps.forEach((parsedStep, index) => {
    const step = parsedStep as ThemeTextStep;
    expect(referenceLightTheme.typography.fontSize[step], step).toBe(reference.fontSize[index]);
    expect(referenceLightTheme.typography.lineHeight[step], step).toBe(reference.lineHeight[index]);
  });
});
