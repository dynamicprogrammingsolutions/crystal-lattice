import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, expect, it } from 'vitest';
import type { ApiMessage } from '@crystal-lattice/frontend-sdk';

import { MessageBubble } from '../app/messages/MessageBubble';

afterEach(cleanup);

function message(role: 'user' | 'assistant', content: string): ApiMessage {
  return { role, content } as ApiMessage;
}

function renderBubble(messages: ApiMessage[]) {
  render(
    <>
      {messages.map((item, index) => (
        <MessageBubble key={index} index={index} message={item} />
      ))}
    </>,
  );
}

it('renders user and assistant content as Markdown, and the bubble text stays the message', () => {
  renderBubble([
    message('user', 'A **bold** word and `inline`.'),
    message('assistant', '## Answer\n\n- one'),
  ]);
  const user = screen.getByTestId('message-0');
  expect(within(user).getByText('bold').tagName).toBe('STRONG');
  expect(within(user).getByText('inline').tagName).toBe('CODE');
  // The way to the source sits below the bubble, not in it.
  expect(user.textContent).toBe('A bold word and inline.');
  expect(screen.getByTestId('message-1-content').querySelector('h2')?.textContent).toBe('Answer');
});

it('switches a message between its rendered form and its source, in a row of its own below it', () => {
  renderBubble([message('assistant', 'A **bold** word.')]);
  const bubble = screen.getByTestId('message-0');
  const toggle = screen.getByTestId('message-0-source-toggle');
  expect(bubble.compareDocumentPosition(toggle) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  expect(toggle.parentElement?.parentElement?.className).not.toContain('absolute');

  fireEvent.click(toggle);
  const source = screen.getByTestId('message-0');
  expect(source.dataset.source).toBe('true');
  expect(source.textContent).toBe('A **bold** word.');
  expect(screen.getByTestId('message-0-source-toggle').textContent).toBe('Show rendered');

  fireEvent.click(screen.getByTestId('message-0-source-toggle'));
  expect(screen.getByTestId('message-0').dataset.source).toBeUndefined();
  expect(screen.getByTestId('message-0').textContent).toBe('A bold word.');
});
