import {
  createDefaultMarkdownRenderer,
  Link,
  MarkdownContent,
  type LinkAction,
  type MarkdownContentProps,
} from '@crystal-lattice/frontend-web-ui';

import { getBridge } from './bridge';

/** What a web link does in the desktop application. A file reference is text here, until the application has an editor. */
function linkActions(url: string): LinkAction[] {
  // The way a click opens comes first; the copy is last.
  return [
    {
      id: 'open',
      kind: 'open',
      label: 'Open',
      run: async () => {
        // The application process opens it in the system browser.
        const opened = await getBridge().openExternalUrl(url);
        if (!opened) {
          throw new Error(`The desktop application did not open ${url}.`);
        }
      },
    },
    {
      id: 'copy',
      kind: 'copy',
      label: 'Copy link',
      run: () => navigator.clipboard.writeText(url),
    },
  ];
}

const renderer = createDefaultMarkdownRenderer({
  renderWebLink: (url, children) => (
    <Link text={url} actions={linkActions(url)}>
      {children}
    </Link>
  ),
});

/** The Markdown of a message on the desktop: the shared renderer, with the links of the application. */
export function DesktopMarkdown(props: MarkdownContentProps) {
  return <MarkdownContent {...props} renderer={renderer} />;
}
