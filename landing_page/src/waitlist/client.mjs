/** Public client: no storage, analytics, logging or private response reflection. */
export async function postWaitlist(apiUrl, route, payload, fetchImpl = globalThis.fetch) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 12000);
  try {
    const response = await fetchImpl(`${apiUrl}${route}`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      credentials: "omit",
      referrerPolicy: "no-referrer",
      cache: "no-store",
      body: JSON.stringify(payload),
      signal: controller.signal,
    });
    if (response.status === 202) {
      const result = await response.json();
      const expected = route === "/waitlist" ? "accepted" : "withdrawn";
      return result?.status === expected ? "accepted" : "service_unavailable";
    }
    if (response.status === 429) return "capacity_reached";
    if ([400, 413, 415].includes(response.status)) return "invalid_request";
    return "service_unavailable";
  } catch {
    return "service_unavailable";
  } finally {
    clearTimeout(timeout);
  }
}

export function bindSignup(form) {
  const email = form.elements.namedItem("email");
  const consent = form.elements.namedItem("consent");
  const website = form.elements.namedItem("website");
  const button = form.querySelector('button[type="submit"]');
  const status = form.querySelector("[data-waitlist-status]");
  const apiUrl = form.dataset.apiUrl;
  let busy = false;
  let connected = true;
  const submit = async (event) => {
    event.preventDefault();
    if (busy || !form.reportValidity()) return;
    busy = true;
    button.disabled = true;
    form.setAttribute("aria-busy", "true");
    status.textContent = form.dataset.pending;
    const result = await postWaitlist(apiUrl, "/waitlist", {
      email: email.value,
      consent: consent.checked,
      consentVersion: form.dataset.consentVersion,
      website: website.value,
    });
    if (!connected) return;
    status.textContent = form.dataset[result];
    button.disabled = false;
    form.removeAttribute("aria-busy");
    busy = false;
    if (result === "accepted") form.reset();
  };
  form.addEventListener("submit", submit);
  const controls = form.querySelector("fieldset");
  controls.disabled = false;
  return () => {
    controls.disabled = true;
    connected = false;
    form.removeEventListener("submit", submit);
  };
}

export function bindWithdrawal(form, token) {
  const status = form.querySelector("[data-waitlist-status]");
  const button = form.querySelector('button[type="submit"]');
  let busy = false;
  if (!/^[A-Za-z0-9_-]{43}$/.test(token) || !form.dataset.apiUrl) {
    status.textContent = form.dataset.invalid;
    button.disabled = true;
    return;
  }
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (busy) return;
    busy = true;
    button.disabled = true;
    status.textContent = form.dataset.pending;
    const result = await postWaitlist(form.dataset.apiUrl, "/waitlist/unsubscribe", { token });
    status.textContent = form.dataset[result === "invalid_request" ? "invalid" : result];
    busy = false;
    if (result === "accepted") {
      token = "";
    } else {
      button.disabled = false;
    }
  });
}