/**
 * Theme roles for the Crystal Lattice DOM UI.
 *
 * The role names are identical to the React Native `Theme` in
 * `packages/frontend-rn-components/src/theme.ts`. That package has a React
 * Native peer dependency, so the roles are declared here again and the
 * portable UI specification is the record that keeps the two aligned.
 */

export type ThemeTextStep =
  | 'tiny'
  | 'small'
  | 'secondary'
  | 'normal'
  | 'message'
  | 'large'
  | 'title'
  | 'screenTitle'
  | 'display'
  | 'code';

const TEXT_STEP_FLAGS = {
  tiny: true,
  small: true,
  secondary: true,
  normal: true,
  message: true,
  large: true,
  title: true,
  screenTitle: true,
  display: true,
  code: true,
} satisfies Record<ThemeTextStep, true>;

/** Every text step. The flags object above makes the list exhaustive at compile time. */
export const THEME_TEXT_STEPS: readonly ThemeTextStep[] = Object.keys(
  TEXT_STEP_FLAGS,
) as ThemeTextStep[];

export interface ThemeTypography {
  /** Font sizes. A number is a length in CSS pixels; a string is a CSS length or a `var()` reference. */
  fontSize: Record<ThemeTextStep, number | string>;
  /** Line heights. A number is a length in CSS pixels; a string is a CSS length or a `var()` reference. */
  lineHeight: Record<ThemeTextStep, number | string>;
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
  typography: {
    fontSize: {
      tiny: 11,
      small: 12,
      secondary: 13,
      normal: 14,
      message: 15,
      large: 16,
      title: 18,
      screenTitle: 24,
      display: 28,
      code: 14,
    },
    lineHeight: {
      tiny: 15,
      small: 17,
      secondary: 18,
      normal: 20,
      message: 21,
      large: 22,
      title: 24,
      screenTitle: 30,
      display: 34,
      code: 19,
    },
  },
  background: '#F2F2F7',
  backgroundAlt: '#FFFFFF',
  surface: '#FFFFFF',
  surfaceAlt: '#F2F2F7',
  primary: '#007AFF',
  primaryMuted: 'rgba(0, 122, 255, 0.1)',
  border: '#E5E5EA',
  divider: '#E5E5EA',
  text: '#000000',
  textSecondary: '#8E8E93',
  textMuted: '#8E8E93',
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
  bubbleSystemBorder: '#E5E5EA',
  bubbleToolBg: 'rgba(142, 142, 147, 0.08)',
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

/** The CSS custom property that carries a font size step, for example `--cl-font-size-message`. */
export function themeFontSizeVariableName(step: ThemeTextStep): string {
  return `--cl-font-size-${toKebabCase(step)}`;
}

/** The CSS custom property that carries a line height step, for example `--cl-line-height-message`. */
export function themeLineHeightVariableName(step: ThemeTextStep): string {
  return `--cl-line-height-${toKebabCase(step)}`;
}

function textStepRecord(value: (step: ThemeTextStep) => string): Record<ThemeTextStep, string> {
  const record: Partial<Record<ThemeTextStep, string>> = {};
  for (const step of THEME_TEXT_STEPS) {
    record[step] = value(step);
  }
  // Every step is filled above because THEME_TEXT_STEPS is exhaustive.
  return record as Record<ThemeTextStep, string>;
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
    fontSize: textStepRecord((step) => `var(${themeFontSizeVariableName(step)})`),
    lineHeight: textStepRecord((step) => `var(${themeLineHeightVariableName(step)})`),
  },
  ...colorRecord(themeColor),
};
