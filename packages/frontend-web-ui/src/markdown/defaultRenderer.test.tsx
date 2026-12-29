import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';

import { MarkdownContent } from './MarkdownContent';
import { createDefaultMarkdownRenderer } from './defaultRenderer';
import { Link } from './elements/Link';
import { referenceText } from './references';
import type { FileReference } from './types';

afterEach(cleanup);

const MARKDOWN = [
  '## Heading',
  '',
  '- first',
  '- [x] done',
  '',
  '> quoted',
  '',
  '| a | b |',
  '| --- | --- |',
  '| 1 | 2 |',
  '',
  'Inline `code`.',
  '',
  '```ts',
  'const answer = 42;',
  '```',
].join('\n');

function renderIt(source: string, renderer = createDefaultMarkdownRenderer(), streaming = false) {
  const view = render(
    <MarkdownContent source={source} renderer={renderer} streaming={streaming} testId="markdown" />,
  );
  return { ...view, root: screen.getByTestId('markdown') };
}

/* How a shell composes links: its own patterns, actions, and icon, with the shared element. */

const NAME = /^[\w.+-]+\.(?:ts|md|json)$/;
const PROSE_PATH =
  /(?<![\w$/\\.@:-])[\w.+-]*(?:[\\/][\w.+-]+)+\.(?:ts|md|json)(?::\d+)?(?![\w/\\-])/g;

function shellRenderer(
  open: (target: string) => Promise<void>,
  copy: (text: string) => Promise<void>,
) {
  const icon = <span data-testid="shell-icon" />;
  return createDefaultMarkdownRenderer({
    copy,
    proseFileReferences: PROSE_PATH,
    fileName: NAME,
    renderWebLink: (url, children) => (
      <Link
        text={url}
        icon={icon}
        actions={[
          { id: 'copy', kind: 'copy', label: 'Copy link', run: () => copy(url) },
          { id: 'open', kind: 'open', label: 'Open', run: () => open(url) },
        ]}
      >
        {children}
      </Link>
    ),
    renderFileReference: (reference: FileReference, children, appearance) => (
      <Link
        text={referenceText(reference)}
        icon={icon}
        appearance={appearance}
        popoverTitle="File"
        testId="file"
        actions={[
          {
            id: 'copy',
            kind: 'copy',
            label: 'Copy path',
            run: () => copy(referenceText(reference)),
          },
          { id: 'open', kind: 'open', label: 'Open', run: () => open(referenceText(reference)) },
        ]}
      >
        {children}
      </Link>
    ),
  });
}

describe('the default renderer', () => {
  it('renders each construct of Markdown', () => {
    const { root } = renderIt(MARKDOWN);
    expect(within(root).getByRole('heading', { level: 2 }).textContent).toBe('Heading');
    expect(within(root).getAllByRole('listitem')).toHaveLength(2);
    expect((within(root).getByRole('checkbox') as HTMLInputElement).disabled).toBe(true);
    expect(within(root).getByText('quoted').closest('blockquote')).not.toBeNull();
    expect(
      within(root)
        .getAllByRole('columnheader')
        .map((cell) => cell.textContent),
    ).toEqual(['a', 'b']);
    expect(root.querySelector('code.cl-inline-code')?.textContent).toBe('code');
  });

  it('shows the language of a code block, highlights it, and copies it the way the shell gave', () => {
    const copy = vi.fn<(text: string) => Promise<void>>(async () => undefined);
    const { root } = renderIt(MARKDOWN, createDefaultMarkdownRenderer({ copy }));
    const block = within(root).getByTestId('code-block');
    expect(block.dataset.language).toBe('ts');
    expect(within(block).getByTestId('code-language').textContent).toBe('ts');
    expect(block.querySelector('.hljs-keyword')?.textContent).toBe('const');
    fireEvent.click(within(block).getByTestId('code-copy'));
    expect(copy).toHaveBeenCalledWith('const answer = 42;\n');
  });

  it('renders LaTeX math, inline and in a display block', () => {
    const { root } = renderIt(
      'Euler: $e^{i\\pi} + 1 = 0$.\n\n$$\n\\int_0^1 x\\,dx\n$$\n\n$$a + b$$\n\n```sh\necho "$$not math$$"\n```',
    );
    expect(root.querySelectorAll('.katex-display')).toHaveLength(2);
    expect(root.querySelector('p .katex')).not.toBeNull();
    // A display block on one line was put into the block form; a fence was left alone.
    expect(root.textContent).toContain('$$not math$$');
  });

  it('never runs content: raw HTML shows as text, and a script-like link is no link', () => {
    const { root } = renderIt(
      '<img src=x onerror="window.__pwned = true"> and <script>x</script>\n\n[bad](javascript:alert(1))',
    );
    expect(root.querySelector('img')).toBeNull();
    expect(root.querySelector('script')).toBeNull();
    expect(root.querySelector('a')).toBeNull();
    expect(root.textContent).toContain('<img src=x');
    expect((globalThis as { __pwned?: boolean }).__pwned).toBeUndefined();
  });

  it('leaves a web link a plain one, in a new tab, where a shell gives no element for it', () => {
    const { root } = renderIt('[docs](https://example.com/docs)');
    const link = within(root).getByRole('link', { name: 'docs' });
    expect(link.getAttribute('href')).toBe('https://example.com/docs');
    expect(link.getAttribute('target')).toBe('_blank');
    expect(within(root).queryByTestId('link-actions')).toBeNull();
  });

  it("renders a web link with the shell's element, which a click opens the shell's way", () => {
    const open = vi.fn<(target: string) => Promise<void>>(async () => undefined);
    const { root } = renderIt(
      '[docs](https://example.com/docs)',
      shellRenderer(open, async () => undefined),
    );
    const link = within(root).getByTestId('link');
    expect(link.getAttribute('title')).toBe('https://example.com/docs');
    // The target is a button, so the page goes nowhere by itself.
    expect(link.tagName).toBe('BUTTON');
    fireEvent.click(link);
    expect(open).toHaveBeenCalledWith('https://example.com/docs');
    expect(within(within(root).getByTestId('link-actions')).getByTestId('shell-icon')).toBeTruthy();
  });

  it("shows each form of a file reference with the shell's element, and nothing else", () => {
    const open = vi.fn<(target: string) => Promise<void>>(async () => undefined);
    const copy = vi.fn<(text: string) => Promise<void>>(async () => undefined);
    const { root } = renderIt(
      [
        'See [the guide](docs/guide.md), `NOTES.md:3`, and lib/util.ts:7 in prose.',
        'A path in a code block stays code:',
        '```sh',
        'cat src/keep/me.ts:1',
        '```',
        'Phrases stay phrases: npm install, and/or, e.g. this, example.com.',
        'A web link stays a web link: [docs](https://example.com/a.ts).',
      ].join('\n'),
      shellRenderer(open, copy),
    );
    expect(
      within(root)
        .getAllByTestId('file')
        .map((element) => element.textContent),
    ).toEqual(['the guide', 'NOTES.md:3', 'lib/util.ts:7']);
    expect(within(root).getByTestId('link').textContent).toBe('docs');

    fireEvent.click(within(root).getAllByTestId('file')[2]);
    expect(open).toHaveBeenCalledWith('lib/util.ts:7');
    fireEvent.click(within(root).getAllByTestId('file')[1]);
    expect(open).toHaveBeenCalledWith('NOTES.md:3');
    expect(
      within(root).getAllByTestId('file-actions')[1].querySelector('[data-testid="shell-icon"]'),
    ).toBeTruthy();
  });

  it('shows a file reference as the text it was written as where a shell gives no element for it', () => {
    const { root } = renderIt(
      'See [the guide](docs/guide.md), `NOTES.md`, and lib/util.ts:7.',
      createDefaultMarkdownRenderer({ proseFileReferences: PROSE_PATH, fileName: NAME }),
    );
    expect(root.querySelector('[data-testid="file"]')).toBeNull();
    expect(root.querySelector('[data-testid="link-actions"]')).toBeNull();
    expect(root.textContent).toBe('See the guide, NOTES.md, and lib/util.ts:7.');
    expect(within(root).getByText('NOTES.md').tagName).toBe('CODE');
  });

  it('closes what is incomplete while a message arrives, and leaves it once it is complete', () => {
    const cut = '```ts\nconst a = 1;\n```\n\nIt is **very good.';
    const streaming = renderIt(cut, createDefaultMarkdownRenderer(), true);
    expect(streaming.root.textContent).not.toContain('**');
    expect(within(streaming.root).getByTestId('code-block')).toBeTruthy();
    streaming.unmount();
    const complete = renderIt(cut);
    expect(complete.root.textContent).toContain('**very good.');
  });

  it('can do without highlighting and math', () => {
    const { root } = renderIt(
      '```ts\nconst a = 1;\n```\n\n$x^2$',
      createDefaultMarkdownRenderer({ highlight: false, math: false }),
    );
    expect(root.querySelector('.hljs-keyword')).toBeNull();
    expect(root.querySelector('.katex')).toBeNull();
    expect(root.querySelector('[data-testid="code-block"]')).toBeTruthy();
  });

  it('lets a shell replace a part of the rendering outright, and refuses a prose pattern that cannot find more than one', () => {
    const { root } = renderIt(
      '[docs](https://example.com)',
      createDefaultMarkdownRenderer({ components: { a: () => <b data-testid="mine">mine</b> } }),
    );
    expect(within(root).getByTestId('mine').textContent).toBe('mine');
    expect(() => createDefaultMarkdownRenderer({ proseFileReferences: /x/ })).toThrow(/g flag/);
  });
});
