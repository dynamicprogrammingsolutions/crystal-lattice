import { useEffect, useRef, useState } from 'react';
import { Button } from '@base-ui/react/button';
import { ArrowLeft } from 'lucide-react';
import { request, SessionLost } from './api';
import { AdminShell, type Operator, type Section } from './AdminShell';
import {
  DirectoryList,
  EntryDetails,
  InviteForm,
  type Filter,
  type Directory,
  type Invitation,
} from './Directory';
type Outcome = {
  error?: string;
  status?: string;
  url?: string;
  id?: string;
  queued?: boolean;
};
const messages: Record<string, string> = {
  invalid_email: 'Enter a valid email address.',
  invalid_input: 'Check the recipient and invitation lifetime.',
  invalid_username:
    'Choose a different username using letters, numbers, dots, underscores, plus or minus signs.',
  existing_account:
    'This recipient already has an account. Review the identity under Users or contact the identity administrator.',
  stale: 'This item has already changed. Review the updated list.',
  ineligible: 'This account needs review by the identity administrator.',
  inherited: 'Access is inherited. Review group membership in Authentik.',
  outstanding: 'An invitation is already open for this recipient.',
  created: 'Invitation created. No email sent.',
  saved: 'Invitation saved.',
  revoked: 'Invitation revoked.',
  approved: 'Access approved.',
  declined: 'Request declined.',
  enabled: 'Bridge access enabled.',
  disabled:
    'Bridge access disabled. Existing tokens may work until they expire.',
};

type View = { section: Section; id?: string; review?: string };
// Keep emails, directory results and private links out of history.
function currentView(): View {
  const review = new URLSearchParams(location.search).get('review');
  if (review) return { section: 'Requests', review };
  const section =
    location.pathname === '/admin/users'
      ? 'Users'
      : location.pathname === '/admin/requests'
        ? 'Requests'
        : 'Invitations';
  const saved = history.state?.adminView;
  return saved?.section === section ? saved : { section };
}
const defaultFilter = { query: '', reverse: false };
export function Administration({
  csrf,
  onExpired,
  ...operator
}: Operator & { csrf: string; onExpired: () => void }) {
  const [view, setView] = useState(currentView);
  const { section, id, review } = view;
  const [filters, setFilters] = useState<Record<Section, Filter>>({
    Users: defaultFilter,
    Invitations: defaultFilter,
    Requests: defaultFilter,
  });
  const [directory, setDirectory] = useState<Directory>();
  const [loadError, setLoadError] = useState(false);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [link, setLink] = useState<{ id: string; url: string }>();
  const [refresh, setRefresh] = useState(0);
  const screen = useRef<HTMLDivElement>(null);
  useEffect(() => {
    let current = true;
    setLoadError(false);
    request<Directory>('operations/list', csrf)
      .then((value) => {
        if (current) setDirectory(value);
      })
      .catch((e) => {
        if (!current) return;
        if (e instanceof SessionLost) onExpired();
        else setLoadError(true);
      });
    return () => {
      current = false;
    };
  }, [csrf, refresh, onExpired]);
  function reload() {
    setDirectory(undefined);
    setRefresh((x) => x + 1);
  }
  function reset() {
    setLink(undefined);
    setError('');
    setMessage('');
  }
  useEffect(() => {
    function restore() {
      reset();
      setView(currentView());
    }
    window.addEventListener('popstate', restore);
    return () => window.removeEventListener('popstate', restore);
  }, []);
  useEffect(() => {
    screen.current?.focus();
  }, [view]);
  function navigate(next: View, replace = false) {
    reset();
    const route = `/admin/${next.section.toLowerCase()}`;
    if (replace) history.replaceState({ adminView: next }, '', route);
    else history.pushState({ adminView: next }, '', route);
    setView(next);
  }
  function back() {
    if (id && link?.id === id && section === 'Invitations')
      navigate({ section }, true);
    else if (id) history.back();
    else navigate({ section }, true);
  }
  async function copy(invitation: Invitation) {
    if (busy) return;
    if (link?.id !== invitation.id) {
      await act(
        'copy',
        { id: invitation.id },
        invitation.email ?? invitation.username,
      );
      return;
    }
    await copyUrl(link.url);
  }
  async function copyUrl(url: string) {
    setError('');
    try {
      await navigator.clipboard.writeText(url);
      setMessage('Invitation link copied.');
    } catch {
      setMessage('Select the invitation link to copy it manually.');
    }
  }
  async function act(action: string, params: object, recipient: string) {
    if (busy || !directory) return;
    setError('');
    setMessage('');
    setBusy(true);
    try {
      const outcome = await request<Outcome>(
        'operations/' + action,
        csrf,
        params,
      );
      if (outcome.error) {
        if (outcome.error === 'stale') navigate({ section }, true);
        setError(messages[outcome.error] ?? 'This operation was declined.');
        return;
      }
      if (action === 'copy' && outcome.url && id) {
        setLink({ id, url: outcome.url });
        await copyUrl(outcome.url);
        return;
      }
      if (action === 'invite' && outcome.id && outcome.url) {
        setFilters((old) => ({ ...old, Invitations: defaultFilter }));
        navigate({ section: 'Invitations', id: outcome.id }, true);
        setLink({ id: outcome.id, url: outcome.url });
      } else if (['approve', 'decline', 'revoke'].includes(action))
        navigate({ section }, true);
      const text = messages[outcome.status ?? ''] ?? 'Updated.';
      setMessage(
        `${recipient} — ${text}${outcome.queued ? ' Email requested.' : ''}`,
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
      if (action !== 'copy') reload();
    }
  }
  const pending = directory?.users.filter((p) => p.pending) ?? [];
  const entries =
    section === 'Requests'
      ? pending
      : section === 'Users'
        ? directory?.users.filter((p) => !p.pending)
        : directory?.invitations;
  const item = review
    ? pending.find((p) => p.review === review)
    : entries?.find((p) => p.id === id);
  const detail = Boolean(id || review);
  return (
    <AdminShell
      {...operator}
      section={section}
      pending={pending.length}
      busy={busy}
      refresh={() => {
        reset();
        reload();
      }}
      navigate={(next) => navigate({ section: next })}
    >
      <div className={detail ? 'detail' : 'listing'} ref={screen} tabIndex={-1}>
        {detail && (
          <Button className="back" disabled={busy} onClick={back}>
            <ArrowLeft size={18} />
            Back to {section.toLowerCase()}
          </Button>
        )}
        {message && (
          <p role="status" className="feedback">
            {message}
          </p>
        )}
        {error && (
          <p role="alert" className="feedback">
            {error}
          </p>
        )}
        {loadError ? (
          <p role="alert" className="feedback">
            Could not load the directory. Refresh to try again.
          </p>
        ) : (
          !directory && <p role="status">Loading directory…</p>
        )}
        {id === 'new' && section !== 'Requests' ? (
          <InviteForm back={back} busy={busy || !directory} act={act} />
        ) : (
          directory &&
          entries &&
          (!detail ? (
            <DirectoryList
              section={section}
              entries={entries}
              filter={filters[section]}
              setFilter={(value) =>
                setFilters((old) => ({ ...old, [section]: value }))
              }
              open={(id) => navigate({ section, id })}
              busy={busy}
            />
          ) : item ? (
            <EntryDetails
              key={item.id}
              item={item}
              act={act}
              busy={busy}
              link={link?.id === item.id ? link.url : undefined}
              copy={copy}
            />
          ) : (
            <p role="status">
              {section === 'Requests'
                ? 'This request is no longer pending.'
                : 'This item is no longer available.'}
            </p>
          ))
        )}
      </div>
    </AdminShell>
  );
}
