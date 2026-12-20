import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterAll, afterEach, describe, expect, it } from 'vitest';
import type { KeyValueStore } from '@crystal-lattice/frontend-sdk';

import { CrystalLatticeApp } from '../app/CrystalLatticeApp';
import { createFetchDirectBackend } from '../platform/directBackend';
import type { PlatformAdapters } from '../platform/platformAdapters';
import {
  startBackendServer,
  type StartedServer,
} from '../../../frontend-sdk/src/integration/harness';

/**
 * Runs the production UI against a real server through the production SDK
 * path: `FetchTransport` and `RestAgentBackend`, created by the web platform's
 * own direct-backend function.
 *
 * The servers use the same credential-free providers as the SDK's own
 * integration tests.
 */

/** Streams text chunks, so a reply is visible while it is being produced. */
const STREAMING_SERVER_CONFIG = {
  providers: {
    test_provider: {
      provider: 'deterministic_stream',
      model: 'test-model',
      timeout: 60,
      // Slow enough that the reply is seen while it is still streaming.
      stream_chunk_count: 20,
      stream_chunk_delay_ms: 300,
    },
  },
  plugins: ['plugins.deterministic_stream_provider.DeterministicStreamProvider'],
  agents: { default: { provider: 'test_provider' } },
};

/** A provider and a calculator tool, as in the SDK's backend integration test. */
const TOOL_LOOP_SERVER_CONFIG = {
  providers: {
    dummy: {
      provider: 'dummy_provider',
      model: 'dummy-model',
      sleep_per_char: 0.01,
    },
  },
  plugins: ['tests.dummy_provider.DummyProvider', 'tests.dummy_tool.DummyCalculator'],
  agents: { default: { provider: 'dummy' } },
};

const servers: StartedServer[] = [];

function createAdapters(): PlatformAdapters {
  const values = new Map<string, string>();
  const storage: KeyValueStore = {
    get: async (key) => values.get(key) ?? null,
    set: async (key, value) => {
      values.set(key, value);
    },
    delete: async (key) => {
      values.delete(key);
    },
  };
  return {
    storage,
    createDirectBackend: createFetchDirectBackend,
  };
}

async function startServer(config: Record<string, unknown>, enableTestControl = false) {
  const started = await startBackendServer({ config, enableTestControl });
  servers.push(started);
  return started;
}

async function connectToServer(started: StartedServer): Promise<void> {
  fireEvent.change(screen.getByTestId('connection-host'), { target: { value: '127.0.0.1' } });
  fireEvent.change(screen.getByTestId('connection-port'), {
    target: { value: String(started.port) },
  });
  fireEvent.click(screen.getByTestId('connection-connect'));
  await waitFor(
    () => expect(screen.getByTestId('connection-status').textContent).toBe('Connected'),
    { timeout: 15000 },
  );
}

/** Creates a session through the UI and returns its id once the list shows it selected. */
async function createSessionThroughUi(): Promise<string> {
  fireEvent.click(screen.getByTestId('sessions-new'));
  await screen.findByTestId('conversation-view');
  return waitFor(() => {
    const row = document.querySelector<HTMLElement>(
      '[aria-current="true"][data-testid^="session-row-"]',
    );
    if (!row?.dataset.testid) {
      throw new Error('The new session is not listed yet.');
    }
    return row.dataset.testid.slice('session-row-'.length);
  });
}

function messageRoles(): Array<string | null> {
  return Array.from(document.querySelectorAll('[data-testid^="message-"][data-role]')).map((row) =>
    row.getAttribute('data-role'),
  );
}

afterEach(cleanup);

afterAll(async () => {
  for (const started of servers.splice(0)) {
    await started.stop();
  }
});

describe('core loop against a real server', () => {
  it('connects, lists the session it creates, and streams a reply into the transcript', async () => {
    const started = await startServer(STREAMING_SERVER_CONFIG);

    render(<CrystalLatticeApp adapters={createAdapters()} />);

    expect(screen.getByTestId('connection-status').textContent).toBe('Not connected');

    await connectToServer(started);
    const sessionId = await createSessionThroughUi();

    // Created and listed.
    expect(screen.getByTestId(`session-row-${sessionId}`)).toBeTruthy();

    fireEvent.change(screen.getByTestId('composer-input'), {
      target: { value: 'stream this please' },
    });
    fireEvent.click(screen.getByTestId('composer-send'));

    // Sent: the user's message is the first row of the transcript.
    await waitFor(
      () => {
        expect(messageRoles()[0]).toBe('user');
        expect(document.querySelector('[data-testid="message-0"]')?.textContent).toBe(
          'stream this please',
        );
      },
      { timeout: 15000 },
    );

    // Streamed: the in-progress row shows reply text before the reply is a message.
    await waitFor(
      () => {
        const streaming = document.querySelector('[data-testid="streaming-message"]');
        // The last chunk and the final message can arrive in one polled batch,
        // so the streaming row is only ever seen with part of the reply.
        if (!streaming?.textContent?.trim()) {
          throw new Error('The streaming row does not show reply text yet.');
        }
      },
      { timeout: 20000 },
    );

    // Finished: the reply is an assistant message and nothing is in progress.
    await waitFor(
      () => {
        expect(messageRoles()).toEqual(['user', 'assistant']);
        expect(document.querySelector('[data-testid="message-1-content"]')?.textContent).toContain(
          'stream this please',
        );
      },
      { timeout: 30000 },
    );
    expect(document.querySelector('[data-testid="streaming-message"]')).toBeNull();
    expect(document.querySelector('[data-testid="request-active"]')).toBeNull();
    expect(document.querySelector('[data-testid="request-error"]')).toBeNull();
    expect((screen.getByTestId('composer-input') as HTMLTextAreaElement).value).toBe('');

    // Message limit: load only the newest message, as the reference applications do.
    fireEvent.click(screen.getByTestId('conversation-message-limit'));
    fireEvent.change(await screen.findByTestId('range-start'), {
      target: { value: '-1' },
    });
    fireEvent.click(screen.getByTestId('range-apply'));

    await waitFor(() => expect(messageRoles()).toEqual(['assistant']), { timeout: 15000 });
  });

  it('renders a reply as Markdown when the server sends Markdown', async () => {
    const started = await startServer(STREAMING_SERVER_CONFIG);
    render(<CrystalLatticeApp adapters={createAdapters()} />);
    await connectToServer(started);
    await createSessionThroughUi();

    // The server's reply carries the user's text back, so this is a real
    // server sending Markdown, in chunks as it streams.
    const markdown = [
      'A message in Markdown.',
      '',
      '## Heading from the server',
      '',
      '- first',
      '- second',
      '',
      '| a | b |',
      '| --- | --- |',
      '| 1 | 2 |',
      '',
      '```ts',
      'const answer = 42;',
      '```',
      '',
      'Inline `code` and $x^2$ math.',
    ].join('\n');
    fireEvent.change(screen.getByTestId('composer-input'), { target: { value: markdown } });
    fireEvent.click(screen.getByTestId('composer-send'));

    await waitFor(
      () => {
        expect(messageRoles()).toEqual(['user', 'assistant']);
        expect(document.querySelector('[data-testid="streaming-message"]')).toBeNull();
      },
      { timeout: 30000 },
    );

    const reply = document.querySelector('[data-testid="message-1-content"]') as HTMLElement;
    expect(within(reply).getByRole('heading', { level: 2 }).textContent).toBe(
      'Heading from the server',
    );
    expect(within(reply).getAllByRole('listitem')).toHaveLength(2);
    expect(within(reply).getByRole('table').textContent).toBe('ab12');
    expect(within(reply).getByTestId('code-language').textContent).toBe('ts');
    expect(reply.querySelector('.hljs-keyword')?.textContent).toBe('const');
    expect(reply.querySelector('.katex')).not.toBeNull();
    expect(reply.querySelector('[data-testid="request-error"]')).toBeNull();

    // The user's own message is Markdown too, and its text is still exactly what was sent.
    const own = document.querySelector('[data-testid="message-0"]') as HTMLElement;
    expect(within(own).getByRole('heading', { level: 2 }).textContent).toBe(
      'Heading from the server',
    );
    expect(within(own).getByTestId('code-block')).toBeTruthy();

    // Nothing of the message ran.
    expect(document.querySelector('[data-testid="message-1-content"] script')).toBeNull();
  });

  it('renders a tool result collapsed until the user opens it', async () => {
    const started = await startServer(TOOL_LOOP_SERVER_CONFIG, true);

    render(<CrystalLatticeApp adapters={createAdapters()} />);

    await connectToServer(started);
    const sessionId = await createSessionThroughUi();

    // Seed a pending tool call the way the SDK's own backend test does.
    const seeded = await fetch(
      `${started.baseUrl}/__test/sessions/${encodeURIComponent(sessionId)}/inject_pending_tool_call`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          assistant_content: 'Running tools.',
          tool_name: 'add',
          arguments: { a: 2, b: 3 },
        }),
      },
    );
    expect(seeded.ok).toBe(true);

    fireEvent.click(screen.getByTestId('composer-resend'));

    const toolRow = await waitFor(
      () => {
        const row = document.querySelector<HTMLElement>('[data-role="tool"]');
        if (!row?.dataset.testid) {
          throw new Error('The tool result is not in the transcript yet.');
        }
        return row;
      },
      { timeout: 30000 },
    );

    // Collapsed by default, with a hint and without the body.
    const testId = toolRow.dataset.testid;
    expect(document.querySelector(`[data-testid="${testId}-tool-content"]`)).toBeNull();
    expect(
      document.querySelector(`[data-testid="${testId}-tool-hint"]`)?.textContent?.trim().length,
    ).toBeGreaterThan(0);

    fireEvent.click(document.querySelector<HTMLElement>(`[data-testid="${testId}-tool-toggle"]`)!);

    // Opened: the tool output is shown. The calculator was asked for 2 + 3.
    await waitFor(
      () =>
        expect(
          document.querySelector(`[data-testid="${testId}-tool-content"]`)?.textContent,
        ).toContain('5'),
      { timeout: 10000 },
    );
  });
});
