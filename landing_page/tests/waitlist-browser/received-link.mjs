/** Validate the real received link; never invent a different host for a test. */
export function receivedWithdrawalUrl(value, siteUrl) {
  let url;
  let site;
  try {
    url = new URL(value);
    site = new URL(siteUrl);
  } catch {
    throw new Error("Supply the actual received withdrawal URL in protected configuration.");
  }
  if (
    !["https://crystallattice.dev", "https://staging.crystallattice.dev"].includes(site.origin) ||
    site.username || site.password || site.search || site.hash || site.pathname !== "/" ||
    url.protocol !== "https:" || url.origin !== site.origin ||
    url.username || url.password || url.pathname !== "/waitlist/withdraw/" ||
    url.search || !/^#[A-Za-z0-9_-]{43}$/.test(url.hash)
  ) {
    throw new Error("The received withdrawal URL must match the selected published site.");
  }
  return url.href;
}