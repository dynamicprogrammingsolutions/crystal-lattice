/**
 * Reads an `http` or `https` address out of a value that arrived over the
 * bridge, and returns it in normalized form, or null when the value is
 * anything else.
 *
 * The renderer is not trusted to hand over a well-formed address, so every
 * address it sends passes through here before the application process uses
 * it: a server to call, or a link to open.
 */
export function parseHttpUrl(value: unknown): string | null {
  if (typeof value !== 'string' || value.length === 0 || value.length > 2048) {
    return null;
  }
  let url: URL;
  try {
    url = new URL(value);
  } catch {
    return null;
  }
  if (url.protocol !== 'http:' && url.protocol !== 'https:') {
    return null;
  }
  // Credentials inside an address are never expected here.
  if (url.username !== '' || url.password !== '') {
    return null;
  }
  const text = url.toString();
  // `URL` adds a slash to a bare origin; the shared transport joins paths itself.
  return url.pathname === '/' ? text.slice(0, -1) : text;
}
