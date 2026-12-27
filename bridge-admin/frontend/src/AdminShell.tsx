import { useEffect, useRef, type ReactNode } from 'react';
import { Button } from '@base-ui/react/button';
import {
  ChevronRight,
  Inbox,
  LogOut,
  Mail,
  Menu,
  RefreshCw,
  Users,
  X,
} from 'lucide-react';
import logo from './crystal.png';

const sections = { Requests: Inbox, Users, Invitations: Mail };
export type Section = keyof typeof sections;
export type Operator = {
  bridge: string;
  operator: string;
  onLogout: () => void;
};

export function Avatar({ name }: { name: string }) {
  const initials = name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((word) => Array.from(word)[0])
    .join('')
    .toUpperCase();
  return (
    <span aria-hidden className="avatar">
      {initials}
    </span>
  );
}

export function AdminShell({
  bridge,
  operator,
  onLogout,
  section,
  pending,
  busy,
  navigate,
  refresh,
  children,
}: Operator & {
  section: Section;
  pending: number;
  busy: boolean;
  navigate: (section: Section) => void;
  refresh: () => void;
  children: ReactNode;
}) {
  return (
    <WorkspaceShell
      title="Administration"
      section={section}
      name={operator}
      subtitle="Administrator"
      bridge={bridge}
      onLogout={onLogout}
      busy={busy}
      refresh={refresh}
      navigation={(close) => (
        <>
          <nav aria-label="Administration">
            {(Object.keys(sections) as Section[]).map((label) => {
              const Icon = sections[label];
              return (
                <Button
                  key={label}
                  aria-current={section === label ? 'page' : undefined}
                  disabled={busy}
                  onClick={() => {
                    close();
                    navigate(label);
                  }}
                >
                  <Icon size={18} />
                  {label}
                  {label === 'Requests' && pending > 0 && (
                    <span className="badge">{pending}</span>
                  )}
                </Button>
              );
            })}
          </nav>
          <a
            className="mx-3 mb-4 mt-2 text-sm font-medium text-slate-200 hover:underline"
            href="/portal"
          >
            ← My account
          </a>
        </>
      )}
    >
      {children}
    </WorkspaceShell>
  );
}

export function WorkspaceShell({
  title,
  section,
  name,
  subtitle,
  bridge,
  onLogout,
  busy,
  refresh,
  navigation,
  children,
}: {
  title: string;
  section: string;
  name: string;
  subtitle: string;
  bridge: string;
  onLogout: () => void;
  busy?: boolean;
  refresh?: () => void;
  navigation: (close: () => void) => ReactNode;
  children: ReactNode;
}) {
  const drawer = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const desktop = window.matchMedia?.('(min-width: 801px)');
    function resized() {
      if (desktop?.matches) drawer.current?.close();
    }
    desktop?.addEventListener('change', resized);
    return () => desktop?.removeEventListener('change', resized);
  }, []);
  function sidebar(mobile: boolean) {
    return (
      <div className="sidebar">
        <div className="brand">
          <img src={logo} width="32" height="32" alt="" />
          Crystal Lattice
          {mobile && (
            <Button
              aria-label="Close menu"
              onClick={() => drawer.current?.close()}
            >
              <X />
            </Button>
          )}
        </div>
        <div className="deployment">
          <small>
            {title === 'Administration' ? 'Managing bridge' : 'Bridge'}
          </small>
          <strong title={bridge}>{bridge.replace(/^https:\/\//, '')}</strong>
        </div>
        {navigation(() => {
          if (mobile) drawer.current?.close();
        })}
        <div className="profile">
          <Avatar name={name} />
          <div>
            <strong>{name}</strong>
            <small>{subtitle}</small>
          </div>
          <Button aria-label="Sign out" title="Sign out" onClick={onLogout}>
            <LogOut size={18} />
          </Button>
        </div>
      </div>
    );
  }
  return (
    <div className="admin">
      <aside>{sidebar(false)}</aside>
      <dialog
        ref={drawer}
        aria-label={`${title} menu`}
        id="admin-menu"
        onClick={(e) => {
          if (e.target === drawer.current) drawer.current?.close();
        }}
      >
        {sidebar(true)}
      </dialog>
      <div className="workspace">
        <header>
          <Button
            className="menu"
            aria-label="Open menu"
            aria-haspopup="dialog"
            aria-controls="admin-menu"
            onClick={() => drawer.current?.showModal()}
          >
            <Menu size={23} />
          </Button>
          <span>
            {title} <ChevronRight size={16} />
          </span>
          <strong>{section}</strong>
          {refresh && (
            <Button
              className="refresh"
              title="Refresh"
              aria-label="Refresh"
              disabled={busy}
              onClick={refresh}
            >
              <RefreshCw size={17} />
            </Button>
          )}
        </header>
        <main>{children}</main>
      </div>
    </div>
  );
}
