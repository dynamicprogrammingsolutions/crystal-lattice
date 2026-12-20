import type { Element, ElementContent, Root, RootContent } from 'hast';

import { splitProseReferences } from './references';

/** Text inside these keeps its meaning as written: code, and what is a link already. */
const LEAVE_ALONE = new Set(['a', 'code', 'pre', 'script', 'style']);

type Parent = Root | Element;

/**
 * Marks each match of a pattern in prose as a link (`a` with
 * `data-file-reference`), for the part of the renderer that shows file
 * references. The pattern is the shell's. Code, and text that is a link
 * already, are left as they are.
 */
export function rehypeProseFileReferences(pattern: RegExp) {
  return (tree: Root) => {
    transform(tree, pattern);
  };
}

function transform(parent: Parent, pattern: RegExp): void {
  const next: Array<ElementContent | RootContent> = [];
  for (const child of parent.children) {
    if (child.type === 'text') {
      if (LEAVE_ALONE.has(parent.type === 'root' ? '' : parent.tagName)) {
        next.push(child);
        continue;
      }
      for (const part of splitProseReferences(child.value, pattern)) {
        next.push(
          typeof part === 'string'
            ? { type: 'text', value: part }
            : {
                type: 'element',
                tagName: 'a',
                properties: { 'data-file-reference': part.text },
                children: [{ type: 'text', value: part.text }],
              },
        );
      }
      continue;
    }
    if (child.type === 'element') {
      transform(child, pattern);
    }
    next.push(child);
  }
  parent.children = next;
}
