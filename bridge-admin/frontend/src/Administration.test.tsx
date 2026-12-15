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
  vi.unstubAllGlobals();
});
const empty = { invitations: [], users: [] };
function mount(...responses: object[]) {
  const fetch = vi.fn(
    async () => new Response(JSON.stringify(responses.shift())),
  );
  vi.stubGlobal('fetch', fetch);
  render(<Administration csrf="proof" onExpired={vi.fn()} />);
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
  fireEvent.change(screen.getByLabelText('Email address'), {
    target: { value: email },
  });
  fireEvent.click(screen.getByRole('button', { name: 'Send invitation' }));
  expect((await screen.findByRole('alert')).textContent).toContain(
    'could not be queued',
  );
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
  fireEvent.click(
    await screen.findByRole('button', { name: 'Pending requests (1)' }),
  );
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
