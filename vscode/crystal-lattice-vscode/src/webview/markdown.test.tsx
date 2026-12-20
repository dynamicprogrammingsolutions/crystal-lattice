// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, describe, expect, it } from 'vitest';

import { parseFileReference, splitProseReferences } from '@crystal-lattice/frontend-web-ui';

import { createHostBridge } from './bridge';
import { createHostActions } from './hostActions';
import { createVsCodeMarkdown } from './markdown';
import { FILE_NAME, PROSE_FILE_PATH } from './linkRules';

/** The extension host's side of the channel, under the test's control. */
function createHostSide() {
  const posted: Array<Record<string, unknown>> = [];
  let deliver: ((message: unknown) => void) | null = null;
  const bridge = createHostBridge({
    post: (message) => {
      posted.push(message as Record<string, unknown>);
    },
    subscribe: (handler) => {
      deliver = handler;
      return () => {
        deliver = null;
      };
    },
  });
  return {
    bridge,
    posted,
    answer: (message: unknown) => deliver!(message),
    sent: (kind: string) => posted.find((message) => message.kind === kind),
  };
}

afterEach(cleanup);

const SOURCE = [
  'See [the docs](https://example.com/docs), `NOTES.md:3`, and docs/guide.md:2 in prose.',
  'Phrases stay phrases: npm install, and/or, e.g. this, example.com.',
].join('\n');

function renderMessage(source = SOURCE) {
  const host = createHostSide();
  const Markdown = createVsCodeMarkdown(createHostActions(host.bridge));
  const view = render(<Markdown source={source} />);
  return { ...view, host };
}

const prosePaths = (text: string): string[] =>
  splitProseReferences(text, PROSE_FILE_PATH)
    .filter((part) => typeof part !== 'string')
    .map((part) => (part as { text: string }).text);

describe('what becomes a file reference on VS Code', () => {
  it.each([
    'src/app/main.ts:42',
    '/Users/me/project/core.py:120',
    '~/notes/plan.md',
    './x.py',
    'C:\\src\\main.cs:10:5',
    'docs/index.md#L12',
  ])('finds the path in prose: %s', (text) => {
    expect(prosePaths(`See ${text} here.`)).toEqual([text]);
  });

  it.each([
    'npm install',
    'and/or',
    'e.g. this',
    'at 12:30',
    'see example.com',
    'a ratio of 3/4',
    'python 3.12/3.13',
    'localhost:3000/app.js',
    'a@b/c.d',
  ])('leaves the phrase in prose: %s', (text) => {
    expect(prosePaths(text)).toEqual([]);
  });

  it.each([
    ['MessageBubble.tsx', true],
    ['package.json', true],
    ['Makefile', true],
    ['Dockerfile', true],
    ['.gitignore', true],
    ['e.g.', false],
    ['3.14', false],
    ['npm install', false],
    ['example.com', false],
    ['file.unknownext', false],
  ])('knows a file name alone: %s → %s', (name, expected) => {
    expect(parseFileReference(name, FILE_NAME) !== null).toBe(expected);
  });
});

describe('the Markdown of a message on VS Code', () => {
  it("shows each form with the shared element, and VS Code's icons beside them", () => {
    renderMessage();
    expect(screen.getByTestId('link').textContent).toBe('the docs');
    expect(
      within(screen.getByTestId('link-actions')).getByText('', {
        selector: '.codicon-link-external',
      }),
    ).toBeTruthy();
    expect(screen.getAllByTestId('file-reference').map((element) => element.textContent)).toEqual([
      'NOTES.md:3',
      'docs/guide.md:2',
    ]);
    expect(screen.getAllByText('', { selector: '.codicon-go-to-file' })).toHaveLength(2);
    expect(document.body.textContent).toContain('npm install, and/or, e.g. this, example.com.');
  });

  it('opens a web link in the system browser, and offers its ways in the order of the shell', async () => {
    const { host } = renderMessage();
    fireEvent.click(screen.getByTestId('link'));
    expect(host.sent('openExternal')).toMatchObject({ url: 'https://example.com/docs' });
    host.answer({
      kind: 'openExternal',
      id: host.sent('openExternal')!.id,
      ok: true,
      opened: true,
    });
    await Promise.resolve();

    fireEvent.click(screen.getByTestId('link-actions'));
    expect(
      within(screen.getByTestId('link-popover'))
        .getAllByRole('button')
        .map((button) => button.textContent),
    ).toEqual(['Open', 'Open in VS Code', 'Copy link']);
    fireEvent.click(screen.getByTestId('link-open-in-vs-code'));
    expect(host.sent('openInEditor')).toMatchObject({ url: 'https://example.com/docs' });
    host.answer({ kind: 'openInEditor', id: host.sent('openInEditor')!.id, ok: true });
    await Promise.resolve();
  });

  it('opens a file through the host with its position, and copies its path as written', async () => {
    const { host } = renderMessage();
    fireEvent.click(screen.getAllByTestId('file-reference')[0]);
    expect(host.sent('reference.open')).toMatchObject({
      path: 'NOTES.md',
      line: 3,
      byNameOnly: true,
    });
    host.answer({
      kind: 'reference.open',
      id: host.sent('reference.open')!.id,
      ok: true,
      outcome: 'opened',
    });
    await Promise.resolve();

    // The icon beside a prose path says where the position is.
    fireEvent.click(screen.getAllByTestId('file-reference-actions')[1]);
    const popover = screen.getByTestId('file-reference-popover');
    // The address is the reference as it was written, position included: that is what gets copied.
    expect(within(popover).getByTestId('file-reference-address').textContent).toBe(
      'docs/guide.md:2',
    );
    expect(within(popover).getByTestId('file-reference-detail').textContent).toBe('Line 2');
    expect(
      within(popover)
        .getAllByRole('button')
        .map((button) => button.textContent),
    ).toEqual(['Open', 'Copy path']);

    // A right click offers the same two.
    expect(fireEvent.contextMenu(screen.getAllByTestId('file-reference')[1])).toBe(false);
    const menu = screen.getByTestId('file-reference-menu');
    expect(
      within(menu)
        .getAllByRole('menuitem')
        .map((item) => item.textContent),
    ).toEqual(['Open', 'Copy path']);
    fireEvent.click(within(menu).getByTestId('file-reference-menu-copy'));
    expect(host.sent('clipboard.write')).toMatchObject({ text: 'docs/guide.md:2' });
    host.answer({ kind: 'clipboard.write', id: host.sent('clipboard.write')!.id, ok: true });
    await Promise.resolve();
  });
});
