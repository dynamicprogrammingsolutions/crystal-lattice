import { describe, expect, it } from 'vitest';

import { createHostBridge } from './bridge';
import { createVsCodePlatformAdapters } from './adapters';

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
  };
}

describe('VS Code platform adapters', () => {
  it('creates a backend whose requests cross the bridge, naming the server they are for', async () => {
    const host = createHostSide();
    const adapters = createVsCodePlatformAdapters({ bridge: host.bridge });

    const agents = adapters.createDirectBackend('http://127.0.0.1:8080').listAgents();

    const message = host.posted.find((candidate) => typeof candidate.id === 'number');
    expect(message).toEqual({
      id: expect.any(Number),
      baseUrl: 'http://127.0.0.1:8080',
      method: 'GET',
      path: '/agents',
    });

    host.answer({ id: message!.id, ok: true, status: 200, data: { agents: ['default'] } });
    await expect(agents).resolves.toEqual(['default']);
  });

  it('keeps the storage in the extension host', async () => {
    const host = createHostSide();
    const adapters = createVsCodePlatformAdapters({ bridge: host.bridge });

    const reading = adapters.storage.get('connections');
    const read = host.posted.find((candidate) => candidate.kind === 'storage.get');
    expect(read).toMatchObject({ key: 'connections' });
    host.answer({ kind: 'storage.get', id: read!.id, ok: true, value: '[]' });
    await expect(reading).resolves.toBe('[]');

    const writing = adapters.storage.set('connections', '[1]');
    const written = host.posted.find((candidate) => candidate.kind === 'storage.set');
    expect(written).toMatchObject({ key: 'connections', value: '[1]' });
    host.answer({ kind: 'storage.set', id: written!.id, ok: true });
    await writing;

    const removing = adapters.storage.delete('connections');
    const removed = host.posted.find((candidate) => candidate.kind === 'storage.delete');
    host.answer({ kind: 'storage.delete', id: removed!.id, ok: true });
    await removing;
  });

  it('opens a web link through VS Code, and reports when it refuses the link', async () => {
    const host = createHostSide();
    const adapters = createVsCodePlatformAdapters({ bridge: host.bridge });

    const opening = adapters.openExternalUrl('https://example.com/docs');
    const asked = host.posted.find((candidate) => candidate.kind === 'openExternal');
    expect(asked).toMatchObject({ url: 'https://example.com/docs' });
    host.answer({ kind: 'openExternal', id: asked!.id, ok: true, opened: true });
    await opening;

    const refused = adapters.openExternalUrl('file:///Applications');
    const request = host.posted.filter((candidate) => candidate.kind === 'openExternal').at(-1);
    host.answer({ kind: 'openExternal', id: request!.id, ok: true, opened: false });
    await expect(refused).rejects.toThrow('VS Code did not open file:///Applications.');
  });
});
