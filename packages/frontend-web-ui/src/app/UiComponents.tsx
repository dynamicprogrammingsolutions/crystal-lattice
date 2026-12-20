import { createContext, useContext, type ComponentType } from 'react';

import { MarkdownContent, type MarkdownContentProps } from '../markdown/MarkdownContent';
import { DesktopLayout } from './layout/DesktopLayout';
import type { LayoutComponent } from './layout/types';

/**
 * The components of the app that a shell may replace, by name.
 *
 * A shell passes the ones it wants where it mounts the app (`components`);
 * the others are the shared ones. This is the one way a shell swaps a whole
 * component: a layout, the Markdown of a message, and whatever is added
 * here later.
 */
export interface UiComponents {
  /** How the views are arranged. */
  Layout: LayoutComponent;
  /** The Markdown of a message. */
  Markdown: ComponentType<MarkdownContentProps>;
}

export const defaultUiComponents: UiComponents = {
  Layout: DesktopLayout,
  Markdown: MarkdownContent,
};

const UiComponentsContext = createContext<UiComponents>(defaultUiComponents);

/** The components of the app as it is mounted: the shell's where it gave them, else the shared ones. */
export function useUiComponents(): UiComponents {
  return useContext(UiComponentsContext);
}

/** A component of the app: the shell's, where it gave one, else the shared one. */
export function useUiComponent<K extends keyof UiComponents>(name: K): UiComponents[K] {
  return useContext(UiComponentsContext)[name];
}

export const UiComponentsProvider = UiComponentsContext.Provider;
