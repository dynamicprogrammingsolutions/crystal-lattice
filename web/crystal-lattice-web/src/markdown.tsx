import {
  createDefaultMarkdownRenderer,
  Link,
  MarkdownContent,
  type LinkAction,
  type MarkdownContentProps,
} from '@crystal-lattice/frontend-web-ui';

/** What a web link does in a browser. A file reference is text here: a browser has no editor. */
function linkActions(url: string): LinkAction[] {
  return [
    {
      id: 'open',
      kind: 'open',
      label: 'Open',
      run: async () => {
        window.open(url, '_blank', 'noopener,noreferrer');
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

/** The Markdown of a message on the web: the shared renderer, with the links of a browser. */
export function WebMarkdown(props: MarkdownContentProps) {
  return <MarkdownContent {...props} renderer={renderer} />;
}
