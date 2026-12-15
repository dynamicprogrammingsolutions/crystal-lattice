import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, expect, it } from 'vitest';
import type { ApiMessage } from '@crystal-lattice/frontend-sdk';

import { MessageBubble } from './MessageBubble';
import { MessageList } from './MessageList';

afterEach(cleanup);

it('renders a user message as a user bubble with its content', () => {
  render(<MessageBubble index={1} message={{ role: 'user', content: 'What is 2 + 2?' }} />);

  const row = screen.getByTestId('message-1');
  expect(row.getAttribute('data-role')).toBe('user');
  expect(row.textContent).toBe('What is 2 + 2?');
});

it('prefers the server display text over the raw content', () => {
  const message: ApiMessage = {
    role: 'assistant',
    content: 'raw draft',
    metadata: { display: { type: 'text', content: 'final answer' } },
  };

  render(<MessageBubble index={2} message={message} />);

  expect(screen.getByTestId('message-2-content').textContent).toBe('final answer');
});

it('keeps tool output collapsed with a hint until the user opens it', async () => {
  const message: ApiMessage = {
    role: 'tool',
    content: 'The complete tool output.\nSecond line.',
    metadata: { display: { single_line: 'add(2, 3)' } },
  };

  render(<MessageBubble index={3} message={message} />);

  expect(screen.getByTestId('message-3').getAttribute('data-role')).toBe('tool');
  expect(screen.queryByTestId('message-3-tool-content')).toBeNull();
  expect(screen.getByTestId('message-3-tool-hint').textContent).toBe('add(2, 3)');

  fireEvent.click(screen.getByTestId('message-3-tool-toggle'));

  expect((await screen.findByTestId('message-3-tool-content')).textContent).toBe(
    'The complete tool output.\nSecond line.',
  );
  expect(screen.queryByTestId('message-3-tool-hint')).toBeNull();
});

it('uses the first line of the tool output as the hint when the server gives no summary', () => {
  render(
    <MessageBubble
      index={4}
      message={{ role: 'tool', content: '\nfirst meaningful line\nmore' }}
    />,
  );

  expect(screen.getByTestId('message-4-tool-hint').textContent).toBe('first meaningful line');
});

it('always shows assistant content and keeps reasoning collapsed until opened', async () => {
  const message: ApiMessage = {
    role: 'assistant',
    content: 'The answer is 4.',
    metadata: { reasoning: 'Adding the numbers step by step.' },
  };

  render(<MessageBubble index={5} message={message} />);

  expect(screen.getByTestId('message-5-content').textContent).toBe('The answer is 4.');
  expect(screen.queryByTestId('message-5-reasoning-content')).toBeNull();
  // Collapsed: one line that previews the reasoning.
  expect(screen.getByTestId('message-5-reasoning-preview').textContent).toBe(
    ': Adding the numbers step by step.',
  );
  expect(screen.queryByTestId('message-5-reasoning-hint')).toBeNull();

  fireEvent.click(screen.getByTestId('message-5-reasoning-toggle'));

  expect((await screen.findByTestId('message-5-reasoning-content')).textContent).toBe(
    'Adding the numbers step by step.',
  );
  // Opened: the preview gives way to the full reasoning.
  expect(screen.queryByTestId('message-5-reasoning-preview')).toBeNull();
});

it('renders a system message and an unknown role without dropping content', () => {
  render(<MessageBubble index={6} message={{ role: 'system', content: 'System note' }} />);
  render(<MessageBubble index={7} message={{ role: 'developer', content: 'Developer note' }} />);

  expect(screen.getByTestId('message-6').getAttribute('data-role')).toBe('system');
  expect(screen.getByTestId('message-7').getAttribute('data-role')).toBe('developer');
  expect(screen.getByTestId('message-7').textContent).toBe('Developer note');
});

it('marks the in-progress assistant row', () => {
  render(<MessageBubble index={8} message={{ role: 'assistant', content: 'Stre' }} streaming />);

  expect(screen.getByTestId('streaming-message').contains(screen.getByTestId('message-8'))).toBe(
    true,
  );
});

it('shows the reasoning of an in-progress reply as a collapsed block', async () => {
  render(
    <MessageList
      messages={[]}
      streamingRow={{
        requestId: 'request-1',
        reasoning: 'Thinking it through.',
        content: '',
        metadata: null,
      }}
      loading={false}
      requestActive
      resetKey="session-1"
    />,
  );

  const row = screen.getByTestId('streaming-message');
  expect(within(row).getByTestId('message-0-reasoning-toggle').textContent).toBe(
    'Reasoning: Thinking it through.',
  );
  expect(within(row).queryByTestId('message-0-reasoning-content')).toBeNull();

  fireEvent.click(within(row).getByTestId('message-0-reasoning-toggle'));

  expect((await within(row).findByTestId('message-0-reasoning-content')).textContent).toBe(
    'Thinking it through.',
  );
});

it('previews reasoning of several lines as one line', () => {
  render(
    <MessageBubble
      index={9}
      message={{
        role: 'assistant',
        content: 'Done.',
        metadata: { reasoning: 'Line one.\n  Line two.\n\nLine three.' },
      }}
    />,
  );

  expect(screen.getByTestId('message-9-reasoning-preview').textContent).toBe(
    ': Line one. Line two. Line three.',
  );
});
