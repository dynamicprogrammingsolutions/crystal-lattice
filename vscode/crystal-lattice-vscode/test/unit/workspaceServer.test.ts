import { promises as fs } from 'node:fs';
import { createServer, type IncomingMessage, type Server, type ServerResponse } from 'node:http';
import * as os from 'node:os';
import * as path from 'node:path';
import { afterEach, beforeEach, describe, expect, it } from 'vitest';

import { configuredPort, findWorkspaceServer } from '../../src/workspaceServer';

let home = '';
let folder = '';
let server: Server | null = null;

/** A Crystal Lattice server as far as the lookup can tell. */
function hello(request: IncomingMessage, response: ServerResponse): void {
  const healthy = request.url === '/api/hello' || request.url === '/api/health';
  response.statusCode = healthy ? 200 : 404;
  response.end('{}');
}

async function listen(handler: typeof hello = hello): Promise<number> {
  server = createServer(handler);
  return new Promise((resolve) => {
    server!.listen(0, '127.0.0.1', () => {
      resolve((server!.address() as { port: number }).port);
    });
  });
}

async function write(file: string, text: string): Promise<void> {
  await fs.mkdir(path.dirname(file), { recursive: true });
  await fs.writeFile(file, text);
}

const localProfile = (port: number) =>
  write(path.join(folder, '.crystal', 'profile.json'), JSON.stringify({ port }));
const userProjects = (entries: Record<string, { port: number | string }>) =>
  write(path.join(home, '.crystal', 'projects.json'), JSON.stringify({ projects: entries }));

const lookup = () => findWorkspaceServer({ folders: [folder], home });

beforeEach(async () => {
  home = await fs.mkdtemp(path.join(os.tmpdir(), 'clws-home-'));
  folder = await fs.mkdtemp(path.join(os.tmpdir(), 'clws-proj-'));
});

afterEach(async () => {
  await new Promise<void>((resolve) => (server ? server.close(() => resolve()) : resolve()));
  server = null;
  await Promise.all([
    fs.rm(home, { recursive: true, force: true }),
    fs.rm(folder, { recursive: true, force: true }),
  ]);
});

describe('the port configured for the workspace', () => {
  it('comes from the workspace first', async () => {
    const port = await listen();
    await localProfile(port);
    await userProjects({ [path.resolve(folder)]: { port: 1 } });
    expect(await configuredPort(folder, home)).toBe(port);
  });

  it('comes from the user-level file, by the resolved path of the folder', async () => {
    expect(await configuredPort(folder, home)).toBeNull();
    await userProjects({ [path.resolve(folder)]: { port: 9001 }, '/elsewhere': { port: 9002 } });
    expect(await configuredPort(folder, home)).toBe(9001);
  });

  it('is nothing when a file is not JSON, and the other file is read', async () => {
    await write(path.join(folder, '.crystal', 'profile.json'), '{not json');
    await userProjects({ [path.resolve(folder)]: { port: 9003 } });
    expect(await configuredPort(folder, home)).toBe(9003);
    await fs.rm(path.join(home, '.crystal'), { recursive: true, force: true });
    expect(await configuredPort(folder, home)).toBeNull();
  });

  it('is nothing for a port that is not one', async () => {
    await localProfile(70000);
    await userProjects({ [path.resolve(folder)]: { port: '9000' } });
    expect(await configuredPort(folder, home)).toBeNull();
  });
});

describe('the server that runs for the workspace', () => {
  it('is found when a server answers on the configured port', async () => {
    const port = await listen();
    await userProjects({ [path.resolve(folder)]: { port } });
    expect(await lookup()).toEqual({ host: '127.0.0.1', port });
  });

  it('is not found when the port is configured and nothing answers', async () => {
    await localProfile(59999);
    expect(await lookup()).toBeNull();
  });

  it('is not found when no port is configured', async () => {
    const port = await listen();
    expect(await lookup()).toBeNull();
    server!.closeAllConnections();
    void port;
  });

  it('is found through the health endpoint of the management work', async () => {
    const port = await listen((request, response) => {
      response.statusCode = request.url === '/api/health' ? 200 : 404;
      response.end('{}');
    });
    await localProfile(port);
    expect(await lookup()).toEqual({ host: '127.0.0.1', port });
  });
});
