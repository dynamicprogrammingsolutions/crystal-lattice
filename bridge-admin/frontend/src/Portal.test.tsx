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
  ).toBe('/login');
  expect(screen.getByText(info.bridge)).toBeTruthy();
});
it('sends the session CSRF proof to sign out and hides the operator on failure', async () => {
  history.replaceState(null, '', '/admin');
  const calls = vi.fn(async (path: string) => {
    switch (path) {
      case '/api/public':
        return Response.json(info);
      case '/api/session':
        return Response.json({
          name: 'Alice',
          csrf: 'csrf',
          operator: true,
          access: 'active',
        });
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

it.each(['pending', 'active', 'declined', 'disabled'])(
  'keeps %s members in the personal portal',
  async (access) => {
    history.replaceState(null, '', '/admin/users');
    const calls = responses(info, {
      name: 'Alice',
      email: 'member@example.org',
      access,
      operator: false,
      csrf: 'sample',
    });
    render(<Portal />);
    expect(await screen.findByText('member@example.org')).toBeTruthy();
    expect(screen.queryByText('Administration')).toBeNull();
    expect(calls).toHaveBeenCalledTimes(2);
  },
);

const member = {
  name: 'Sam',
  email: 'sam@example.org',
  access: 'active',
  csrf: 'sample',
  operator: false,
  methods: ['apple'],
};
it('shows linked providers and no invented password on the account page', async () => {
  history.replaceState(null, '', '/portal/account');
  responses(info, member);
  render(<Portal />);
  expect(await screen.findByText('Apple')).toBeTruthy();
  expect(screen.queryByText('Google')).toBeNull();
  expect(screen.queryByText('Password')).toBeNull();
  expect(
    screen.getByRole('button', { name: 'Sign out of this portal' }),
  ).toBeTruthy();
});
it('uses the deployed bridge for configuration and login guidance', async () => {
  history.replaceState(null, '', '/portal/getting-started');
  responses({ bridge: 'https://demo.example.org:4501' }, member);
  render(<Portal />);
  const snippet = await screen.findByText(/wss:\/\/demo/, { selector: 'code' });
  expect(JSON.parse(snippet.textContent ?? '')).toEqual({
    application: { bridge_url: 'wss://demo.example.org:4501/ws/websocket' },
  });
  expect(screen.getByText('crystal-lattice auth login bridge')).toBeTruthy();
  expect(
    screen.getByText('crystal-lattice --server --enable-bridge'),
  ).toBeTruthy();
});
it('keeps the requested member page across login', async () => {
  history.replaceState(null, '', '/portal/account');
  responses(info, { name: null });
  render(<Portal />);
  expect(
    (await screen.findByRole('link', { name: 'Sign in' })).getAttribute('href'),
  ).toBe('/login?next=%2Fportal%2Faccount');
});
