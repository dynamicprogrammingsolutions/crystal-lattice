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
it('sends an invitation once and distinguishes an unqueued message from a failed grant', async () => {
  const email = 'alice@example.org';
  const calls = mount(
    empty,
    { status: 'saved', queued: false },
    {
      ...empty,
      invitations: [
        { id: 'reference', email, expires: '2026-12-27T00:00:00Z' },
      ],
    },
  );
  await screen.findByText('No outstanding invitations.');
  fireEvent.click(screen.getByRole('button', { name: 'Invite user' }));
  expect(screen.queryByText('No outstanding invitations.')).toBeNull();
  fireEvent.change(screen.getByLabelText('Email address'), {
    target: { value: email },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Send invitation' }));
  expect((await screen.findByRole('alert')).textContent).toContain(
    'could not be queued',
  );
  fireEvent.click(await screen.findByRole('button', { name: email }));
  await screen.findByRole('button', { name: 'Resend' });
  expect(calls).toHaveBeenNthCalledWith(
    2,
    '/api/operations/invite',
    expect.objectContaining({ body: JSON.stringify({ email, days: 7 }) }),
  );
});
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
