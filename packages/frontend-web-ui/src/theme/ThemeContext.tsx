import { createContext, useContext, useMemo, type CSSProperties, type ReactNode } from 'react';

import {
  cssVariableTheme,
  themeFontSizeVariableName,
  themeLineHeightVariableName,
  type Theme,
  type ThemeLength,
  type ThemeTypography,
} from './theme';
import { textBaseVariableName, textFontFamilyVariableName } from './typography';

const ThemeContext = createContext<Theme>(cssVariableTheme);

export interface ThemeProviderProps {
  /**
   * The theme the UI reads. It defaults to {@link cssVariableTheme}, whose
   * values are `var(...)` references, so overriding the custom properties of
   * `src/styles/typography.css` and `src/styles/tokens.css` restyles every
   * consumer.
   *
   * A value of the typography that is a length and not a reference, a role
   * the table does not have included, is set by the provider on an element
   * that carries the text roles. A named heading scale marks that element
   * as well. A theme of references alone adds no element.
   */
  theme?: Theme;
  children: ReactNode;
}

/** True for a value that is a length of its own, not a reference to a custom property. */
function isOwnLength(value: ThemeLength | undefined): value is ThemeLength {
  return (
    value !== undefined && !(typeof value === 'string' && value.trimStart().startsWith('var('))
  );
}

function length(value: ThemeLength): string {
  return typeof value === 'number' ? `${value}px` : value;
}

/** An inline style that may carry Crystal Lattice custom properties. */
export type ThemeStyleVariables = CSSProperties & Record<`--cl-${string}`, string | undefined>;

/**
 * The custom properties a typography sets itself, as an inline style. A
 * `var()` reference is left to the page.
 */
export function typographyStyle(typography: ThemeTypography): ThemeStyleVariables | undefined {
  const style: Record<string, string> = {};
  for (const [role, value] of Object.entries(typography.fontSize)) {
    if (isOwnLength(value)) {
      style[themeFontSizeVariableName(role)] = length(value);
    }
  }
  for (const [role, value] of Object.entries(typography.lineHeight)) {
    if (isOwnLength(value)) {
      style[themeLineHeightVariableName(role)] = length(value);
    }
  }
  for (const [family, value] of Object.entries(typography.fontFamily)) {
    if (isOwnLength(value)) {
      style[textFontFamilyVariableName(family as 'ui' | 'code')] = value;
    }
  }
  for (const [base, value] of Object.entries(typography.bases ?? {})) {
    if (isOwnLength(value)) {
      style[textBaseVariableName(base as 'ui' | 'content')] = length(value);
    }
  }
  if (Array.isArray(typography.headingScale)) {
    typography.headingScale.forEach((multiple, index) => {
      if (multiple !== undefined) {
        style[`--cl-heading-scale-h${index + 1}`] = String(multiple);
      }
    });
  }
  return Object.keys(style).length === 0 ? undefined : style;
}

export function ThemeProvider({ theme = cssVariableTheme, children }: ThemeProviderProps) {
  const style = useMemo(() => typographyStyle(theme.typography), [theme.typography]);
  const scale = theme.typography.headingScale;
  const namedScale = typeof scale === 'string' ? scale : undefined;
  if (style === undefined && namedScale === undefined) {
    return <ThemeContext value={theme}>{children}</ThemeContext>;
  }
  // The roles are declared on an element that carries this attribute, so a
  // base, a size, or a heading scale set here reaches every role below.
  return (
    <ThemeContext value={theme}>
      <div data-cl-typography="" data-cl-heading-scale={namedScale} style={style}>
        {children}
      </div>
    </ThemeContext>
  );
}

/** The current theme: typography roles and color roles. */
export function useTheme(): Theme {
  return useContext(ThemeContext);
}
