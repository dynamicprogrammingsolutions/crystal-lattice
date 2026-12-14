import assert from "node:assert/strict";
import test from "node:test";
import { resolveWaitlistApiUrl } from "../src/config/waitlist.mjs";
import { postWaitlist } from "../src/waitlist/client.mjs";
import { receivedWithdrawalUrl } from "./waitlist-browser/received-link.mjs";

test("endpoint remains disabled by default and invalid production config fails", () => {
  assert.equal(resolveWaitlistApiUrl(undefined), "");
  assert.equal(resolveWaitlistApiUrl("https://api.example.com/"), "https://api.example.com");
  for (const value of ["http://api.example.com", "https://user:secret@api.example.com", "https://api.example.com/path", "https://api.example.com?secret=x", "https://api.example.com#token"]) {
    assert.throws(() => resolveWaitlistApiUrl(value));
  }
  assert.throws(() => resolveWaitlistApiUrl("http://127.0.0.1:4187"));
  assert.equal(resolveWaitlistApiUrl("http://127.0.0.1:4187", true), "http://127.0.0.1:4187");
});

test("production client sends only the agreed fields and never sends cookies/referrer", async () => {
  let called;
  const payload = { email: "person@example.com", consent: true, consentVersion: "mobile-release-v1", website: "" };
  const result = await postWaitlist("https://api.example.com", "/waitlist", payload, async (url, options) => {
    called = { url, options };
    return new Response('{"status":"accepted"}', { status: 202 });
  });
  assert.equal(result, "accepted");
  assert.equal(called.url, "https://api.example.com/waitlist");
  assert.deepEqual(JSON.parse(called.options.body), payload);
  assert.equal(called.options.credentials, "omit");
  assert.equal(called.options.referrerPolicy, "no-referrer");
});

test("invalid, limited, unavailable, malformed and network responses stay bounded", async () => {
  for (const [status, expected] of [[400, "invalid_request"], [429, "capacity_reached"], [500, "service_unavailable"]]) {
    assert.equal(await postWaitlist("https://api.example.com", "/waitlist", {}, async () =>
      new Response('{"private":"not for display"}', { status })), expected);
  }
  assert.equal(await postWaitlist("https://api.example.com", "/waitlist", {}, async () =>
    new Response("malformed", { status: 202 })), "service_unavailable");
  assert.equal(await postWaitlist("https://api.example.com", "/waitlist", {}, async () => {
    throw new Error("private diagnostic");
  }), "service_unavailable");
});

test("hosted withdrawal check uses the exact received site and rejects reconstructed/misdirected links", () => {
  const site = "https://staging.crystallattice.dev";
  const link = `${site}/waitlist/withdraw/#${"x".repeat(43)}`;
  assert.equal(receivedWithdrawalUrl(link, site), link);
  for (const value of [
    undefined, "x".repeat(43),
    link.replace("staging.", ""),
    link.replace("/withdraw/", "/withdraw/?token=bad"),
    link.replace("https:", "http:"),
    link.replace("staging.crystallattice.dev", "staging.crystallattice.dev.example.com"),
  ]) {
    assert.throws(() => receivedWithdrawalUrl(value, site));
  }
  const other = "https://unapproved.example";
  assert.throws(() => receivedWithdrawalUrl(`${other}/waitlist/withdraw/#${"x".repeat(43)}`, other));
});