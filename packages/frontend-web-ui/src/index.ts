export type {
  BridgeBackendOptions,
  BridgePlatform,
  ConnectionType,
  PlatformAdapters,
} from './platform/platformAdapters';
export { DIRECT_CONNECTION_ONLY, offeredConnectionTypes } from './platform/platformAdapters';
export { createHttpBridgeBackend } from './platform/bridgeBackend';
export {
  SIGN_IN_RETURN_PATH,
  createMemoryKeyValueStorage,
  createWebAttemptStore,
  createWebBridgePlatform,
  createWebCredentialStore,
  createWebRedirect,
  useProviderSession,
} from './platform/webBridge';
export type { KeyValueStorage } from './platform/webBridge';
export type {
  BridgeAccount,
  BridgeAccountState,
  BridgeAuthorization,
  BridgeControlOptions,
  BridgeControlPort,
} from './app/connection/bridgeAccount';
export { createBridgeAccount, describeAccountError } from './app/connection/bridgeAccount';
export { BridgeAccountSection } from './app/connection/BridgeAccountSection';
export {
  createRemoteBridgeAccount,
  readAccountSnapshot,
  readAuthorization,
  readBridgeServer,
} from './app/connection/remoteBridgeAccount';
export type {
  BridgeHostCalls,
  RemoteBridgeAccountOptions,
} from './app/connection/remoteBridgeAccount';
export { useBridgeAccountState } from './app/connection/useBridgeAccount';
export { createFetchDirectBackend } from './platform/directBackend';
export { createWebKeyValueStore } from './platform/webKeyValueStore';
export { createWebPlatformAdapters } from './platform/webPlatformAdapters';

export {
  THEME_COLOR_ROLES,
  THEME_TEXT_STEPS,
  cssVariableTheme,
  referenceLightTheme,
  referenceTypography,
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
export {
  HEADING_SCALES,
  TEXT_ROLES,
  THEME_TEXT_STEP_NAMES,
  extendTextRoles,
  resolveTextRoles,
  textBaseVariableName,
  textFontFamilyVariableName,
  textSizeVariableName,
  textLineHeightVariableName,
} from './theme/typography';
export type {
  HeadingScale,
  HeadingScaleName,
  TextBase,
  TextFontFamily,
  TextRole,
  TextRoles,
  TextSizeRule,
} from './theme/typography';
export { ThemeProvider, useTheme } from './theme/ThemeContext';
export { typographyStyle } from './theme/ThemeContext';
export { MarkdownContent } from './markdown/MarkdownContent';
export type { MarkdownContentProps } from './markdown/MarkdownContent';
export { createDefaultMarkdownRenderer } from './markdown/defaultRenderer';
export type { DefaultMarkdownRendererOptions } from './markdown/defaultRenderer';
export { Link } from './markdown/elements/Link';
export type { LinkAppearance, LinkProps } from './markdown/elements/Link';
export { closeIncompleteMarkdown } from './markdown/streaming';
export {
  isWebUrl,
  parseFileReference,
  referenceText,
  splitProseReferences,
} from './markdown/references';
export { rehypeProseFileReferences } from './markdown/proseReferences';
export type {
  FileReference,
  LinkAction,
  MarkdownRenderContext,
  MarkdownRenderer,
} from './markdown/types';
export type { ThemeStyleVariables } from './theme/ThemeContext';
export type { ThemeProviderProps } from './theme/ThemeContext';

export type { LayoutComponent, LayoutSlots } from './app/layout/types';
export { defaultUiComponents, useUiComponent, useUiComponents } from './app/UiComponents';
export type { UiComponents } from './app/UiComponents';
export { DesktopLayout } from './app/layout/DesktopLayout';
export { NarrowLayout } from './app/layout/NarrowLayout';
export { ConnectionIndicator } from './app/connection/ConnectionIndicator';

export { CrystalLatticeApp } from './app/CrystalLatticeApp';
export type { CrystalLatticeAppProps } from './app/CrystalLatticeApp';
export type { ConnectionAddress } from './app/connection/useConnection';
