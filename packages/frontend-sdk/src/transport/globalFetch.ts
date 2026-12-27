/**
 * The global `fetch` as a function that can be stored and called later.
 *
 * A browser only lets `fetch` run on the global object. A stored detached
 * reference that is later called as a method is rejected with
 * "Illegal invocation". Node and React Native accept a detached reference,
 * so the difference only shows in a browser. Transports default to this
 * function so they run in all three: it looks the global up when it is
 * called, and calls it on the global object, whatever receiver it was
 * given itself.
 */
export function globalFetch(
  input: RequestInfo | URL,
  init?: RequestInit,
): Promise<Response> {
  return globalThis.fetch(input, init);
}
