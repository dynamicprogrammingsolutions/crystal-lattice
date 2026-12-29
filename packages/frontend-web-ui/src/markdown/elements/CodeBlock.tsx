import { Children, createContext, isValidElement, useMemo, type ReactNode } from 'react';

import { CopyButton, type CopyText } from './CopyButton';

/** True inside a code block, where an element of `code` is the block's body and not inline code. */
export const CodeBlockContext = createContext(false);

const LANGUAGE_CLASS = /(?:^|\s)language-([\w+#.-]+)/;

/** The text of what a node renders. */
export function textOf(node: ReactNode): string {
  if (node === null || node === undefined || typeof node === 'boolean') {
    return '';
  }
  if (typeof node === 'string' || typeof node === 'number') {
    return String(node);
  }
  if (Array.isArray(node)) {
    return node.map(textOf).join('');
  }
  if (isValidElement<{ children?: ReactNode }>(node)) {
    return textOf(node.props.children);
  }
  return '';
}

/**
 * A fenced code block: the language of its fence, a way to copy it, and the
 * highlighted code. React Markdown gives the `code` element as the child.
 */
export function CodeBlock({
  children,
  copy,
}: {
  children?: ReactNode;
  /** The way to the clipboard of the shell; the page's own without it. */
  copy?: CopyText;
}) {
  const code = Children.toArray(children).find((child) =>
    isValidElement<{ className?: string }>(child),
  ) as (ReactNode & { props: { className?: string; children?: ReactNode } }) | undefined;
  const className: string = code?.props.className ?? '';
  const language = LANGUAGE_CLASS.exec(className)?.[1] ?? null;
  const text = useMemo(() => textOf(code?.props.children), [code?.props.children]);

  return (
    <CodeBlockContext.Provider value={true}>
      <div className="cl-code-block" data-testid="code-block" data-language={language ?? undefined}>
        <div className="cl-code-block-header">
          <span className="cl-code-block-language" data-testid="code-language">
            {language ?? 'text'}
          </span>
          <CopyButton text={text} copy={copy} />
        </div>
        <pre className="cl-code-block-pre">{children}</pre>
      </div>
    </CodeBlockContext.Provider>
  );
}
