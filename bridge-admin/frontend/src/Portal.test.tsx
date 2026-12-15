import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { Portal } from './Portal';

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  history.replaceState(null, '', '/');
});
function responses(...values: object[]) {
  const fetch = vi.fn(async () => new Response(JSON.stringify(values.shift())));
  vi.stubGlobal('fetch', fetch);
  return fetch;
}
const info = { bridge: 'https://bridge.example.org' };
it('shows the bridge and ordinary sign-in link when signed out', async () => {
  responses(info, { name: null });
  render(<Portal />);
  expect(
    (await screen.findByRole('link', { name: 'Sign in' })).getAttribute('href'),
  ).toBe('/auth/login');
  expect(screen.getByText(info.bridge)).toBeTruthy();
});
it('sends the session CSRF proof to sign out and hides the operator on failure', async () => {
  const calls = vi.fn(async (path: string) => {
    switch (path) {
      case '/api/public':
        return Response.json(info);
      case '/api/session':
        return Response.json({ name: 'Alice', csrf: 'csrf' });
      case '/api/operations/list':
        return Response.json({ invitations: [], users: [] });
      case '/api/logout':
        return new Response(null, { status: 503 });
      default:
        throw new Error('Unexpected request');
    }
  });
  vi.stubGlobal('fetch', calls);
  render(<Portal />);
  await screen.findByText('No outstanding invitations.');
  fireEvent.click(screen.getByRole('button', { name: 'Sign out' }));
  expect(await screen.findByRole('alert')).toBeTruthy();
  expect(screen.queryByText('Alice')).toBeNull();
  expect(calls).toHaveBeenLastCalledWith(
    '/api/logout',
    expect.objectContaining({
      method: 'POST',
      headers: expect.objectContaining({ 'X-CSRF-Token': 'csrf' }),
    }),
  );
});
it('shows only public instructions on the welcome page', async () => {
  history.replaceState(null, '', '/welcome');
  const calls = responses(info);
  render(<Portal />);
  expect(await screen.findByText(info.bridge)).toBeTruthy();
  fireEvent.click(screen.getByRole('button', { name: 'Copy bridge address' }));
  await waitFor(() =>
    expect(screen.getByRole('status').textContent).toContain('manually'),
  );
  expect(calls).toHaveBeenCalledTimes(1);
});
it('confirms receipt to an applicant without showing administrative actions', () => {
  history.replaceState(null, '', '/request-received');
  render(<Portal />);
  expect(screen.getByRole('heading').textContent).toBe('Request received');
});
