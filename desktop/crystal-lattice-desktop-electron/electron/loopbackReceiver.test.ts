import { createServer } from 'node:http';
import type { AddressInfo } from 'node:net';

import { describe, expect, it } from 'vitest';

import { readBridgeCall } from './bridgeService';
import { loopbackReturnAddress, waitForLoopbackReturn } from './loopbackReceiver';

/** A port nothing else was given, for the moment of the test. */
function freePort(): Promise<number> {
  return new Promise((resolve, reject) => {
    const server = createServer();
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address() as AddressInfo;
      server.close(() => resolve(port));
    });
  });
}

/** Holds a port, as another application that shares the registered ones would. */
function hold(port: number): Promise<ReturnType<typeof createServer>> {
  return new Promise((resolve, reject) => {
    const server = createServer();
    server.once('error', reject);
    server.listen(port, '127.0.0.1', () => resolve(server));
  });
}

describe('the loopback receiver of the sign-in return', () => {
  it('receives the return with what the provider sent, and answers the browser with a page', async () => {
    const port = await freePort();
    const controller = new AbortController();
    const returned = waitForLoopbackReturn({
      ports: [port],
      timeoutMs: 5_000,
      signal: controller.signal,
    });
    // The receiver listens before the browser could come.
    await new Promise((resolve) => setTimeout(resolve, 50));
    const response = await fetch(
      `http://127.0.0.1:${port}/auth/callback?code=the-code&state=the-state`,
    );
    expect(response.status).toBe(200);
    expect(await response.text()).toContain('Signed in');
    expect(await returned).toBe(
      `http://localhost:${port}/auth/callback?code=the-code&state=the-state`,
    );
    // The port is given up once the return came.
    await expect(fetch(`http://127.0.0.1:${port}/`)).rejects.toThrow();
  });

  it('takes the next port when the first is held, and names the port it took', async () => {
    const [held, free] = [await freePort(), await freePort()];
    const holder = await hold(held);
    try {
      const controller = new AbortController();
      const returned = waitForLoopbackReturn({
        ports: [held, free],
        timeoutMs: 5_000,
        signal: controller.signal,
      });
      await new Promise((resolve) => setTimeout(resolve, 100));
      await fetch(`http://127.0.0.1:${free}/auth/callback?error=access_denied`);
      expect(await returned).toBe(`http://localhost:${free}/auth/callback?error=access_denied`);
    } finally {
      holder.close();
    }
  });

  it('answers nothing that is not the return, and keeps waiting', async () => {
    const port = await freePort();
    const controller = new AbortController();
    const returned = waitForLoopbackReturn({
      ports: [port],
      timeoutMs: 5_000,
      signal: controller.signal,
    });
    await new Promise((resolve) => setTimeout(resolve, 50));
    expect((await fetch(`http://127.0.0.1:${port}/somewhere-else`)).status).toBe(404);
    await fetch(`http://127.0.0.1:${port}/auth/callback?code=late`);
    expect(await returned).toContain('code=late');
  });

  it('gives up in time, and at once when aborted', async () => {
    const port = await freePort();
    await expect(
      waitForLoopbackReturn({ ports: [port], timeoutMs: 60, signal: new AbortController().signal }),
    ).rejects.toThrow('aborted');
    const controller = new AbortController();
    const waiting = waitForLoopbackReturn({
      ports: [port],
      timeoutMs: 5_000,
      signal: controller.signal,
    });
    await new Promise((resolve) => setTimeout(resolve, 30));
    controller.abort();
    await expect(waiting).rejects.toThrow('aborted');
  });

  it('refuses where no port would listen', async () => {
    const port = await freePort();
    const holder = await hold(port);
    try {
      await expect(
        waitForLoopbackReturn({
          ports: [port],
          timeoutMs: 200,
          signal: new AbortController().signal,
        }),
      ).rejects.toThrow('bridge_auth_no_return_receiver');
    } finally {
      holder.close();
    }
  });

  it('names a registered address for a port', () => {
    expect(loopbackReturnAddress(1455)).toBe('http://localhost:1455/auth/callback');
  });
});

describe('a call of the page, as the application reads it', () => {
  it('is one of the known calls, well formed, or nothing', () => {
    expect(readBridgeCall({ kind: 'bridge.state', payload: {} })).toEqual({ kind: 'bridge.state' });
    expect(readBridgeCall({ kind: 'bridge.signIn' })).toEqual({ kind: 'bridge.signIn' });
    expect(readBridgeCall({ kind: 'bridge.signOut' })).toEqual({ kind: 'bridge.signOut' });
    expect(readBridgeCall({ kind: 'bridge.authorize', payload: { serverId: 'server-1' } })).toEqual(
      {
        kind: 'bridge.authorize',
        serverId: 'server-1',
      },
    );
    expect(readBridgeCall({ kind: 'bridge.authorize', payload: { serverId: '' } })).toBeNull();
    expect(readBridgeCall({ kind: 'bridge.authorize', payload: { serverId: 7 } })).toBeNull();
    expect(readBridgeCall({ kind: 'bridge.authorize' })).toBeNull();
    expect(readBridgeCall({ kind: 'shell.exec' })).toBeNull();
    expect(readBridgeCall('bridge.signIn')).toBeNull();
    expect(readBridgeCall(null)).toBeNull();
  });
});
