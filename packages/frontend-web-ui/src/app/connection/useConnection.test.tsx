import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { createServer, type Server, type Socket } from 'node:net';
import { afterEach, describe, expect, it } from 'vitest';
import type { AgentBackend, KeyValueStore } from '@crystal-lattice/frontend-sdk';

import { ConnectionView } from './ConnectionView';
import {
  useConnection,
  type UseConnectionOptions,
  type UseConnectionResult,
} from './useConnection';
import { createWebPlatformAdapters } from '../../platform/webPlatformAdapters';
import type { PlatformAdapters } from '../../platform/platformAdapters';

afterEach(cleanup);

function memoryStore(): KeyValueStore {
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

/** Adapters whose server never answers, until `answer` is called. */
function silentServer(): { adapters: PlatformAdapters; answer: () => void } {
  let answer: () => void = () => undefined;
  const backend = {
    listAgents: () =>
      new Promise<[]>((resolve) => {
        answer = () => resolve([]);
      }),
  } as unknown as AgentBackend;
  return {
    adapters: { storage: memoryStore(), createDirectBackend: () => backend },
    answer: () => answer(),
  };
}

/** The connection, with its page, in one tree: the page follows the connection. */
function mount(adapters: PlatformAdapters, options?: UseConnectionOptions) {
  let latest!: UseConnectionResult;
  function Probe() {
    latest = useConnection(adapters, options);
    return <ConnectionView connection={latest} />;
  }
  render(<Probe />);
  return () => latest;
}

const settle = () => new Promise<void>((resolve) => setTimeout(resolve, 0));

describe('connecting to a server that does not answer', () => {
  it('ends the attempt with a reason when the server has not answered in time', async () => {
    const { adapters } = silentServer();
    const connection = mount(adapters, { connectTimeoutMs: 200 });

    act(() => {
      void connection().connectAddress('127.0.0.1', 8741);
    });
    expect(connection().connecting).toBe(true);
    await waitFor(() => expect(connection().connecting).toBe(false));
    expect(connection().error).toMatch(/did not answer within 1 second/);
    expect(connection().activeConnection).toBeNull();
  });

  it('can be stopped, and an answer that comes after the stop is ignored', async () => {
    const { adapters, answer } = silentServer();
    const connection = mount(adapters);

    act(() => {
      void connection().connectAddress('127.0.0.1', 8741);
    });
    expect(connection().connecting).toBe(true);

    act(() => connection().cancelConnecting());
    expect(connection().connecting).toBe(false);
    expect(connection().error).toBeNull();

    await act(async () => {
      answer();
      await settle();
    });
    expect(connection().activeConnection).toBeNull();
  });

  it('is stopped from the page, with a control that is there only while connecting', () => {
    const { adapters } = silentServer();
    const connection = mount(adapters);
    expect(screen.queryByTestId('connection-stop')).toBeNull();

    act(() => {
      void connection().connectAddress('127.0.0.1', 8741);
    });
    fireEvent.click(screen.getByTestId('connection-stop'));

    expect(connection().connecting).toBe(false);
    expect(screen.queryByTestId('connection-stop')).toBeNull();
    expect(screen.getByTestId('connection-connect').textContent).toBe('Connect');
  });

  it('ends against a real server that accepts the connection and writes nothing', async () => {
    // The production transport, and a socket that behaves like a server that
    // is up and not serving.
    const sockets = new Set<Socket>();
    const server: Server = createServer((socket) => {
      sockets.add(socket);
      socket.on('error', () => undefined);
    });
    await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
    const address = server.address();
    if (address === null || typeof address === 'string') {
      throw new Error('The server gave no port.');
    }
    try {
      const connection = mount(createWebPlatformAdapters(), { connectTimeoutMs: 500 });
      act(() => {
        void connection().connectAddress('127.0.0.1', address.port);
      });
      await waitFor(() => expect(connection().connecting).toBe(false));
      expect(connection().error).toMatch(/did not answer within 1 second/);
      expect(connection().activeConnection).toBeNull();
    } finally {
      for (const socket of sockets) {
        socket.destroy();
      }
      await new Promise<void>((resolve) => server.close(() => resolve()));
    }
  });
});

describe('connecting by itself to an address the host knows', () => {
  it('connects, the first time the address is there', async () => {
    const { adapters, answer } = silentServer();
    const connection = mount(adapters, { autoConnectAddress: { host: '127.0.0.1', port: '9000' } });

    await settle();
    expect(connection().connecting).toBe(true);

    act(() => {
      answer();
    });
    await waitFor(() => expect(connection().backend).not.toBeNull());
  });

  it('connects once only: after a disconnect, nothing connects again', async () => {
    const { adapters, answer } = silentServer();
    const connection = mount(adapters, { autoConnectAddress: { host: '127.0.0.1', port: '9000' } });
    act(() => {
      answer();
    });
    await waitFor(() => expect(connection().backend).not.toBeNull());

    act(() => {
      connection().disconnect();
    });
    await settle();
    await settle();
    expect(connection().backend).toBeNull();
    expect(connection().connecting).toBe(false);
  });

  it('does nothing when the host knows no address', async () => {
    const { adapters } = silentServer();
    const connection = mount(adapters, {});
    await settle();
    expect(connection().connecting).toBe(false);
    expect(connection().backend).toBeNull();
  });
});
