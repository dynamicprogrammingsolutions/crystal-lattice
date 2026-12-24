import {
  cleanup,
  render,
  screen,
  fireEvent,
  waitFor,
} from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { Administration } from './Administration';

afterEach(() => {
  cleanup();
  history.replaceState(null, '', '/');
  vi.unstubAllGlobals();
});
const empty = { invitations: [], users: [] };
function mount(...responses: object[]) {
  const fetch = vi.fn(
    async () => new Response(JSON.stringify(responses.shift())),
  );
  vi.stubGlobal('fetch', fetch);
  render(
    <Administration
      bridge="https://bridge.example.org"
      operator="Admin"
      onLogout={vi.fn()}
      csrf="proof"
      onExpired={vi.fn()}
    />,
  );
  return fetch;
}
it.each(['email', 'username'] as const)(
  'creates a private %s link before optional delivery',
  async (method) => {
    const target = method === 'email' ? 'alice@example.org' : 'alice';
    const id = 'reference';
    const url = 'https://auth.example.org/?itoken=private';
    const directory = {
      ...empty,
      invitations: [{ id, [method]: target, expires: '2026-12-27T00:00:00Z' }],
    };
    const calls = mount(
      empty,
      { status: 'created', id, url },
      directory,
      { status: 'saved', queued: false },
      directory,
    );
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal('navigator', { clipboard: { writeText } });
    await screen.findByText('No outstanding invitations.');
    fireEvent.click(screen.getByRole('button', { name: 'Invite user' }));
    if (method === 'username')
      fireEvent.click(screen.getByRole('radio', { name: 'Username' }));
    fireEvent.change(
      screen.getByLabelText(
        method === 'email' ? 'Email address' : 'Assigned username',
      ),
      { target: { value: target } },
    );
    expect(screen.queryByRole('button', { name: 'Send email' })).toBeNull();
    fireEvent.click(screen.getByRole('button', { name: 'Create invitation' }));
    expect(
      ((await screen.findByLabelText('Invitation link')) as HTMLInputElement)
        .value,
    ).toBe(url);
    expect(JSON.stringify(history.state)).not.toContain('private');
    expect(writeText).not.toHaveBeenCalled();
    expect(calls).toHaveBeenNthCalledWith(
      2,
      '/api/operations/invite',
      expect.objectContaining({
        body: JSON.stringify({ [method]: target, days: 7, delivery: 'link' }),
      }),
    );
    fireEvent.click(screen.getByRole('button', { name: 'Copy link' }));
    await screen.findByText('Invitation link copied.');
    expect(writeText).toHaveBeenCalledWith(url);
    expect(calls).toHaveBeenCalledTimes(3);
    if (method === 'username') {
      expect(screen.queryByRole('button', { name: 'Send email' })).toBeNull();
      return;
    }
    fireEvent.click(screen.getByRole('button', { name: 'Send email' }));
    expect((await screen.findByRole('alert')).textContent).toContain(
      'could not be queued',
    );
    expect(
      ((await screen.findByLabelText('Invitation link')) as HTMLInputElement)
        .value,
    ).toBe(url);
    expect(calls).toHaveBeenNthCalledWith(
      4,
      '/api/operations/resend',
      expect.objectContaining({ body: JSON.stringify({ id }) }),
    );
  },
);
it('shows a changed review after confirmation and reconciles the directory', async () => {
  const user = {
    id: 'person',
    name: 'A',
    active: true,
    email: 'a@example.org',
    pending: true,
    review: 'ticket',
  };
  const calls = mount({ ...empty, users: [user] }, { error: 'stale' }, empty);
  fireEvent.click(await screen.findByRole('button', { name: 'Requests 1' }));
  expect(screen.queryByRole('button', { name: 'Invite user' })).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: user.email }));
  fireEvent.click(screen.getByRole('button', { name: 'Approve' }));
  expect(calls).toHaveBeenCalledTimes(1);
  fireEvent.click(screen.getByRole('button', { name: 'Confirm' }));
  await waitFor(() =>
    expect(screen.getByRole('alert').textContent).toMatch(/already changed/),
  );
  expect(await screen.findByText('No pending requests.')).toBeTruthy();
  expect(calls).toHaveBeenNthCalledWith(
    2,
    '/api/operations/approve',
    expect.objectContaining({
      body: JSON.stringify({ id: 'person', review: 'ticket' }),
    }),
  );
});

it('keeps the filtered user list when returning from details or cancelling an invite', async () => {
  const email = 'name@example.org';
  const calls = mount({
    ...empty,
    users: [
      {
        id: 'p',
        email,
        name: 'Sample User',
        enabled: true,
        active: true,
        pending: false,
      },
    ],
  });
  await screen.findByText('No outstanding invitations.');
  const click = (name: string) =>
    fireEvent.click(screen.getByRole('button', { name }));
  click('Users');
  fireEvent.change(screen.getByRole('searchbox'), {
    target: { value: 'name@' },
  });
  click(email);
  expect(screen.queryByRole('searchbox')).toBeNull();
  expect(screen.queryByRole('button', { name: 'Invite user' })).toBeNull();
  click('Disable bridge access');
  click('Cancel');
  expect(screen.getByText('Enabled')).toBeTruthy();
  click('Back to users');
  expect(
    ((await screen.findByRole('searchbox')) as HTMLInputElement).value,
  ).toBe('name@');
  click('Invite user');
  expect(screen.queryByText(email)).toBeNull();
  click('Cancel');
  expect(
    ((await screen.findByRole('searchbox')) as HTMLInputElement).value,
  ).toBe('name@');
  expect(calls).toHaveBeenCalledTimes(1);
});

it('opens only the linked applicant and never decides on navigation', async () => {
  const review = 'a'.repeat(32);
  history.replaceState(null, '', '/?review=' + review);
  const calls = mount({
    ...empty,
    users: [
      {
        id: 'one',
        name: 'A',
        email: 'a@example.org',
        active: true,
        review,
        pending: true,
      },
      {
        id: 'two',
        name: 'B',
        email: 'b@example.org',
        active: true,
        review: 'other',
        pending: true,
      },
    ],
  });
  await screen.findByRole('article', { name: 'a@example.org' });
  expect(screen.queryByText('b@example.org')).toBeNull();
  fireEvent.click(screen.getByRole('button', { name: 'Back to requests' }));
  expect(screen.getByText('b@example.org')).toBeTruthy();
  expect(location.search).toBe('');
  expect(calls).toHaveBeenCalledTimes(1);
});
