export type { PlatformAdapters } from './platform/platformAdapters';
export { createFetchDirectBackend } from './platform/directBackend';
export { createWebKeyValueStore } from './platform/webKeyValueStore';
export { createWebPlatformAdapters } from './platform/webPlatformAdapters';

export {
  THEME_COLOR_ROLES,
  THEME_TEXT_STEPS,
  cssVariableTheme,
  referenceLightTheme,
  themeColor,
  themeColorVariableName,
  themeFontSizeVariableName,
  themeLineHeightVariableName,
} from './theme/theme';
export type {
  Theme,
  ThemeColorRole,
  ThemeColors,
  ThemeTextStep,
  ThemeTypography,
} from './theme/theme';
export { ThemeProvider, useTheme } from './theme/ThemeContext';
export type { ThemeProviderProps } from './theme/ThemeContext';

export type { LayoutComponent, LayoutSlots } from './app/layout/types';
export { DesktopLayout } from './app/layout/DesktopLayout';
export { NarrowLayout } from './app/layout/NarrowLayout';
export { ConnectionIndicator } from './app/connection/ConnectionIndicator';

export { CrystalLatticeApp } from './app/CrystalLatticeApp';
export type { CrystalLatticeAppProps } from './app/CrystalLatticeApp';
export type { ConnectionAddress } from './app/connection/useConnection';
