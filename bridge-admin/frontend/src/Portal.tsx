import logo from './crystal.png';
import { request } from './api';
import { Administration } from './Administration';
import { useCallback, useEffect, useState, type ReactNode } from 'react';
import { Button } from '@base-ui/react/button';
import { ArrowRight, CheckCircle } from 'lucide-react';
import { MemberPortal, BridgeAddress, type Profile } from './MemberPortal';

type Session = { name: null } | Profile;

function Frame({ children, bridge }: { children: ReactNode; bridge?: string }) {
  return (
    <main className="mx-auto max-w-3xl px-5 pb-12">
      <header className="flex flex-wrap items-center justify-between gap-3 py-8">
        <a
          href="/"
          className="flex items-center gap-2 text-lg font-semibold tracking-tight"
        >
          <img src={logo} alt="" width="32" height="32" />
          Crystal Lattice
        </a>
        <span className="break-all font-mono text-sm text-muted">{bridge}</span>
      </header>
      <section className="card space-y-5">{children}</section>
    </main>
  );
}

function Setup({ bridge }: { bridge: string }) {
  return (
    <>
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
      <BridgeAddress bridge={bridge} />
    </>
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
          path === '/welcome' ? undefined : await request<Session>('session');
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
  if (path === '/welcome' && bridge)
    return (
      <Frame>
        <CheckCircle className="text-teal" aria-hidden />
        <h1 className="text-3xl font-semibold">Welcome to Crystal Lattice</h1>
        <Setup bridge={bridge} />
        <a href="/portal" className="action">
          Open portal
        </a>
      </Frame>
    );
  if (!session)
    return (
      <Frame>
        <p role="status">Loading…</p>
      </Frame>
    );
  const review = location.search.match(/^\?review=[0-9a-f]{32}$/);
  const admin =
    path === '/admin' || path.startsWith('/admin/') || Boolean(review);
  const login = review
    ? `/login${location.search}`
    : admin || path.startsWith('/portal/')
      ? `/login?next=${encodeURIComponent(path)}`
      : '/login';
  if (session.name !== null && session.operator && admin) {
    return (
      <Administration
        csrf={session.csrf}
        operator={session.name}
        bridge={bridge}
        onExpired={expire}
        onLogout={logout}
      />
    );
  }
  if (
    session.name !== null &&
    (path === '/portal' || path.startsWith('/portal/') || admin)
  ) {
    return (
      <MemberPortal
        profile={session}
        bridge={bridge}
        path={path}
        onLogout={logout}
      />
    );
  }
  return (
    <Frame bridge={bridge}>
      <p className="eyebrow">Crystal Lattice Bridge</p>
      <h1 className="max-w-lg text-4xl font-semibold tracking-tight sm:text-5xl">
        Connect to your servers from anywhere.
      </h1>
      <p className="max-w-lg text-lg text-muted">
        Pick up your sessions on your phone or desktop, even when you’re away
        from your computer.
      </p>
      {new URLSearchParams(location.search).has('login') && (
        <p role="alert">
          Sign-in failed. Try again or contact the bridge administrator.
        </p>
      )}
      <div className="flex flex-wrap items-center gap-3">
        {session.name !== null ? (
          <>
            <a className="action" href="/portal">
              Open portal <ArrowRight size={18} />
            </a>
            {session.operator && (
              <a href="/admin" className="subtle">
                Administration
              </a>
            )}
            <Button className="subtle" onClick={logout}>
              Sign out
            </Button>
          </>
        ) : (
          <>
            <a href={login} className="action">
              Sign in <ArrowRight size={18} />
            </a>
            {registration ? (
              <a className="subtle" href="/register">
                Register
              </a>
            ) : (
              <span className="text-sm text-muted">
                Registration is by invitation only.
              </span>
            )}
          </>
        )}
      </div>
      <a
        href="/welcome"
        className="inline-block text-sm font-semibold text-teal underline underline-offset-4"
      >
        Getting started
      </a>
    </Frame>
  );
}
