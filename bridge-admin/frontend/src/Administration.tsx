import { useEffect, useState, type FormEvent } from 'react';
import { Button } from '@base-ui/react/button';
import { Check, Copy, Mail, RefreshCw, X } from 'lucide-react';
import { request, SessionLost } from './api';

type Invitation = { id: string; email: string; expires: string };
type Person = {
  id: string;
  email: string;
  name: string;
  active: boolean;
  enabled: boolean;
  inherited: boolean;
  pending: boolean;
  review: string | null;
  requested: string | null;
  decision: string | null;
};
type Directory = { invitations: Invitation[]; users: Person[] };
type Outcome = {
  error?: string;
  status?: string;
  url?: string;
  queued?: boolean;
};
const messages: Record<string, string> = {
  invalid_email: 'Enter a valid email address.',
  invalid_input: 'Check the address and invitation lifetime.',
  existing_account:
    'This address already has an account. Review the identity under Users or contact the identity administrator.',
  stale: 'This item has already changed. Review the updated list.',
  ineligible: 'This account needs review by the identity administrator.',
  inherited: 'Access is inherited. Review group membership in Authentik.',
  outstanding:
    'An invitation is already open for this address. Resend it below.',
  saved: 'Invitation saved.',
  revoked: 'Invitation revoked.',
  approved: 'Access approved.',
  declined: 'Request declined.',
  enabled: 'Bridge access enabled.',
  disabled:
    'Bridge access disabled. Existing tokens may work until they expire.',
};
const labels = ['Invitations', 'Pending requests', 'Users'] as const;
type Tab = (typeof labels)[number];
const formatTime = (date: string) =>
  new Date(date).toLocaleString(undefined, {
    dateStyle: 'medium',
    timeStyle: 'long',
  });

export function Administration({
  csrf,
  onExpired,
}: {
  csrf: string;
  onExpired: () => void;
}) {
  const selected = new URLSearchParams(location.search).get('review');
  const [tab, setTab] = useState<Tab>(
    selected ? 'Pending requests' : 'Invitations',
  );
  const [directory, setDirectory] = useState<Directory>();
  const [email, setEmail] = useState('');
  const [days, setDays] = useState(7);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [confirm, setConfirm] = useState<{ action: string; person: Person }>();
  const [filter, setFilter] = useState('');
  const [refresh, setRefresh] = useState(0);
  const [manual, setManual] = useState('');
  useEffect(() => {
    let current = true;
    setDirectory(undefined);
    request<Directory>('operations/list', csrf)
      .then((value) => {
        if (current) setDirectory(value);
      })
      .catch((e) => {
        if (!current) return;
        if (e instanceof SessionLost) onExpired();
        else setError('Could not load the directory. Refresh to try again.');
      });
    return () => {
      current = false;
    };
  }, [csrf, refresh, onExpired]);
  function reset() {
    setManual('');
    setError('');
    setMessage('');
    setConfirm(undefined);
  }
  async function act(action: string, params: object, recipient = '') {
    if (busy || !directory) return;
    reset();
    setBusy(true);
    try {
      const outcome = await request<Outcome>(
        'operations/' + action,
        csrf,
        params,
      );
      if (outcome.error) {
        setError(messages[outcome.error] ?? 'This operation was declined.');
        return;
      }
      if (action === 'copy' && outcome.url) {
        try {
          await navigator.clipboard.writeText(outcome.url);
          setMessage('Invitation link copied.');
        } catch {
          setManual(outcome.url);
        }
        return;
      }
      if (action === 'invite') setEmail('');
      const text = messages[outcome.status ?? ''] ?? 'Updated.';
      setMessage(
        (recipient ? recipient + ' — ' : '') +
          text +
          (outcome.queued ? ' Email requested.' : ''),
      );
      if (outcome.queued === false)
        setError(
          'The change was saved, but the email could not be queued. Retry the email separately.',
        );
    } catch (e) {
      if (e instanceof SessionLost) {
        onExpired();
        return;
      }
      setError(
        'Could not confirm the result. Check the refreshed list before retrying.',
      );
    } finally {
      setBusy(false);
      if (action !== 'copy') setRefresh((x) => x + 1);
    }
  }
  function invite(e: FormEvent) {
    e.preventDefault();
    void act('invite', { email: email.trim(), days }, email.trim());
  }
  const pending = directory?.users.filter((p) => p.pending) ?? [];
  if (selected)
    pending.sort(
      (a, b) => Number(b.review === selected) - Number(a.review === selected),
    );
  const people =
    tab === 'Pending requests'
      ? pending
      : (directory?.users.filter(
          (p) =>
            !p.pending &&
            `${p.name} ${p.email}`.toLowerCase().includes(filter.toLowerCase()),
        ) ?? []);
  const disabled = busy || !directory;
  return (
    <>
      <nav
        aria-label="Administration"
        className="flex flex-wrap gap-2 border-b border-slate-200 pb-3"
      >
        {labels.map((label) => (
          <Button
            key={label}
            disabled={busy}
            aria-pressed={tab === label}
            className={tab === label ? 'action' : 'subtle'}
            onClick={() => {
              reset();
              setTab(label);
            }}
          >
            {label}
            {label === 'Pending requests' &&
              pending.length > 0 &&
              ` (${pending.length})`}
          </Button>
        ))}
        <Button
          className="subtle ml-auto"
          aria-label="Refresh"
          disabled={busy}
          onClick={() => {
            reset();
            setRefresh((x) => x + 1);
          }}
        >
          <RefreshCw size={16} />
        </Button>
      </nav>
      {message && (
        <p role="status" className="break-words text-teal">
          {message}
        </p>
      )}
      {error && (
        <p role="alert" className="text-red-800">
          {error}
        </p>
      )}
      {manual && (
        <label>
          Copy this private link
          <input
            className="field"
            readOnly
            value={manual}
            onFocus={(e) => e.target.select()}
          />
        </label>
      )}
      {!directory && !error && <p role="status">Loading directory…</p>}
      {tab === 'Invitations' ? (
        <>
          <form onSubmit={invite} className="flex flex-wrap items-end gap-3">
            <label className="min-w-0 flex-1 basis-52 text-sm font-medium">
              Email address
              <input
                required
                type="email"
                className="field"
                placeholder="friend@example.com"
                autoComplete="off"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </label>
            <label className="text-sm font-medium">
              Expires in
              <select
                className="field"
                value={days}
                onChange={(e) => setDays(Number(e.target.value))}
              >
                {[1, 7, 14, 30].map((day) => (
                  <option value={day} key={day}>
                    {day} {day === 1 ? 'day' : 'days'}
                  </option>
                ))}
              </select>
            </label>
            <Button type="submit" disabled={disabled} className="action">
              <Mail size={17} />
              Send invitation
            </Button>
          </form>
          <h2 className="font-semibold">Outstanding invitations</h2>
          {directory?.invitations.length === 0 && (
            <p className="text-muted">No outstanding invitations.</p>
          )}
          {directory?.invitations.map((i) => (
            <article aria-label={i.email} key={i.id} className="row">
              <div className="min-w-0">
                <strong className="break-all">{i.email}</strong>
                <p className="text-sm text-muted">
                  Expires {formatTime(i.expires)}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                {['copy', 'resend', 'revoke'].map((a, j) => (
                  <Button
                    key={a}
                    className="subtle"
                    disabled={disabled}
                    onClick={() => void act(a, { id: i.id }, i.email)}
                  >
                    {j === 0 && <Copy size={15} />}{' '}
                    {['Copy link', 'Resend', 'Revoke'][j]}
                  </Button>
                ))}
              </div>
            </article>
          ))}
        </>
      ) : (
        <>
          {tab === 'Users' && (
            <label className="text-sm font-medium">
              Find a user
              <input
                className="field"
                type="search"
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
              />
            </label>
          )}
          {tab === 'Pending requests' &&
            selected &&
            directory &&
            !pending.some((p) => p.review === selected) && (
              <p role="status">This request is no longer pending.</p>
            )}
          {directory && people.length === 0 && (
            <p className="text-muted">
              {tab === 'Users' ? 'No matching users.' : 'No pending requests.'}
            </p>
          )}
          {people.map((p) => (
            <article
              key={p.id}
              aria-label={p.email}
              className={
                'row ' +
                (selected && selected === p.review ? 'bg-emerald-50 p-3' : '')
              }
            >
              <div className="min-w-0">
                <strong className="break-words">{p.name}</strong>
                <p className="break-all">{p.email}</p>
                <p className="text-sm text-muted">
                  {p.pending
                    ? `Requested ${p.requested ? formatTime(p.requested) : ''}`
                    : `Account ${p.active ? 'active' : 'inactive'} · Bridge ${p.enabled ? 'enabled' : 'disabled'}`}
                </p>
              </div>
              {confirm?.person.id === p.id ? (
                <div
                  className="w-full space-y-3 rounded-xl bg-slate-50 p-4"
                  role="group"
                  aria-label="Confirm action"
                >
                  <p className="break-words">
                    {confirm.action === 'disable'
                      ? 'Disable access to this bridge only? Existing tokens may work until expiry.'
                      : confirm.action === 'enable'
                        ? 'Enable access to this bridge?'
                        : confirm.action === 'approve'
                          ? 'Grant bridge access and email this applicant?'
                          : 'Close this request without granting access?'}
                  </p>
                  <div className="flex gap-2">
                    <Button
                      className="action"
                      disabled={disabled}
                      onClick={() =>
                        void act(
                          confirm.action,
                          p.pending
                            ? { id: p.id, review: p.review }
                            : { id: p.id },
                          p.email,
                        )
                      }
                    >
                      <Check size={16} />
                      Confirm
                    </Button>
                    <Button
                      className="subtle"
                      onClick={() => setConfirm(undefined)}
                    >
                      <X size={16} />
                      Cancel
                    </Button>
                  </div>
                </div>
              ) : !p.active || p.inherited ? (
                <span>Review in Authentik</span>
              ) : (
                <div className="flex flex-wrap gap-2">
                  {p.pending ? (
                    ['approve', 'decline'].map((a) => (
                      <Button
                        key={a}
                        disabled={disabled}
                        className={a === 'approve' ? 'action' : 'subtle'}
                        onClick={() => setConfirm({ action: a, person: p })}
                      >
                        {a === 'approve' ? 'Approve' : 'Decline'}
                      </Button>
                    ))
                  ) : (
                    <>
                      {p.decision === 'approved' && p.enabled && (
                        <Button
                          className="subtle"
                          disabled={disabled}
                          onClick={() =>
                            void act(
                              'notify',
                              { id: p.id, review: p.review },
                              p.email,
                            )
                          }
                        >
                          Resend approval
                        </Button>
                      )}
                      <Button
                        className="subtle"
                        disabled={disabled}
                        onClick={() =>
                          setConfirm({
                            action: p.enabled ? 'disable' : 'enable',
                            person: p,
                          })
                        }
                      >
                        {p.enabled ? 'Disable' : 'Enable'} bridge access
                      </Button>
                    </>
                  )}
                </div>
              )}
            </article>
          ))}
        </>
      )}
    </>
  );
}
