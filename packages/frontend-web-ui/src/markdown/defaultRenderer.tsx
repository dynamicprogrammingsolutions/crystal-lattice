import { useContext, type ComponentProps, type ReactNode } from 'react';
import Markdown, { type Components } from 'react-markdown';
import rehypeHighlight from 'rehype-highlight';
import rehypeKatex from 'rehype-katex';
import remarkGfm from 'remark-gfm';
import remarkMath from 'remark-math';

import type { FileReference, MarkdownRenderer } from './types';
import { isWebUrl, parseFileReference } from './references';
import { rehypeProseFileReferences } from './proseReferences';
import { closeIncompleteMarkdown, normalizeDisplayMath } from './streaming';
import { CodeBlock, CodeBlockContext, textOf } from './elements/CodeBlock';
import type { CopyText } from './elements/CopyButton';
import type { LinkAppearance } from './elements/Link';

import './markdown.css';
import './katex.css';

export interface DefaultMarkdownRendererOptions {
  /** Highlights fenced code by the language of its fence. On by default. */
  readonly highlight?: boolean;
  /** Renders LaTeX math. On by default. */
  readonly math?: boolean;
  /** Closes what is incomplete while a message arrives. On by default. */
  readonly streaming?: boolean;
  /** The way to the clipboard for the copy button of a code block. The page's own without it. */
  readonly copy?: CopyText;
  /**
   * The shell's pattern for a file path written in prose. Each whole match
   * in prose becomes a file reference. It needs the `g` flag. Code, and
   * text that is a link already, are left alone.
   */
  readonly proseFileReferences?: RegExp;
  /**
   * The shell's pattern for a file name alone: a link target or inline code
   * with no directory part counts as a file reference when it matches.
   */
  readonly fileName?: RegExp;
  /**
   * Shows a web link with the shell's element. Without it, the link is a
   * plain one that opens in a new tab.
   */
  readonly renderWebLink?: (url: string, children: ReactNode) => ReactNode;
  /**
   * Shows a file reference with the shell's element. Without it, a file
   * reference is shown as the text it was written as.
   */
  readonly renderFileReference?: (
    reference: FileReference,
    children: ReactNode,
    appearance: Extract<LinkAppearance, 'code' | 'link' | 'text'>,
  ) => ReactNode;
  /** Replaces parts of the rendering, as the Markdown library takes them; these win. */
  readonly components?: Components;
}

/** The lists of plugins as the Markdown component takes them. */
type PluginList = NonNullable<ComponentProps<typeof Markdown>['remarkPlugins']>;

/**
 * The default renderer: Markdown to React elements, with tables, task lists,
 * highlighted code, and math. It renders to elements and never to raw HTML:
 * a message's HTML shows as text, and nothing in a message runs.
 *
 * A shell adjusts it with options, or replaces it with a renderer of its own.
 * The options are this renderer's, and go with it.
 */
export function createDefaultMarkdownRenderer(
  options: DefaultMarkdownRendererOptions = {},
): MarkdownRenderer {
  const highlight = options.highlight !== false;
  const math = options.math !== false;
  const streaming = options.streaming !== false;
  if (options.proseFileReferences && !options.proseFileReferences.global) {
    throw new Error('The pattern for a file path in prose needs the g flag.');
  }

  const remarkPlugins: PluginList = [remarkGfm];
  const rehypePlugins: PluginList = [];
  if (math) {
    remarkPlugins.push(remarkMath);
    rehypePlugins.push(rehypeKatex);
  }
  if (options.proseFileReferences) {
    // The paths written in prose become file references, before anything else.
    rehypePlugins.push([rehypeProseFileReferences, options.proseFileReferences]);
  }
  if (highlight) {
    // The language is the one the fence names; code without one stays plain.
    rehypePlugins.push([rehypeHighlight, { detect: false }]);
  }

  /** Inline code; a file name the shell's pattern accepts is shown as a file reference. */
  function InlineCode({ className, children }: { className?: string; children?: ReactNode }) {
    const inBlock = useContext(CodeBlockContext);
    if (inBlock) {
      return <code className={className}>{children}</code>;
    }
    const text = textOf(children);
    const reference = /[\n\r]/.test(text) ? null : fileReference(text.trim());
    return reference ? (
      options.renderFileReference!(reference, children, 'code')
    ) : (
      <code className={`cl-inline-code${className ? ` ${className}` : ''}`}>{children}</code>
    );
  }

  const fileReference = (target: string): FileReference | null =>
    options.renderFileReference ? parseFileReference(target, options.fileName) : null;

  const components: Components = {
    a: (props) => {
      const {
        'data-file-reference': prose,
        href,
        children,
      } = props as ComponentProps<'a'> & {
        'data-file-reference'?: string;
      };
      // A path in prose, found by the renderer.
      if (prose !== undefined) {
        const reference = fileReference(String(prose));
        return reference ? (
          options.renderFileReference!(reference, children, 'text')
        ) : (
          <span>{children}</span>
        );
      }
      if (typeof href !== 'string' || href === '') {
        return <span>{children}</span>;
      }
      if (isWebUrl(href)) {
        return options.renderWebLink ? (
          options.renderWebLink(href, children)
        ) : (
          <a href={href} target="_blank" rel="noopener noreferrer">
            {children}
          </a>
        );
      }
      const reference = fileReference(href);
      return reference ? (
        options.renderFileReference!(reference, children, 'link')
      ) : (
        <span>{children}</span>
      );
    },
    pre: ({ children }) => <CodeBlock copy={options.copy}>{children}</CodeBlock>,
    code: InlineCode,
    table: ({ children }) => (
      <div className="cl-table-wrap">
        <table>{children}</table>
      </div>
    ),
    ...options.components,
  };

  return {
    render(source: string, context: { streaming: boolean }): ReactNode {
      let text = normalizeDisplayMath(source);
      if (streaming && context.streaming) {
        text = closeIncompleteMarkdown(text);
      }
      return (
        <Markdown
          remarkPlugins={remarkPlugins}
          rehypePlugins={rehypePlugins}
          components={components}
        >
          {text}
        </Markdown>
      );
    },
  };
}
