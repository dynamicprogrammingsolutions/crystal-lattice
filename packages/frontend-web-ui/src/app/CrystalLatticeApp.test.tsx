import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi, type Mock } from 'vitest';
import type {
  AgentBackend,
  Event,
  IndexedMessage,
  KeyValueStore,
  SessionSummary,
} from '@crystal-lattice/frontend-sdk';

import { CrystalLatticeApp } from './CrystalLatticeApp';
import type { PlatformAdapters } from '../platform/platformAdapters';
import type { UiComponents } from './UiComponents';
import type { LayoutComponent } from './layout/types';
import { NarrowLayout } from './layout/NarrowLayout';

afterEach(cleanup);

function createMemoryStore(): KeyValueStore {
  const values = new Map<string, string>();
  return {
    get: async (key) => values.get(key) ?? null,
    set: async (key, value) => {
      values.set(key, value);
    },
    delete: async (key) => {
      values.delete(key);
    },
  };
}

const DEFAULT_SESSIONS: SessionSummary[] = [
  {
    session_id: 'session-1',
    modified: 1_700_000_000,
    preview: 'first session',
    presentation: { title: 'First session', subtitle: null, meta: null },
  },
];

const DEFAULT_MESSAGES: IndexedMessage[] = [
  { index: 0, message: { role: 'user', content: 'earlier question' } },
  { index: 1, message: { role: 'assistant', content: 'earlier answer' } },
];

interface StubBackendOptions {
  agents?: string[];
  sessions?: SessionSummary[];
  messages?: IndexedMessage[];
  /** Makes connection validation fail with this error. */
  listAgentsError?: Error;
  /** Events returned by every poll. */
  events?: Event[];
}

type BackendMethod<Name extends keyof AgentBackend> = Extract<
  AgentBackend[Name],
  (...args: never[]) => unknown
>;

/** A backend with the surface the application uses; every call is recorded. */
interface StubBackend {
  listAgents: Mock<BackendMethod<'listAgents'>>;
  listSessions: Mock<BackendMethod<'listSessions'>>;
  createSession: Mock<BackendMethod<'createSession'>>;
  getSessionAgent: Mock<BackendMethod<'getSessionAgent'>>;
  listMessages: Mock<BackendMethod<'listMessages'>>;
  listEvents: Mock<BackendMethod<'listEvents'>>;
  getLatestEventId: Mock<BackendMethod<'getLatestEventId'>>;
  sendMessage: Mock<BackendMethod<'sendMessage'>>;
  send: Mock<BackendMethod<'send'>>;
  appendMessage: Mock<BackendMethod<'appendMessage'>>;
  cancelRequest: Mock<BackendMethod<'cancelRequest'>>;
}

function createStubBackend(options: StubBackendOptions = {}): StubBackend {
  const stub = {
    kind: 'rest' as const,
    getCapabilities: () => ({
      featureCompletions: false,
      sessionUiSchema: false,
      sessionConfigOverrides: false,
      sessionPlugins: false,
      applicationActions: false,
      applicationConfig: false,
    }),
    listAgents: vi.fn<BackendMethod<'listAgents'>>(async () => {
      if (options.listAgentsError) {
        throw options.listAgentsError;
      }
      return options.agents ?? ['default'];
    }),
    listSessions: vi.fn<BackendMethod<'listSessions'>>(
      async () => options.sessions ?? DEFAULT_SESSIONS,
    ),
    createSession: vi.fn<BackendMethod<'createSession'>>(async () => ({
      session: { session_id: 'session-new' },
    })),
    getSessionAgent: vi.fn<BackendMethod<'getSessionAgent'>>(async () => 'default'),
    listMessages: vi.fn<BackendMethod<'listMessages'>>(async () => ({
      messages: options.messages ?? DEFAULT_MESSAGES,
      cursorEventId: null,
      activeRequestId: null,
    })),
    listEvents: vi.fn<BackendMethod<'listEvents'>>(async () => ({
      events: options.events ?? [],
      latestEventId: options.events?.length ? 'event-1' : null,
      cursorExpired: false,
    })),
    getLatestEventId: vi.fn<BackendMethod<'getLatestEventId'>>(async () => null),
    sendMessage: vi.fn<BackendMethod<'sendMessage'>>(async () => ({
      status: 'ok',
      request_id: 'request-1',
    })),
    send: vi.fn<BackendMethod<'send'>>(async () => ({ status: 'ok', request_id: 'request-2' })),
    appendMessage: vi.fn<BackendMethod<'appendMessage'>>(async () => undefined),
    cancelRequest: vi.fn<BackendMethod<'cancelRequest'>>(async () => undefined),
  };
  return stub;
}

/** The stub is a stand-in for the backend contract, not an implementation of all of it. */
function asBackend(stub: StubBackend): AgentBackend {
  return stub as unknown as AgentBackend;
}

interface Harness {
  backends: StubBackend[];
  store: KeyValueStore;
}

function renderApp(
  options: {
    createBackend?: (baseUrl: string) => StubBackend;
    defaultAddress?: { host: string; port: string };
    components?: Partial<UiComponents>;
    connectionHint?: string;
  } = {},
): Harness {
  const harness: Harness = { backends: [], store: createMemoryStore() };
  const adapters: PlatformAdapters = {
    storage: harness.store,
    createDirectBackend: (baseUrl: string) => {
      const stub = options.createBackend?.(baseUrl) ?? createStubBackend();
      harness.backends.push(stub);
      return asBackend(stub);
    },
  };
  render(
    <CrystalLatticeApp
      adapters={adapters}
      components={options.components}
      defaultAddress={options.defaultAddress}
      connectionHint={options.connectionHint}
    />,
  );
  return harness;
}

function setAddress(host: string, port: string): void {
  fireEvent.change(screen.getByTestId('connection-host'), { target: { value: host } });
  fireEvent.change(screen.getByTestId('connection-port'), { target: { value: port } });
}

async function connectTo(host: string, port: string): Promise<void> {
  setAddress(host, port);
  fireEvent.click(screen.getByTestId('connection-connect'));
  await waitFor(() =>
    expect(screen.getByTestId('connection-status').textContent).toBe('Connected'),
  );
}

describe('CrystalLatticeApp', () => {
  it('starts disconnected with the shared default address', () => {
    renderApp();

    expect(screen.getByTestId('connection-status').textContent).toBe('Not connected');
    expect((screen.getByTestId('connection-host') as HTMLInputElement).value).toBe('localhost');
    expect((screen.getByTestId('connection-port') as HTMLInputElement).value).toBe('8080');
    expect(screen.getByTestId('sessions-disconnected')).toBeTruthy();
    expect(screen.getByTestId('conversation-placeholder')).toBeTruthy();
    expect(screen.queryByTestId('layout-desktop')).toBeTruthy();
  });

  it('prefills the connect form with the address the host provides', () => {
    renderApp({ defaultAddress: { host: '127.0.0.1', port: '5173' } });

    expect((screen.getByTestId('connection-host') as HTMLInputElement).value).toBe('127.0.0.1');
    expect((screen.getByTestId('connection-port') as HTMLInputElement).value).toBe('5173');
  });

  it('connects, lists sessions, and shows a session transcript', async () => {
    const harness = renderApp();

    await connectTo('127.0.0.1', '57889');

    expect(harness.backends[0].listAgents).toHaveBeenCalled();
    expect(screen.getByTestId('connection-active-manual-127.0.0.1:57889').textContent).toBe(
      '127.0.0.1:57889',
    );
    const row = await screen.findByTestId('session-row-session-1');
    expect(row.textContent).toContain('First session');

    fireEvent.click(row);

    expect((await screen.findByTestId('message-1')).textContent).toBe('earlier answer');
    expect(screen.getByTestId('conversation-title').textContent).toBe('First session');
    expect(harness.backends[0].listMessages).toHaveBeenCalledWith('session-1', { start: -50 });
  });

  it('saves the connection and offers it again on the next start', async () => {
    const store = createMemoryStore();

    const adapters = {
      storage: store,
      createDirectBackend: () => asBackend(createStubBackend()),
    };
    const first = render(<CrystalLatticeApp adapters={adapters} />);
    await connectTo('10.0.0.5', '8080');
    first.unmount();

    render(<CrystalLatticeApp adapters={adapters} />);

    expect(await screen.findByTestId('connection-saved-manual-10.0.0.5:8080')).toBeTruthy();
  });

  it("uses the shell's Markdown where it gave one", async () => {
    renderApp({
      components: { Markdown: () => <p data-testid="shell-markdown">from the shell</p> },
    });
    await connectTo('127.0.0.1', '57889');
    fireEvent.click(await screen.findByTestId('session-row-session-1'));
    // Once for each message of the transcript.
    expect(await screen.findAllByTestId('shell-markdown')).toHaveLength(2);
  });

  it('keeps the current connection when a new one fails, and shows why', async () => {
    renderApp({
      createBackend: (baseUrl) =>
        baseUrl.includes(':9999')
          ? createStubBackend({ listAgentsError: new Error('Connection refused') })
          : createStubBackend(),
    });

    await connectTo('127.0.0.1', '57889');
    await screen.findByTestId('session-row-session-1');

    await connectTo('127.0.0.1', '9999').catch(() => undefined);

    await waitFor(() =>
      expect(screen.getByTestId('connection-error').textContent).toBe('Connection refused'),
    );
    expect(screen.getByTestId('connection-status').textContent).toBe('Connected');
    expect(screen.getByTestId('connection-active-manual-127.0.0.1:57889')).toBeTruthy();
    expect(screen.getByTestId('session-row-session-1')).toBeTruthy();
  });

  it('explains a server that answered but admits no page from this one, with the hint of the shell', async () => {
    // The browser's own failure is opaque; the page asks the address, with a
    // request any server answers, whether something is there.
    const probe = vi.fn(async () => undefined);
    vi.stubGlobal('fetch', probe);
    try {
      renderApp({
        createBackend: () =>
          createStubBackend({ listAgentsError: new TypeError('Failed to fetch') }),
        connectionHint: 'A hint of the shell.',
      });
      await connectTo('127.0.0.1', '57743').catch(() => undefined);
      await waitFor(() =>
        expect(screen.getByTestId('connection-error').textContent).toContain(
          'The server at 127.0.0.1:57743 answered, but not to this page',
        ),
      );
      expect(screen.getByTestId('connection-error').textContent).toContain('A hint of the shell.');
      expect(probe).toHaveBeenCalledWith(
        'http://127.0.0.1:57743/',
        expect.objectContaining({ mode: 'no-cors' }),
      );
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it('says that nothing answers where nothing does', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => {
        throw new TypeError('Failed to fetch');
      }),
    );
    try {
      renderApp({
        createBackend: () =>
          createStubBackend({ listAgentsError: new TypeError('Failed to fetch') }),
      });
      await connectTo('127.0.0.1', '57744').catch(() => undefined);
      expect((await screen.findByTestId('connection-error')).textContent).toContain(
        'No server answers at http://127.0.0.1:57744',
      );
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it('names an address that answers, but not as the server', async () => {
    renderApp({
      createBackend: () =>
        createStubBackend({ listAgentsError: new Error('HTTP 502 GET /agents:') }),
    });
    await connectTo('127.0.0.1', '5173').catch(() => undefined);
    expect((await screen.findByTestId('connection-error')).textContent).toContain(
      "Something answered at 127.0.0.1:5173, but not as this app's server (HTTP 502)",
    );
  });

  it('rejects an invalid port before contacting any server', async () => {
    const harness = renderApp();

    setAddress('127.0.0.1', 'not-a-port');
    fireEvent.click(screen.getByTestId('connection-connect'));

    expect((await screen.findByTestId('connection-error')).textContent).toContain('port');
    expect(harness.backends).toHaveLength(0);
  });

  it('creates a session through the backend and selects it', async () => {
    const harness = renderApp();

    await connectTo('127.0.0.1', '57889');
    await screen.findByTestId('session-row-session-1');

    fireEvent.click(screen.getByTestId('sessions-new'));

    expect((await screen.findByTestId('conversation-title')).textContent).toBe('New session');
    expect(harness.backends[0].createSession).toHaveBeenCalledTimes(1);
    expect(harness.backends[0].listMessages).toHaveBeenCalledWith('session-new', { start: -50 });
  });

  it('sends with an idempotency key, then cancels the active request', async () => {
    const harness = renderApp();

    await connectTo('127.0.0.1', '57889');
    fireEvent.click(await screen.findByTestId('session-row-session-1'));
    const composer = await screen.findByTestId('composer-input');

    fireEvent.change(composer, { target: { value: 'hello there' } });
    fireEvent.click(screen.getByTestId('composer-send'));

    await waitFor(() => expect(harness.backends[0].sendMessage).toHaveBeenCalledTimes(1));
    const params = harness.backends[0].sendMessage.mock.calls[0][1];
    expect(params.message).toEqual({ role: 'user', content: 'hello there' });
    expect(params.idempotencyKey?.length ?? 0).toBeGreaterThan(0);

    // A request is active and none of it has arrived yet: the indicator shows.
    expect(await screen.findByTestId('request-active')).toBeTruthy();

    const cancel = await screen.findByTestId('composer-cancel');
    expect((screen.getByTestId('composer-send') as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(cancel);

    await waitFor(() =>
      expect(harness.backends[0].cancelRequest).toHaveBeenCalledWith('request-1'),
    );
  });

  it('stays connected when a connection is made before saved connections finish loading', async () => {
    // Saved connections resolve slowly, and the user connects before they do.
    const values = new Map<string, string>();
    const slowStore: KeyValueStore = {
      get: async (key) => {
        await new Promise((resolve) => setTimeout(resolve, 60));
        return values.get(key) ?? null;
      },
      set: async (key, value) => {
        values.set(key, value);
      },
      delete: async (key) => {
        values.delete(key);
      },
    };

    render(
      <CrystalLatticeApp
        adapters={{
          storage: slowStore,
          createDirectBackend: () => asBackend(createStubBackend()),
        }}
      />,
    );
    await connectTo('127.0.0.1', '57889');

    // The slower read of saved connections finishes after the connection was made.
    await new Promise((resolve) => setTimeout(resolve, 150));

    expect(screen.getByTestId('connection-status').textContent).toBe('Connected');
    expect(screen.getByTestId('connection-active-manual-127.0.0.1:57889')).toBeTruthy();
    expect(JSON.parse(values.get('clc_connections_v1') ?? '[]')).toHaveLength(1);
  });

  it('appends a message without starting a request', async () => {
    const harness = renderApp();

    await connectTo('127.0.0.1', '57889');
    fireEvent.click(await screen.findByTestId('session-row-session-1'));
    fireEvent.change(await screen.findByTestId('composer-input'), {
      target: { value: 'note to self' },
    });

    fireEvent.click(screen.getByTestId('composer-append'));

    await waitFor(() => expect(harness.backends[0].appendMessage).toHaveBeenCalledTimes(1));
    expect(harness.backends[0].appendMessage.mock.calls[0].slice(0, 2)).toEqual([
      'session-1',
      { role: 'user', content: 'note to self' },
    ]);
    expect(harness.backends[0].sendMessage).not.toHaveBeenCalled();
    expect(harness.backends[0].send).not.toHaveBeenCalled();
    await waitFor(() =>
      expect((screen.getByTestId('composer-input') as HTMLTextAreaElement).value).toBe(''),
    );
  });

  it('submits on Enter and keeps Shift+Enter for a new line', async () => {
    const harness = renderApp();

    await connectTo('127.0.0.1', '57889');
    fireEvent.click(await screen.findByTestId('session-row-session-1'));
    const composer = await screen.findByTestId('composer-input');
    fireEvent.change(composer, { target: { value: 'line one' } });

    fireEvent.keyDown(composer, { key: 'Enter', shiftKey: true });
    expect(harness.backends[0].sendMessage).not.toHaveBeenCalled();

    fireEvent.keyDown(composer, { key: 'Enter' });
    await waitFor(() => expect(harness.backends[0].sendMessage).toHaveBeenCalledTimes(1));
  });

  it('reports a failed request with its error detail', async () => {
    renderApp({
      createBackend: () =>
        createStubBackend({
          events: [
            {
              event_id: 'event-1',
              type: 'error',
              session_id: 'session-1',
              request_id: 'request-1',
              detail: 'Provider unavailable',
            },
          ],
        }),
    });

    await connectTo('127.0.0.1', '57889');
    fireEvent.click(await screen.findByTestId('session-row-session-1'));
    fireEvent.change(await screen.findByTestId('composer-input'), {
      target: { value: 'try this' },
    });
    fireEvent.click(screen.getByTestId('composer-send'));

    // The error arrives through the event poll, which runs about once a second.
    const error = await screen.findByTestId('request-error', {}, { timeout: 8000 });
    expect(error.textContent).toContain('Provider unavailable');
  });

  it('creates the session directly when the server offers one agent', async () => {
    const harness = renderApp();

    // Its own address: the shared SDK caches agents per connection.
    await connectTo('127.0.0.1', '58004');
    await screen.findByTestId('session-row-session-1');
    // Once to validate the connection, once to load the server's agents.
    await waitFor(() => expect(harness.backends[0].listAgents).toHaveBeenCalledTimes(2));

    fireEvent.click(screen.getByTestId('sessions-new'));

    expect(await screen.findByTestId('conversation-view')).toBeTruthy();
    // The session is created with the one agent the server offers.
    expect(harness.backends[0].createSession).toHaveBeenCalledWith({ agentId: 'default' });
    expect(screen.queryByTestId('agent-picker')).toBeNull();
  });

  it('lets the user choose the agent when the server offers more than one', async () => {
    const harness = renderApp({
      createBackend: () => createStubBackend({ agents: ['default', 'writer'] }),
    });

    // Its own address: the shared SDK caches agents per connection.
    await connectTo('127.0.0.1', '58001');
    await screen.findByTestId('session-row-session-1');
    await waitFor(() => expect(harness.backends[0].listAgents).toHaveBeenCalledTimes(2));

    fireEvent.click(screen.getByTestId('sessions-new'));

    // Nothing is created until the user chooses.
    expect(await screen.findByTestId('agent-picker')).toBeTruthy();
    expect(harness.backends[0].createSession).not.toHaveBeenCalled();
    expect(screen.getByTestId('agent-option-default').textContent).toBe('default');
    expect(screen.getByTestId('agent-option-writer').textContent).toBe('writer');

    fireEvent.click(screen.getByTestId('agent-option-writer'));

    expect(await screen.findByTestId('conversation-view')).toBeTruthy();
    expect(harness.backends[0].createSession).toHaveBeenCalledWith({ agentId: 'writer' });
    expect(screen.queryByTestId('agent-picker')).toBeNull();
  });

  it('creates nothing when the agent picker is cancelled', async () => {
    const backend = createStubBackend({ agents: ['default', 'writer'] });
    renderApp({ createBackend: () => backend });

    // Its own address: the shared SDK caches agents per connection.
    await connectTo('127.0.0.1', '58002');
    await screen.findByTestId('session-row-session-1');
    await waitFor(() => expect(backend.listAgents).toHaveBeenCalledTimes(2));
    fireEvent.click(screen.getByTestId('sessions-new'));
    await screen.findByTestId('agent-picker');

    fireEvent.click(screen.getByTestId('agent-picker-cancel'));

    await waitFor(() => expect(screen.queryByTestId('agent-picker')).toBeNull());
    expect(backend.createSession).not.toHaveBeenCalled();
    expect(screen.getByTestId('conversation-placeholder')).toBeTruthy();
  });

  it('offers the agents of the new connection, not those of the previous one', async () => {
    renderApp({
      createBackend: (baseUrl) =>
        baseUrl.includes(':58003')
          ? createStubBackend({ agents: ['default', 'writer'] })
          : createStubBackend(),
    });

    await connectTo('127.0.0.1', '58005');
    await screen.findByTestId('session-row-session-1');

    await connectTo('127.0.0.1', '58003');
    await waitFor(() =>
      expect(screen.getByTestId('connection-active-manual-127.0.0.1:58003')).toBeTruthy(),
    );
    await screen.findByTestId('session-row-session-1');
    fireEvent.click(screen.getByTestId('sessions-new'));

    expect(await screen.findByTestId('agent-picker')).toBeTruthy();
    expect(screen.getByTestId('agent-option-writer')).toBeTruthy();
  });

  it('applies a message range and keeps it for that session', async () => {
    const harness = renderApp();

    await connectTo('127.0.0.1', '57889');
    fireEvent.click(await screen.findByTestId('session-row-session-1'));
    await screen.findByTestId('message-1');

    fireEvent.click(screen.getByTestId('conversation-message-limit'));
    const dialog = await screen.findByTestId('message-range-popover');
    expect((within(dialog).getByTestId('range-start') as HTMLInputElement).value).toBe('-50');

    fireEvent.change(within(dialog).getByTestId('range-start'), { target: { value: '-10' } });
    fireEvent.change(within(dialog).getByTestId('range-end'), { target: { value: '5' } });
    fireEvent.click(within(dialog).getByTestId('range-apply'));

    // Applied: that range is loaded, and the dialog is gone.
    await waitFor(() =>
      expect(harness.backends[0].listMessages).toHaveBeenLastCalledWith('session-1', {
        start: -10,
        end: 5,
      }),
    );
    await waitFor(() => expect(screen.queryByTestId('message-range-popover')).toBeNull());

    // Kept: after another session is opened, this one reloads with the same range.
    fireEvent.click(screen.getByTestId('sessions-new'));
    await screen.findByTestId('composer-input');
    await waitFor(() =>
      expect(harness.backends[0].listMessages).toHaveBeenLastCalledWith('session-new', {
        start: -50,
      }),
    );
    fireEvent.click(screen.getByTestId('session-row-session-1'));

    await waitFor(() =>
      expect(harness.backends[0].listMessages).toHaveBeenLastCalledWith('session-1', {
        start: -10,
        end: 5,
      }),
    );
  });

  it('rejects a message range that is not a number and changes nothing', async () => {
    const harness = renderApp();

    await connectTo('127.0.0.1', '57889');
    fireEvent.click(await screen.findByTestId('session-row-session-1'));
    await screen.findByTestId('message-1');
    const loadsBefore = harness.backends[0].listMessages.mock.calls.length;

    fireEvent.click(screen.getByTestId('conversation-message-limit'));
    const dialog = await screen.findByTestId('message-range-popover');
    fireEvent.change(within(dialog).getByTestId('range-start'), { target: { value: 'abc' } });
    fireEvent.click(within(dialog).getByTestId('range-apply'));

    expect((await within(dialog).findByTestId('range-error')).textContent).toContain(
      'whole number',
    );
    expect(harness.backends[0].listMessages).toHaveBeenCalledTimes(loadsBefore);
    expect(screen.getByTestId('message-range-popover')).toBeTruthy();
  });

  it('runs the core loop under the narrow layout from its action bar', async () => {
    renderApp({ components: { Layout: NarrowLayout } });
    expect(screen.getByTestId('connection-indicator').dataset.state).toBe('disconnected');
    expect(screen.queryByTestId('layout-desktop')).toBeNull();

    // The connection view is a page of its own.
    fireEvent.click(screen.getByTestId('narrow-connection'));
    await connectTo('127.0.0.1', '57889');
    expect(screen.getByTestId('connection-indicator').dataset.state).toBe('connected');
    fireEvent.click(screen.getByTestId('narrow-conversation'));
    expect(screen.getByTestId('narrow-connection-page').hidden).toBe(true);
    expect(screen.getByTestId('connection-indicator').dataset.state).toBe('connected');

    // A new session starts from the action bar, and the conversation fills the main area.
    fireEvent.click(screen.getByTestId('new-session-action'));
    await within(screen.getByTestId('narrow-main')).findByTestId('conversation-view');

    // The sessions are a page of their own, and choosing a session shows the conversation.
    fireEvent.click(screen.getByTestId('narrow-sessions'));
    const row = await within(screen.getByTestId('narrow-sessions-page')).findByTestId(
      'session-row-session-1',
    );
    fireEvent.click(row);
    await waitFor(() => expect(screen.getByTestId('narrow-sessions-page').hidden).toBe(true));
    expect(screen.getByTestId('narrow-main').hidden).toBe(false);
    expect(within(screen.getByTestId('narrow-main')).getByTestId('conversation-view')).toBeTruthy();
  });

  it('arranges the same views through the layout the host selects', async () => {
    const TestLayout: LayoutComponent = ({ connection, sessions, conversation }) => (
      <div data-testid="layout-test">
        <div data-testid="test-conversation">{conversation}</div>
        <div data-testid="test-sessions">{sessions}</div>
        <div data-testid="test-connection">{connection}</div>
      </div>
    );

    renderApp({ components: { Layout: TestLayout } });
    await connectTo('127.0.0.1', '57889');
    await screen.findByTestId('session-row-session-1');
    fireEvent.click(screen.getByTestId('session-row-session-1'));

    expect(screen.getByTestId('layout-test')).toBeTruthy();
    expect(screen.queryByTestId('layout-desktop')).toBeNull();
    expect(
      within(screen.getByTestId('test-connection')).getByTestId('connection-view'),
    ).toBeTruthy();
    expect(
      within(screen.getByTestId('test-sessions')).getByTestId('session-row-session-1'),
    ).toBeTruthy();
    expect(
      await within(screen.getByTestId('test-conversation')).findByTestId('message-1'),
    ).toBeTruthy();
  });
});
