import { createContext, useContext, type ReactNode } from 'react';

import { cssVariableTheme, type Theme } from './theme';

const ThemeContext = createContext<Theme>(cssVariableTheme);

export interface ThemeProviderProps {
  /**
   * The theme the UI reads. It defaults to {@link cssVariableTheme}, whose
   * values are `var(...)` references, so overriding the custom properties in
   * `src/styles/tokens.css` restyles every consumer.
   */
  theme?: Theme;
  children: ReactNode;
}

export function ThemeProvider({ theme = cssVariableTheme, children }: ThemeProviderProps) {
  return <ThemeContext value={theme}>{children}</ThemeContext>;
}

/** The current theme: typography steps and color roles. */
export function useTheme(): Theme {
  return useContext(ThemeContext);
}
