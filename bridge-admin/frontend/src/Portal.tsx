import { request } from './api';
import { Administration } from './Administration';
import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { Button } from '@base-ui/react/button';
import { ArrowRight, Box, CheckCircle, Copy, LogOut } from 'lucide-react';

type Session = { name: null } | { name: string; csrf: string };

function Frame({ children, bridge }: { children: ReactNode; bridge?: string }) {
  return (
    <main className="mx-auto max-w-3xl px-5 pb-12">
      <header className="flex flex-wrap items-center justify-between gap-3 py-8">
        <div className="flex items-center gap-2 text-lg font-semibold tracking-tight">
          <Box aria-hidden className="text-teal" />
          Crystal Lattice
        </div>
        <span className="break-all font-mono text-sm text-muted">{bridge}</span>
      </header>
      <section className="card space-y-5">{children}</section>
    </main>
  );
}

function Welcome({ bridge }: { bridge: string }) {
  const [message, setMessage] = useState('');
  async function copy() {
    try {
      await navigator.clipboard.writeText(bridge);
      setMessage('Bridge address copied.');
    } catch {
      setMessage('Select the address above to copy it manually.');
    }
  }
  return (
    <Frame>
      <CheckCircle className="text-teal" aria-hidden />
      <h1 className="text-3xl font-semibold">Welcome to Crystal Lattice</h1>
      <ol className="list-decimal space-y-3 pl-5">
        <li>Install Crystal Lattice Control on your phone or desktop.</li>
        <li>
          On your computer, configure the Crystal Lattice server with the bridge
          address below and sign in.
        </li>
        <li>
          Select the same bridge in Control and sign in with the same account.
          Open your server in the list. If the list is empty, check that the
          server is running and signed in.
        </li>
      </ol>
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 p-4">
        <code className="break-all select-all">{bridge}</code>
        <Button className="subtle" onClick={copy}>
          <Copy size={16} />
          Copy bridge address
        </Button>
      </div>
      <p role="status">{message}</p>
    </Frame>
  );
}

export function Portal() {
  const [bridge, setBridge] = useState('');
  const [session, setSession] = useState<Session>();
  const [error, setError] = useState(false);
  const path = location.pathname;
  const expire = useCallback(() => setSession({ name: null }), []);
  const [registration, setRegistration] = useState('');
  useEffect(() => {
    let generation = 0;
    function hide() {
      generation++;
      setSession(undefined);
    }
    async function load() {
      if (path === '/request-received') return;
      const current = ++generation;
      try {
        const info = await request<{ bridge: string; registration?: string }>(
          'public',
        );
        const user =
          path === '/' ? await request<Session>('session') : undefined;
        if (current === generation) {
          setBridge(info.bridge);
          setRegistration(info.registration ?? '');
          setSession(user);
          setError(false);
        }
      } catch {
        if (current === generation) {
          setError(true);
          setSession(undefined);
        }
      }
    }
    function show(event: PageTransitionEvent) {
      if (event.persisted) void load();
    }
    window.addEventListener('pagehide', hide);
    window.addEventListener('pageshow', show);
    void load();
    return () => {
      hide();
      window.removeEventListener('pagehide', hide);
      window.removeEventListener('pageshow', show);
    };
  }, [path]);
  async function logout() {
    if (!session || session.name === null) return;
    setSession(undefined);
    try {
      await request('logout', session.csrf);
      location.replace('/');
    } catch {
      setError(true);
    }
  }
  if (path === '/request-received')
    return (
      <Frame>
        <h1 className="text-3xl font-semibold">Request received</h1>
        <p>
          Your request is in the administrator’s review list. They’ll respond
          soon. We’ll email you when your access is approved.
        </p>
      </Frame>
    );
  if (error)
    return (
      <Frame>
        <p role="alert">
          We couldn’t confirm your session. Reload the page to try again.
        </p>
        <Button className="action" onClick={() => location.reload()}>
          Reload
        </Button>
      </Frame>
    );
  if (path === '/welcome' && bridge) return <Welcome bridge={bridge} />;
  if (!session)
    return (
      <Frame>
        <p role="status">Loading…</p>
      </Frame>
    );
  return (
    <Frame bridge={bridge}>
      <h1 className="text-3xl font-semibold tracking-tight">
        Bridge administration
      </h1>
      {session.name === null ? (
        <>
          {new URLSearchParams(location.search).has('login') && (
            <p role="alert">
              Sign-in failed. Check that you have administrator access to this
              bridge.
            </p>
          )}
          <p className="text-muted">
            Sign in with your administrator account for this bridge.
          </p>
          <a
            href={
              location.search.match(/^\?review=[0-9a-f]{32}$/)
                ? `/auth/login${location.search}`
                : '/auth/login'
            }
            className="action"
          >
            Sign in <ArrowRight size={18} />
          </a>
          {registration && (
            <a className="subtle ml-2" href={registration}>
              Request access
            </a>
          )}
        </>
      ) : (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span>
              Signed in as <strong>{session.name}</strong>
            </span>
            <Button className="subtle" onClick={logout}>
              <LogOut size={16} />
              Sign out
            </Button>
          </div>
          <Administration csrf={session.csrf} onExpired={expire} />
        </>
      )}
    </Frame>
  );
}
