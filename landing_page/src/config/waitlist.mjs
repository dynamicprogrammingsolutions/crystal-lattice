export function resolveWaitlistApiUrl(value, allowLocalPreview = false) {
  if (!value) return "";
  let url;
  try {
    url = new URL(value);
  } catch {
    throw new Error("Waitlist API URL must be an absolute HTTPS origin.");
  }
  const local =
    allowLocalPreview &&
    url.protocol === "http:" &&
    ["localhost", "127.0.0.1"].includes(url.hostname);
  if (
    (url.protocol !== "https:" && !local) ||
    url.username ||
    url.password ||
    url.search ||
    url.hash ||
    url.pathname !== "/"
  ) {
    throw new Error("Waitlist API URL must be an HTTPS origin without credentials, path or query.");
  }
  return url.origin;
}