import { isLoopbackHost } from '@crystal-lattice/frontend-sdk';

/** What the page is, for telling why an address could not be reached. */
export interface ConnectionFailurePage {
  /** The page's origin, as `location.origin` gives it; `null` for a page without one. */
  origin: string;
  /** Whether the page was loaded over HTTPS or another secure scheme. */
  secure: boolean;
}

/**
 * Asks only whether something answers at an address. It settles when
 * something does, whatever that something thinks of the page; it refuses
 * when nothing does, or when the browser itself made the request.
 */
export type ReachabilityProbe = (url: string) => Promise<void>;

/** How long the question "does anything answer there?" may take. */
export const PROBE_TIMEOUT_MS = 5_000;

/** The page's own question: a request any server answers, whatever it thinks of the page's origin. */
export async function probeReachability(url: string): Promise<void> {
  await fetch(url, {
    mode: 'no-cors',
    cache: 'no-store',
    signal: AbortSignal.timeout(PROBE_TIMEOUT_MS),
  });
}

/** The page as the browser describes it. */
export function pageFromLocation(location: {
  origin: string;
  protocol: string;
}): ConnectionFailurePage {
  return { origin: location.origin, secure: location.protocol === 'https:' };
}

/** The attempt's own limit, reported in its own words. */
const LIMIT = /^The server did not answer within /;
/** What the SDK writes for an answer that is not a success: `HTTP 502 GET /agents: …`. */
const HTTP_STATUS = /^HTTP (\d{3})\b/;
/** What a browser writes when a request never arrived, in its engines' words. */
const NOT_ARRIVED = /fetch|network|load failed/i;

/**
 * Why a direct connection failed, in words, with a way that works.
 *
 * A browser gives a page one opaque failure for every request that never
 * arrived, so the cause is read from what else is true. A page loaded over
 * HTTPS cannot reach a server over plain HTTP unless it is on the same
 * machine. Otherwise one more request, which any server answers whatever it
 * thinks of the page's origin, tells whether something answers at the
 * address: then the server answered and the page was not admitted; else
 * nothing answered there.
 *
 * A failure with words of its own keeps them.
 */
export async function describeDirectConnectionFailure(
  error: unknown,
  address: { host: string; port: number },
  page: ConnectionFailurePage,
  probe: ReachabilityProbe = probeReachability,
): Promise<string> {
  const where = `${address.host}:${address.port}`;
  const message = error instanceof Error ? error.message : '';

  if (LIMIT.test(message)) {
    return message;
  }
  const status = HTTP_STATUS.exec(message);
  if (status) {
    return `Something answered at ${where}, but not as this app's server (HTTP ${status[1]}). Check the host and the port: the server prints its address when it starts.`;
  }
  const notArrived = error instanceof TypeError || (message !== '' && NOT_ARRIVED.test(message));
  if (!notArrived) {
    return message || 'Could not connect to the server.';
  }
  if (page.secure && !isLoopbackHost(address.host)) {
    return `A page loaded over HTTPS cannot reach ${where} over plain HTTP. A server on your own machine can be reached that way; another one from the Electron or VS Code app, or through the bridge.`;
  }
  const url = `http://${where}/`;
  const answered = await probe(url).then(
    () => true,
    () => false,
  );
  if (answered) {
    // A page without an origin, as one loaded from a file, has none to name.
    const named = page.origin !== 'null';
    const origin = named ? page.origin : '<the origin of this page>';
    return `The server at ${where} answered, but not to this page: it admits no pages from ${named ? page.origin : 'elsewhere'}. Start the server with \`--cors-origins ${origin}\`, or open the page it serves itself with \`--web\`.`;
  }
  const ownHost = page.origin !== 'null' ? isLoopbackHost(new URL(page.origin).hostname) : true;
  return ownHost
    ? `No server answers at ${url.replace(/\/$/, '')}. Check the host and the port: the server prints its address when it starts.`
    : `No server answers at ${url.replace(/\/$/, '')}, or the browser did not let this page reach the local network. Check the host and the port: the server prints its address when it starts.`;
}
