import { JSDOM } from 'jsdom';
import { afterAll } from 'vitest';

/**
 * Gives a Node test run a DOM to render into, while `fetch`, abort
 * controllers, streams, and timers stay Node's own.
 *
 * The alternative, the plain jsdom test environment, hands the UI jsdom's
 * `AbortController`. Its signal is not the one Node's `fetch` accepts, so every
 * real request would fail before reaching the server. Only names Node does not
 * define are added here; nothing that exists is replaced.
 */
const dom = new JSDOM('<!doctype html><html><body><div id="root"></div></body></html>', {
  url: 'http://localhost/',
  pretendToBeVisual: true,
});
const windowProperties = dom.window as unknown as Record<string, unknown>;

for (const name of Object.getOwnPropertyNames(windowProperties)) {
  if (name in globalThis) {
    continue;
  }
  try {
    Object.defineProperty(globalThis, name, {
      configurable: true,
      enumerable: true,
      get: () => windowProperties[name],
    });
  } catch {
    // A few window properties cannot be redefined; none of them are needed to render.
  }
}

afterAll(() => {
  dom.window.close();
});
