import type { ReactNode } from 'react';

export interface MarkdownRenderContext {
  /** True while the message that holds the Markdown is still arriving. */
  readonly streaming: boolean;
}

/**
 * Renders Markdown to elements. A shell keeps the default renderer, adjusts
 * it with options, or supplies one of its own.
 */
export interface MarkdownRenderer {
  render(source: string, context: MarkdownRenderContext): ReactNode;
}

/** One thing a link can do. The shell that shows a link makes the list. */
export interface LinkAction {
  readonly id: string;
  readonly label: string;
  /** An action that opens acts on the link; one that copies puts text on the clipboard. */
  readonly kind: 'open' | 'copy';
  readonly icon?: ReactNode;
  run(): Promise<void>;
}

/** A file reference as a message gives it, once its position is told from its path. */
export interface FileReference {
  /** The path as written: relative, absolute, or under the home directory. */
  readonly path: string;
  /** A line after the path, counting from one. */
  readonly line?: number;
  /** A column after the line, counting from one. */
  readonly column?: number;
  /** True for a file name with no directory part. */
  readonly byNameOnly: boolean;
}
