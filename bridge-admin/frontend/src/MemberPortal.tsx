import { useState } from 'react';
import { Button } from '@base-ui/react/button';
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Check,
  ChevronRight,
  CircleUserRound,
  Copy,
  LayoutDashboard,
  LogOut,
  Monitor,
  ShieldCheck,
  Smartphone,
  Terminal,
} from 'lucide-react';
import { WorkspaceShell } from './AdminShell';
import './member.css';

const status = {
  active: [
    'Active',
    'Use this account on your server and in Crystal Lattice Control.',
  ],
  pending: [
    'Awaiting approval',
    'Your request is with the bridge administrator. We’ll email you when access is approved.',
  ],
  declined: [
    'Request declined',
    'Contact the bridge administrator if you need your request reviewed.',
  ],
  disabled: [
    'Disabled',
    'Contact the bridge administrator to request access to this bridge.',
  ],
};
const methodLabels = { password: 'Password', apple: 'Apple', google: 'Google' };
export type Profile = {
  name: string;
  email: string;
  csrf: string;
  operator: boolean;
  access: keyof typeof status;
  methods?: (keyof typeof methodLabels)[];
};
const sections = [
  { label: 'Overview', path: '/portal', icon: LayoutDashboard },
  { label: 'Getting started', path: '/portal/getting-started', icon: BookOpen },
  { label: 'Account', path: '/portal/account', icon: CircleUserRound },
];

function CopyValue({ value, label }: { value: string; label: string }) {
  const [result, setResult] = useState('');
  return (
    <div className="copy-field">
      <div>
        <code>{value}</code>
        <Button
          className="subtle"
          onClick={async () => {
            try {
              await navigator.clipboard.writeText(value);
              setResult('Copied.');
            } catch {
              setResult('Select the text to copy it manually.');
            }
          }}
        >
          <Copy size={16} />
          {label}
        </Button>
      </div>
      <p role="status">{result}</p>
    </div>
  );
}
export function BridgeAddress({ bridge }: { bridge: string }) {
  return <CopyValue value={bridge} label="Copy bridge address" />;
}

function GettingStarted({ bridge }: { bridge: string }) {
  const endpoint = new URL('/ws/websocket', bridge);
  endpoint.protocol = 'wss:';
  const config = JSON.stringify(
    { application: { bridge_url: endpoint.href } },
    null,
    2,
  );
  return (
    <>
      <h1>Getting started</h1>
      <p>Run a server on your computer, then connect from another device.</p>
      <ol className="surface setup-steps">
        <li>
          <h2>Install Crystal Lattice</h2>
          <p>
            Install the command-line tools on the computer that will host your
            sessions. Choose a Control app for the device you’ll connect from.
          </p>
          <div className="resource-links">
            <a href="https://docs.crystallattice.dev/packages/application-python/installation/">
              <Terminal size={16} /> Install the CLI
            </a>
            <a href="https://crystallattice.dev/#getting-started">
              <Monitor size={16} /> Desktop download
            </a>
            <a href="https://crystallattice.dev/mobile/">
              <Smartphone size={16} /> Mobile options
            </a>
          </div>
        </li>
        <li>
          <h2>Set the bridge address</h2>
          <p>
            Merge this setting into your server’s{' '}
            <a href="https://docs.crystallattice.dev/packages/application-python/configuration/">
              JSON configuration
            </a>
            . If <code>.crystal/profile.json</code> already sets{' '}
            <code>bridge_url</code>, update it too.
          </p>
          <CopyValue label="Copy configuration" value={config} />
        </li>
        <li>
          <h2>Sign in and start the server</h2>
          <p>
            Run the first command in your project folder. Follow the browser
            instructions, then run the second command and leave it running.
          </p>
          <CopyValue
            label="Copy login command"
            value="crystal-lattice auth login bridge"
          />
          <CopyValue
            label="Copy start command"
            value="crystal-lattice --server --enable-bridge"
          />
        </li>
        <li>
          <h2>Connect from Control</h2>
          <p>
            Add this bridge in Crystal Lattice Control, sign in with the same
            account and select your server. If prompted, enter the pairing code
            shown in the server terminal.
          </p>
          <BridgeAddress bridge={bridge} />
          <a
            className="guide-link"
            href="https://docs.crystallattice.dev/packages/bridge-elixir/quickstart/#connect-to-an-existing-bridge"
          >
            Connection guide <ArrowUpRight size={16} />
          </a>
        </li>
      </ol>
    </>
  );
}

function Account({
  profile,
  onLogout,
}: {
  profile: Profile;
  onLogout: () => void;
}) {
  return (
    <>
      <h1>Account</h1>
      <p>Your identity and sign-in methods for this bridge.</p>
      <section className="surface member-panel">
        <h2>Personal details</h2>
        <dl className="account-details">
          <dt>Name</dt>
          <dd>{profile.name}</dd>
          <dt>Email</dt>
          <dd>{profile.email || 'No email address'}</dd>
        </dl>
      </section>
      <section className="surface member-panel">
        <h2>Sign-in methods</h2>
        {profile.methods?.length ? (
          <ul className="methods">
            {profile.methods.map((method) => (
              <li key={method}>
                <Check size={17} aria-hidden />
                {methodLabels[method]}
              </li>
            ))}
          </ul>
        ) : (
          <p>Sign-in method information is unavailable.</p>
        )}
      </section>
      <Button className="subtle" onClick={onLogout}>
        <LogOut size={16} />
        Sign out of this portal
      </Button>
    </>
  );
}

export function MemberPortal({
  profile,
  bridge,
  path,
  onLogout,
}: {
  profile: Profile;
  bridge: string;
  path: string;
  onLogout: () => void;
}) {
  const section = sections.find((item) => item.path === path) ?? sections[0];
  const [label, description] = status[profile.access];
  return (
    <WorkspaceShell
      title="My account"
      section={section.label}
      name={profile.name}
      subtitle={profile.operator ? 'Administrator' : 'Member'}
      bridge={bridge}
      onLogout={onLogout}
      navigation={() => (
        <nav aria-label="My account">
          {sections.map(({ label, path, icon: Icon }) => (
            <a
              key={path}
              href={path}
              aria-current={section.path === path ? 'page' : undefined}
            >
              <Icon size={18} />
              {label}
            </a>
          ))}
          {profile.operator && (
            <a className="admin-switch" href="/admin">
              <ShieldCheck size={18} />
              Administration
              <ArrowRight size={16} />
            </a>
          )}
        </nav>
      )}
    >
      <div className="member-page">
        {section.path === '/portal/account' ? (
          <Account profile={profile} onLogout={onLogout} />
        ) : section.path === '/portal/getting-started' ? (
          <GettingStarted bridge={bridge} />
        ) : (
          <>
            <h1>Welcome, {profile.name}</h1>
            <p>{profile.email}</p>
            <section className="surface member-panel">
              <div className="access-heading">
                <h2>Bridge access</h2>
                <span data-access={profile.access}>{label}</span>
              </div>
              <p>{description}</p>
              <BridgeAddress bridge={bridge} />
            </section>
            <a className="surface setup-link" href="/portal/getting-started">
              <BookOpen size={22} aria-hidden />
              <div>
                <h2>Getting started</h2>
                <p>
                  Install the apps, configure your server and connect a device.
                </p>
              </div>
              <ChevronRight size={19} aria-hidden />
            </a>
          </>
        )}
      </div>
    </WorkspaceShell>
  );
}
