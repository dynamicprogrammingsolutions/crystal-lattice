import { createServer, type Server } from 'node:http';

/** The loopback ports the provider is registered to return to, tried in order. */
export const SIGN_IN_LOOPBACK_PORTS = [1455, 1457] as const;
/** The path of the return, as registered with the provider. */
export const SIGN_IN_RETURN_PATH = '/auth/callback';

/** The address a port of these receives the return on, as registered with the provider. */
export function loopbackReturnAddress(port: number): string {
  return `http://localhost:${port}${SIGN_IN_RETURN_PATH}`;
}

/** What the browser is told once the provider returned. */
function returnPage(signedIn: boolean): string {
  return signedIn
    ? '<!doctype html><meta charset="utf-8"><title>Crystal Lattice</title><body style="font-family: system-ui; margin: 3em"><h1>Signed in</h1><p>You can return to Crystal Lattice and close this tab.</p>'
    : '<!doctype html><meta charset="utf-8"><title>Crystal Lattice</title><body style="font-family: system-ui; margin: 3em"><h1>The sign-in did not complete</h1><p>Return to Crystal Lattice and start it again.</p>';
}

/** Listens on one port for a moment, until it is told to stop. */
function listen(server: Server, port: number): Promise<void> {
  return new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(port, '127.0.0.1', () => {
      server.off('error', reject);
      resolve();
    });
  });
}

function close(server: Server): void {
  server.closeAllConnections?.();
  server.close(() => undefined);
}

/**
 * Receives the provider's return on a loopback port, as a desktop
 * application does: the system browser brings it to `localhost`, and this
 * answers with a page that says the sign-in is done.
 *
 * The ports are tried in the order given, so two applications that share
 * the registered ones take different ones. Resolves with the address the
 * browser came to, which carries the code and the state; rejects when no
 * port would listen, when nothing came in time, or when `signal` is
 * aborted.
 */
export function waitForLoopbackReturn(options: {
  ports?: readonly number[];
  /** How long to wait for the return. */
  timeoutMs: number;
  signal: AbortSignal;
  /** The path the return arrives on; the registered one by default. */
  path?: string;
}): Promise<string> {
  const ports = options.ports ?? SIGN_IN_LOOPBACK_PORTS;
  const returnPath = options.path ?? SIGN_IN_RETURN_PATH;
  const { signal } = options;

  return new Promise<string>((resolve, reject) => {
    let server: Server | null = null;
    let timer: ReturnType<typeof setTimeout> | null = null;
    let settled = false;

    const finish = (): void => {
      if (timer) {
        clearTimeout(timer);
        timer = null;
      }
      signal.removeEventListener('abort', aborted);
      if (server) {
        const listening = server;
        server = null;
        close(listening);
      }
    };

    const aborted = (): void => {
      if (settled) {
        return;
      }
      settled = true;
      finish();
      reject(new Error('aborted'));
    };

    const attempt = async (index: number): Promise<void> => {
      if (settled) {
        return;
      }
      if (index >= ports.length) {
        settled = true;
        finish();
        reject(new Error('bridge_auth_no_return_receiver'));
        return;
      }
      const port = ports[index];
      const candidate = createServer((request, response) => {
        const url = request.url ?? '/';
        if (settled || !url.startsWith(`${returnPath}?`)) {
          response.writeHead(404).end();
          return;
        }
        settled = true;
        response.writeHead(200, { 'content-type': 'text/html; charset=utf-8' });
        response.end(returnPage(!/[?&]error=/.test(url)));
        finish();
        // As registered: `localhost`, whichever way the browser reached it.
        resolve(`http://localhost:${port}${url}`);
      });
      server = candidate;
      try {
        await listen(candidate, port);
      } catch {
        // Taken, by another application that shares the registered port.
        server = null;
        await attempt(index + 1);
      }
    };

    signal.addEventListener('abort', aborted);
    if (signal.aborted) {
      aborted();
      return;
    }
    timer = setTimeout(() => {
      if (settled) {
        return;
      }
      settled = true;
      finish();
      reject(new Error('aborted'));
    }, options.timeoutMs);
    void attempt(0);
  });
}
