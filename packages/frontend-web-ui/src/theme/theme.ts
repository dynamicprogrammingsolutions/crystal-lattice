/**
 * Theme roles for the Crystal Lattice DOM UI.
 *
 * The role names are identical to the React Native `Theme` in
 * `packages/frontend-rn-components/src/theme.ts`. That package has a React
 * Native peer dependency, so the roles are declared here again and the
 * portable UI specification is the record that keeps the two aligned.
 */

import {
  TEXT_FONT_FAMILIES,
  TEXT_ROLES,
  THEME_TEXT_STEP_NAMES,
  resolveTextRoles,
  textFontFamilyVariableName,
  textSizeVariableName,
  textLineHeightVariableName,
} from './typography';
import type { HeadingScale, TextBase, TextFontFamily } from './typography';

export { HEADING_SCALES, THEME_TEXT_STEP_NAMES, TEXT_ROLES } from './typography';
export type {
  HeadingScale,
  HeadingScaleName,
  TextBase,
  TextFontFamily,
  TextLineHeightRule,
  TextRole,
  TextRoles,
  TextSizeRule,
} from './typography';

/** The ten text roles that every Crystal Lattice frontend has. */
export type ThemeTextStep = (typeof THEME_TEXT_STEP_NAMES)[number];

/** Every text step of the React Native `Theme`, in its order. */
export const THEME_TEXT_STEPS: readonly ThemeTextStep[] = THEME_TEXT_STEP_NAMES;

/** A text role's size or line height: a number is a length in CSS pixels; a string is a CSS length or a `var()` reference. */
export type ThemeLength = number | string;

export interface ThemeTypography {
  /**
   * Font sizes by role. The ten steps are always present. A role added to
   * the table, or by an application, is read by its name.
   */
  fontSize: Record<ThemeTextStep, ThemeLength> & Record<string, ThemeLength>;
  /** Line heights by role, as the font sizes. */
  lineHeight: Record<ThemeTextStep, ThemeLength> & Record<string, ThemeLength>;
  /** Font families by role, as a CSS `font-family` value or a `var()` reference. */
  fontFamily: Record<TextFontFamily, string>;
  /** The heading scale of the Markdown headings. A theme that gives none keeps the page's. */
  headingScale?: HeadingScale;
  /** The bases, set by a theme that needs others than the page's. */
  bases?: Partial<Record<TextBase, ThemeLength>>;
}

export interface ThemeColors {
  background: string;
  backgroundAlt: string;
  surface: string;
  surfaceAlt: string;
  primary: string;
  primaryMuted: string;
  border: string;
  divider: string;
  text: string;
  textSecondary: string;
  textMuted: string;
  textOnPrimary: string;
  danger: string;
  dangerMuted: string;
  success: string;
  successMuted: string;
  /** Yellow emphasis used for saved and pinned state, distinct from warning. */
  highlight: string;
  warning: string;
  warningMuted: string;
  notification: string;
  notificationMuted: string;
  message: string;
  bubbleUserBg: string;
  bubbleUserText: string;
  bubbleSystemBorder: string;
  bubbleToolBg: string;
  modalBackdrop: string;
  inlineCodeBg: string;
  codeBlockBg: string;
  navBarBg: string;
  navBarBorder: string;
  navIconActive: string;
  navIconInactive: string;
}

export type ThemeColorRole = keyof ThemeColors;

const COLOR_ROLE_FLAGS = {
  background: true,
  backgroundAlt: true,
  surface: true,
  surfaceAlt: true,
  primary: true,
  primaryMuted: true,
  border: true,
  divider: true,
  text: true,
  textSecondary: true,
  textMuted: true,
  textOnPrimary: true,
  danger: true,
  dangerMuted: true,
  success: true,
  successMuted: true,
  highlight: true,
  warning: true,
  warningMuted: true,
  notification: true,
  notificationMuted: true,
  message: true,
  bubbleUserBg: true,
  bubbleUserText: true,
  bubbleSystemBorder: true,
  bubbleToolBg: true,
  modalBackdrop: true,
  inlineCodeBg: true,
  codeBlockBg: true,
  navBarBg: true,
  navBarBorder: true,
  navIconActive: true,
  navIconInactive: true,
} satisfies Record<ThemeColorRole, true>;

/** Every color role. The flags object above makes the list exhaustive at compile time. */
export const THEME_COLOR_ROLES: readonly ThemeColorRole[] = Object.keys(
  COLOR_ROLE_FLAGS,
) as ThemeColorRole[];

/** The theme as consumers read it: typography plus the flat color roles, like the React Native `Theme`. */
export type Theme = ThemeColors & { typography: ThemeTypography };

/** The default light values of the reference applications, in CSS syntax. */
export const referenceLightTheme: Theme = {
  // The typography is resolved from the table in `typography.ts`.
  typography: referenceTypography(),
  background: '#F7F7FA',
  backgroundAlt: '#FFFFFF',
  surface: '#FFFFFF',
  surfaceAlt: '#F7F7FA',
  primary: '#007AFF',
  primaryMuted: 'rgba(0, 122, 255, 0.1)',
  border: '#E5E5EA',
  divider: '#E5E5EA',
  text: '#000000',
  textSecondary: '#636366',
  textMuted: '#636366',
  textOnPrimary: '#FFFFFF',
  danger: '#FF3B30',
  dangerMuted: 'rgba(255, 59, 48, 0.12)',
  success: '#34C759',
  successMuted: 'rgba(52, 199, 89, 0.12)',
  highlight: '#FFCC00',
  warning: '#FF9500',
  warningMuted: 'rgba(255, 149, 0, 0.12)',
  notification: '#007AFF',
  notificationMuted: 'rgba(0, 122, 255, 0.12)',
  message: '#0A84FF',
  bubbleUserBg: 'rgba(0, 122, 255, 0.12)',
  bubbleUserText: '#000000',
  bubbleSystemBorder: '#8E8E93',
  bubbleToolBg: '#F7F7FA',
  modalBackdrop: 'rgba(0, 0, 0, 0.3)',
  inlineCodeBg: 'rgba(142, 142, 147, 0.16)',
  codeBlockBg: '#1C1C1E',
  navBarBg: '#FFFFFF',
  navBarBorder: '#E5E5EA',
  navIconActive: '#007AFF',
  navIconInactive: '#8E8E93',
};

function toKebabCase(value: string): string {
  return value.replace(/[A-Z]/g, (letter) => `-${letter.toLowerCase()}`);
}

/** The CSS custom property that carries a color role, for example `--cl-primary`. */
export function themeColorVariableName(role: ThemeColorRole): string {
  return `--cl-${toKebabCase(role)}`;
}

/** A `var(...)` reference to a color role, usable as an inline style value. */
export function themeColor(role: ThemeColorRole): string {
  return `var(${themeColorVariableName(role)})`;
}

/** The CSS custom property that carries a text role's size, for example `--cl-font-size-message`. */
export function themeFontSizeVariableName(role: string): string {
  return textSizeVariableName(role);
}

/** The CSS custom property that carries a text role's line height, for example `--cl-line-height-message`. */
export function themeLineHeightVariableName(role: string): string {
  return textLineHeightVariableName(role);
}

function textLengthRecord(
  roles: readonly string[],
  value: (role: string) => ThemeLength,
): Record<string, ThemeLength> {
  return Object.fromEntries(roles.map((role) => [role, value(role)]));
}

/** The reference typography: every role of the table, resolved at the default bases, and the font families. */
export function referenceTypography(): ThemeTypography {
  const resolved = resolveTextRoles();
  const roles = Object.keys(resolved);
  return {
    fontSize: textLengthRecord(
      roles,
      (role) => resolved[role].fontSize,
    ) as ThemeTypography['fontSize'],
    lineHeight: textLengthRecord(
      roles,
      (role) => resolved[role].lineHeight,
    ) as ThemeTypography['lineHeight'],
    fontFamily: { ...TEXT_FONT_FAMILIES },
  };
}

function colorRecord(value: (role: ThemeColorRole) => string): ThemeColors {
  const record: Partial<ThemeColors> = {};
  for (const role of THEME_COLOR_ROLES) {
    record[role] = value(role);
  }
  // Every role is filled above because THEME_COLOR_ROLES is exhaustive.
  return record as ThemeColors;
}

/**
 * A theme whose values are `var(...)` references to the custom properties
 * declared in `src/styles/tokens.css`, so an application that overrides the
 * properties restyles every consumer.
 */
export const cssVariableTheme: Theme = {
  typography: {
    fontSize: textLengthRecord(
      Object.keys(TEXT_ROLES),
      (role) => `var(${themeFontSizeVariableName(role)})`,
    ) as ThemeTypography['fontSize'],
    lineHeight: textLengthRecord(
      Object.keys(TEXT_ROLES),
      (role) => `var(${themeLineHeightVariableName(role)})`,
    ) as ThemeTypography['lineHeight'],
    fontFamily: {
      ui: `var(${textFontFamilyVariableName('ui')})`,
      code: `var(${textFontFamilyVariableName('code')})`,
    },
  },
  ...colorRecord(themeColor),
};
