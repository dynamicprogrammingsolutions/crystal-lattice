import { useState } from 'react';
import { Button } from '@base-ui/react/button';
import {
  ArrowDownWideNarrow,
  ArrowUpNarrowWide,
  Check,
  ChevronRight,
  Copy,
  Mail,
  Plus,
  Search,
} from 'lucide-react';
import { Avatar, type Section } from './AdminShell';
export type Invitation = { id: string; email: string; expires: string };
export type Person = {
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
export type Directory = { invitations: Invitation[]; users: Person[] };
export type Entry = Person | Invitation;
export type Filter = { query: string; reverse: boolean };
export type Act = (action: string, params: object, recipient: string) => void;
const describe = {
  Requests: [
    'Access requests',
    'Review verified applicants before they can use this bridge.',
    'Applicant',
    'Requested',
    'No pending requests.',
  ],
  Users: [
    'Users',
    'Manage who can connect to this bridge.',
    'User',
    'Bridge access',
    'No users.',
  ],
  Invitations: [
    'Invitations',
    'Manage outstanding invitations and their expiration dates.',
    'Recipient',
    'Expires',
    'No outstanding invitations.',
  ],
};
function dateOf(item: Entry) {
  return 'expires' in item ? item.expires : item.requested;
}
function time(value: string | null, short = false) {
  return value
    ? new Date(value).toLocaleString(undefined, {
        dateStyle: 'medium',
        timeStyle: short ? undefined : 'long',
      })
    : 'Unknown';
}
function title(item: Entry) {
  return 'name' in item && item.name ? item.name : item.email;
}
function Identity({ item }: { item: Entry }) {
  const name = title(item);
  return (
    <span className="identity">
      <Avatar name={name} />
      <span>
        <strong>{name}</strong>
        {name !== item.email && <small>{item.email}</small>}
      </span>
    </span>
  );
}
export function DirectoryList({
  section,
  entries,
  filter,
  setFilter,
  open,
  busy,
}: {
  section: Section;
  entries: Entry[];
  filter: Filter;
  setFilter: (filter: Filter) => void;
  open: (id: string) => void;
  busy: boolean;
}) {
  const [heading, description, label, column, empty] = describe[section];
  const query = filter.query.toLowerCase().trim();
  const rows = entries.filter((item) =>
    `${title(item)} ${item.email}`.toLowerCase().includes(query),
  );
  if (section !== 'Users')
    rows.sort(
      (a, b) => Date.parse(dateOf(a) ?? '') - Date.parse(dateOf(b) ?? ''),
    );
  if (filter.reverse) rows.reverse();
  const sort =
    section === 'Requests'
      ? filter.reverse
        ? 'Newest first'
        : 'Oldest first'
      : filter.reverse
        ? 'Latest expiry'
        : 'Soonest expiry';
  return (
    <>
      <div className="intro">
        <h1>{heading}</h1>
        <p>{description}</p>
        {section !== 'Requests' && (
          <Button
            className="action"
            disabled={busy}
            onClick={() => open('new')}
          >
            <Plus size={18} />
            Invite user
          </Button>
        )}
      </div>
      <section className="directory surface" aria-label={heading}>
        <div className="tools">
          <label>
            <Search size={18} />
            <input
              aria-label="Search"
              type="search"
              placeholder={
                section === 'Invitations'
                  ? 'Search email'
                  : 'Search name or email'
              }
              value={filter.query}
              onChange={(e) => setFilter({ ...filter, query: e.target.value })}
            />
          </label>
          {section !== 'Users' && (
            <Button
              className="subtle"
              aria-label={sort}
              title={sort}
              onClick={() => setFilter({ ...filter, reverse: !filter.reverse })}
            >
              {filter.reverse ? (
                <ArrowUpNarrowWide size={18} />
              ) : (
                <ArrowDownWideNarrow size={18} />
              )}
              <span>{sort}</span>
            </Button>
          )}
        </div>
        <div className="columns" aria-hidden>
          <span>{label}</span>
          <span>{column}</span>
        </div>
        {rows.map((item) => (
          <Button
            className="record"
            key={item.id}
            aria-label={item.email}
            disabled={busy}
            onClick={() => open(item.id)}
          >
            <Identity item={item} />
            {section === 'Users' && 'enabled' in item ? (
              <span className={item.enabled ? 'chip active' : 'chip'}>
                {item.enabled ? 'Enabled' : 'Disabled'}
              </span>
            ) : (
              <span className="date">
                <span>{column} </span>
                {time(dateOf(item), true)}
              </span>
            )}
            <ChevronRight size={18} />
          </Button>
        ))}
        <footer>
          {rows.length
            ? `${rows.length} ${section.toLowerCase().slice(0, -1)}${rows.length === 1 ? '' : 's'}`
            : query
              ? 'No matching results.'
              : empty}
        </footer>
      </section>
    </>
  );
}

export function InviteForm({
  busy,
  back,
  act,
}: {
  busy: boolean;
  back: () => void;
  act: Act;
}) {
  return (
    <>
      <h1>Invite user</h1>
      <form
        className="surface"
        onSubmit={(event) => {
          event.preventDefault();
          const data = new FormData(event.currentTarget);
          const email = String(data.get('email')).trim();
          act('invite', { email, days: Number(data.get('days')) }, email);
        }}
      >
        <label>
          Email address
          <input
            name="email"
            className="field"
            type="email"
            maxLength={254}
            required
            autoComplete="off"
            placeholder="friend@example.org"
            disabled={busy}
          />
        </label>
        <small>The recipient will get a link to join this bridge.</small>
        <label>
          Expires in
          <select
            name="days"
            className="field"
            defaultValue="7"
            disabled={busy}
          >
            {[1, 7, 14, 30].map((day) => (
              <option key={day} value={day}>
                {day} {day === 1 ? 'day' : 'days'}
              </option>
            ))}
          </select>
        </label>
        <div className="actions">
          <Button
            type="button"
            className="subtle"
            disabled={busy}
            onClick={back}
          >
            Cancel
          </Button>
          <Button type="submit" className="action" disabled={busy}>
            <Mail size={17} />
            Send invitation
          </Button>
        </div>
      </form>
    </>
  );
}

const prompts = {
  disable:
    'Disable access to this bridge only? Existing tokens may work until expiry.',
  enable: 'Enable access to this bridge?',
  approve: 'Grant bridge access and email this applicant?',
  decline: 'Close this request without granting access?',
};
function PersonActions({
  person,
  busy,
  act,
}: {
  person: Person;
  busy: boolean;
  act: Act;
}) {
  const [confirm, setConfirm] = useState<keyof typeof prompts>();
  const { id, review, pending, email, enabled } = person;
  if (!person.active || person.inherited)
    return (
      <p>
        Review {person.inherited ? 'inherited access' : 'this account'} in
        Authentik.
      </p>
    );
  if (confirm)
    return (
      <div role="group" aria-label="Confirm action">
        <p>{prompts[confirm]}</p>
        <div className="actions">
          <Button
            className="subtle"
            disabled={busy}
            onClick={() => setConfirm(undefined)}
          >
            Cancel
          </Button>
          <Button
            className="action"
            disabled={busy}
            onClick={() => {
              act(confirm, pending ? { id, review } : { id }, email);
              setConfirm(undefined);
            }}
          >
            <Check size={16} />
            Confirm
          </Button>
        </div>
      </div>
    );
  return pending ? (
    <>
      <p>
        Approving gives this person access to the bridge and emails them setup
        instructions.
      </p>
      <div className="actions">
        <Button
          className="subtle"
          disabled={busy}
          onClick={() => setConfirm('decline')}
        >
          Decline
        </Button>
        <Button
          className="action"
          disabled={busy}
          onClick={() => setConfirm('approve')}
        >
          <Check size={16} />
          Approve
        </Button>
      </div>
    </>
  ) : (
    <>
      <p>
        Changing bridge access keeps this account and its other memberships
        intact.
      </p>
      <div className="actions">
        {person.decision === 'approved' && enabled && (
          <Button
            className="subtle"
            disabled={busy}
            onClick={() => act('notify', { id, review }, email)}
          >
            Resend approval
          </Button>
        )}
        <Button
          className="action"
          disabled={busy}
          onClick={() => setConfirm(enabled ? 'disable' : 'enable')}
        >
          {enabled ? 'Disable' : 'Enable'} bridge access
        </Button>
      </div>
    </>
  );
}
export function EntryDetails({
  item,
  busy,
  act,
}: {
  item: Entry;
  busy: boolean;
  act: Act;
}) {
  return (
    <>
      <h1>
        {'expires' in item
          ? 'Invitation details'
          : item.pending
            ? 'Review request'
            : 'User details'}
      </h1>
      <article className="surface" aria-label={item.email}>
        <Identity item={item} />
        {'expires' in item ? (
          <>
            <dl>
              <dt>Status</dt>
              <dd>Outstanding</dd>
              <dt>Expires</dt>
              <dd>{time(item.expires)}</dd>
            </dl>
            <p>Resending keeps the same invitation link and expiry.</p>
            <div className="actions">
              <Button
                className="subtle"
                disabled={busy}
                onClick={() => act('revoke', { id: item.id }, item.email)}
              >
                Revoke
              </Button>
              <Button
                className="subtle"
                disabled={busy}
                onClick={() => act('copy', { id: item.id }, item.email)}
              >
                <Copy size={15} />
                Copy link
              </Button>
              <Button
                className="action"
                disabled={busy}
                onClick={() => act('resend', { id: item.id }, item.email)}
              >
                Resend
              </Button>
            </div>
          </>
        ) : (
          <>
            <dl>
              {item.pending ? (
                <>
                  <dt>Email</dt>
                  <dd>
                    <span className="chip active">
                      <Check size={14} /> Verified
                    </span>
                  </dd>
                  <dt>Requested</dt>
                  <dd>{time(item.requested)}</dd>
                </>
              ) : (
                <>
                  <dt>Account</dt>
                  <dd>{item.active ? 'Active' : 'Inactive'}</dd>
                </>
              )}
              <dt>Bridge access</dt>
              <dd>
                {item.pending
                  ? 'Pending'
                  : item.enabled
                    ? 'Enabled'
                    : 'Disabled'}
              </dd>
            </dl>
            <PersonActions person={item} act={act} busy={busy} />
          </>
        )}
      </article>
    </>
  );
}
