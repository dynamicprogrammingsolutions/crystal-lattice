export class SessionLost extends Error {}
export async function request<T>(
  path: string,
  csrf?: string,
  body?: object,
): Promise<T> {
  const response = await fetch('/api/' + path, {
    cache: 'no-store',
    credentials: 'same-origin',
    redirect: 'error',
    ...(csrf
      ? {
          method: 'POST',
          headers: { 'X-CSRF-Token': csrf, 'Content-Type': 'application/json' },
          body: JSON.stringify(body ?? {}),
        }
      : {}),
  });
  if (response.status === 403 || response.status === 401)
    throw new SessionLost();
  if (!response.ok) throw new Error('Request failed');
  return response.json();
}
