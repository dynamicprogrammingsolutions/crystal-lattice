import { useDeferredValue } from 'react';

import { createDefaultMarkdownRenderer } from './defaultRenderer';

export interface MarkdownContentProps {
  /** The Markdown text. */
  source: string;
  /** True while the message that holds the text is still arriving. */
  streaming?: boolean;
  /** The renderer. A shell passes its own, or one made from the default with its options. */
  renderer?: ReturnType<typeof createDefaultMarkdownRenderer>;
  testId?: string;
}

const defaultRenderer = createDefaultMarkdownRenderer();

/**
 * Markdown as the page renders it.
 *
 * While a reply arrives, the text grows with every token, and parsing it on
 * each would hold the page back, so the text is rendered when React has
 * time. What to do with Markdown that is not complete yet is the renderer's:
 * it is told that the message is still arriving.
 */
export function MarkdownContent({
  source,
  streaming = false,
  renderer = defaultRenderer,
  testId,
}: MarkdownContentProps) {
  const text = useDeferredValue(source);
  return (
    <div data-testid={testId} className="cl-markdown">
      {renderer.render(text, { streaming })}
    </div>
  );
}
