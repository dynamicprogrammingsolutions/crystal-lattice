import type { ComponentType, ReactNode } from 'react';

import {
  createDefaultMarkdownRenderer,
  Link,
  MarkdownContent,
  referenceText,
  type FileReference,
  type LinkAction,
  type MarkdownContentProps,
} from '@crystal-lattice/frontend-web-ui';

import type { HostActions } from './hostActions';
import { FILE_NAME, PROSE_FILE_PATH } from './linkRules';

/**
 * The Markdown of a message on VS Code: the shared renderer and the shared
 * link element, composed with what VS Code can do.
 *
 * - What becomes a file reference is decided in `linkRules.ts`.
 * - Which actions a link offers, and in what order, is the two lists below.
 * - What each action does is in `hostActions.ts`.
 */
export function createVsCodeMarkdown(host: HostActions): ComponentType<MarkdownContentProps> {
  // The way a click opens comes first; the rest follow, and the copy is last.
  const webLinkActions = (url: string): LinkAction[] => [
    { id: 'open', kind: 'open', label: 'Open', run: () => host.openExternal(url) },
    {
      id: 'open-in-vs-code',
      kind: 'open',
      label: 'Open in VS Code',
      run: () => host.openInEditor(url),
    },
    { id: 'copy', kind: 'copy', label: 'Copy link', run: () => host.copy(url) },
  ];

  const fileActions = (reference: FileReference): LinkAction[] => [
    { id: 'open', kind: 'open', label: 'Open', run: () => host.openFile(reference) },
    {
      id: 'copy',
      kind: 'copy',
      label: 'Copy path',
      run: () => host.copy(referenceText(reference)),
    },
  ];

  /** Where the position is in the file, for the popover. */
  const whereItIs = (reference: FileReference): ReactNode => {
    const place =
      reference.line === undefined
        ? ''
        : `Line ${reference.line}${reference.column === undefined ? '' : `, column ${reference.column}`}`;
    if (!reference.byNameOnly) {
      return place ? <span>{place}</span> : null;
    }
    return place
      ? `${place}, found by its name in the workspace`
      : 'Found by its name in the workspace';
  };

  const renderer = createDefaultMarkdownRenderer({
    copy: (text) => host.copy(text),
    proseFileReferences: PROSE_FILE_PATH,
    fileName: FILE_NAME,
    renderWebLink: (url, children) => (
      <Link
        text={url}
        actions={webLinkActions(url)}
        icon={<span className="codicon codicon-link-external" aria-hidden="true" />}
      >
        {children}
      </Link>
    ),
    renderFileReference: (reference, children, appearance) => (
      <Link
        text={referenceText(reference)}
        actions={fileActions(reference)}
        icon={<span className="codicon codicon-go-to-file" aria-hidden="true" />}
        appearance={appearance}
        popoverTitle="File"
        detail={whereItIs(reference)}
        testId="file-reference"
      >
        {children}
      </Link>
    ),
  });

  return function VsCodeMarkdown(props: MarkdownContentProps) {
    return <MarkdownContent {...props} renderer={renderer} />;
  };
}
