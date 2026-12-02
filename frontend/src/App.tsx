import { useState } from 'react';
import type { FormEvent, ReactNode } from 'react';
import {
  BrowserRouter,
  Link,
  NavLink,
  Navigate,
  Outlet,
  Route,
  Routes,
  useLocation,
} from 'react-router-dom';
import { ApiError, message } from './api';
import { Emails, EmailDetail } from './pages/Emails';
import { ContextPage } from './pages/Context';
import { Audit } from './pages/Audit';
import { Reports } from './pages/Reports';
import { Users } from './pages/Users';
import { Account } from './pages/Account';
import { Dashboard } from './pages/Dashboard';
import { Alerts } from './pages/Alerts';
import { AlertDetail } from './pages/AlertDetail';
import { AuthProvider, useAuth } from './auth';
import { ErrorState, LoadingState, label } from './components';
import { NotificationBell } from './NotificationBell';
import { LiveUpdates } from './LiveUpdates';
import { Assistant } from './Assistant';
import { UsageAudit } from './UsageAudit';
import { ThemeProvider, ThemeToggle } from './theme';
import { LocaleProvider, LocaleToggle, useI18n } from './i18n';
import {
  IconAccount,
  IconAlerts,
  IconAudit,
  IconDashboard,
  IconExecutive,
  IconEye,
  IconEyeOff,
  IconLogOut,
  IconMail,
  IconReports,
  IconShield,
  IconUsers,
  IconVendor,
} from './icons';

function Login() {
  const { t } = useI18n();
  const { user, login } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [capsLockActive, setCapsLockActive] = useState(false);
  const location = useLocation();
  if (user)
    return (
      <Navigate
        to={(location.state as { from?: string } | null)?.from || '/'}
        replace
      />
    );
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const values = new FormData(form);
    setBusy(true);
    setError('');
    try {
      await login(String(values.get('email')), String(values.get('password')));
      form.reset();
    } catch (e) {
      setError(
        e instanceof ApiError && e.status === 401
          ? t('login.invalidCredentials')
          : message(e),
      );
    } finally {
      setBusy(false);
    }
  }

  function handlePasswordKey(e: React.KeyboardEvent<HTMLInputElement>) {
    setCapsLockActive(e.getModifierState('CapsLock'));
  }

  return (
    <main className="login">
      <section className="login-intro">
        <div className="brand" aria-label="BEC Guard">
          <span className="brand-mark" aria-hidden="true">
            <IconShield width="20" height="20" />
          </span>
          <span>BEC Guard</span>
        </div>
        <h1>
          {t('login.headline')}
          <br />
          {t('login.headline2')}
        </h1>
        <p>{t('login.subtitle')}</p>
        <div className="login-rule">{t('login.rule')}</div>
        <div className="login-telemetry" aria-label={t('login.telemetry')}>
          <span className="telemetry-dot" aria-hidden="true" />
          <span>{t('login.telemetry')}</span>
        </div>
      </section>
      <section className="login-form">
        <div className="login-preferences">
          <LocaleToggle />
          <ThemeToggle />
        </div>
        <form onSubmit={(e) => void submit(e)}>
          <h2>{t('login.title')}</h2>
          <p>{t('login.prompt')}</p>
          <fieldset disabled={busy} className="login-fieldset">
            <label htmlFor="email">{t('login.email')}</label>
            <input
              id="email"
              name="email"
              type="email"
              autoComplete="username"
              required
              autoFocus
              maxLength={320}
              disabled={busy}
              aria-invalid={Boolean(error)}
              aria-describedby={error ? 'login-error' : undefined}
            />
            <label htmlFor="password">{t('login.password')}</label>
            <div className="password-input-wrap">
              <input
                id="password"
                name="password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                required
                maxLength={128}
                disabled={busy}
                aria-invalid={Boolean(error)}
                aria-describedby={error ? 'login-error' : undefined}
                onKeyDown={handlePasswordKey}
                onKeyUp={handlePasswordKey}
                onBlur={() => setCapsLockActive(false)}
              />
              <button
                type="button"
                className="password-toggle"
                onClick={() => setShowPassword((prev) => !prev)}
                disabled={busy}
                aria-label={
                  showPassword
                    ? t('login.hidePassword')
                    : t('login.showPassword')
                }
                title={
                  showPassword
                    ? t('login.hidePassword')
                    : t('login.showPassword')
                }
                tabIndex={-1}
              >
                {showPassword ? <IconEyeOff /> : <IconEye />}
              </button>
            </div>
            {capsLockActive && (
              <div className="caps-lock-pill" role="status">
                <span aria-hidden="true">⇪</span> {t('login.capsLock')}
              </div>
            )}
          </fieldset>
          <div className="login-feedback-area" aria-live="polite">
            {error && (
              <div id="login-error" role="alert" className="login-error-banner">
                <span className="error-dot" aria-hidden="true" />
                <span>{error}</span>
              </div>
            )}
          </div>
          <button disabled={busy} type="submit" aria-busy={busy}>
            {busy ? t('login.submitting') : t('login.submit')}
          </button>
          <div className="login-support">
            <p className="login-support-prompt">{t('login.supportPrompt')}</p>
            <p className="login-support-help">
              {t('login.supportHelp')}
              <a href="mailto:soc-admin@becguard.local">
                {t('login.supportTeam')}
              </a>
              .
            </p>
          </div>
        </form>
      </section>
    </main>
  );
}
function Protected() {
  const { user, loading, error, retry } = useAuth();
  const location = useLocation();
  if (loading) return <LoadingState />;
  if (error) return <ErrorState error={error} retry={retry} />;
  return user ? (
    <Outlet />
  ) : (
    <Navigate to="/login" state={{ from: location.pathname }} replace />
  );
}
function Shell() {
  const { t } = useI18n();
  const { user, logout } = useAuth();
  const [menu, setMenu] = useState(false);

  type NavSection = { title: string; items: [string, string][] };

  const sections: NavSection[] =
    user?.role === 'EMPLOYEE'
      ? [
          {
            title: t('nav.operations'),
            items: [
              ['/emails', t('nav.emails')],
              ['/alerts', t('nav.alerts')],
            ],
          },
          {
            title: t('nav.account'),
            items: [['/account', t('nav.myAccount')]],
          },
        ]
      : [
          {
            title: t('nav.monitoring'),
            items: [
              ['/', t('nav.dashboard')],
              ['/alerts', t('nav.alerts')],
              ['/emails', t('nav.emails')],
            ],
          },
          {
            title: t('nav.context'),
            items: [
              ['/executives', t('nav.executives')],
              ['/vendors', t('nav.vendors')],
            ],
          },
          {
            title: t('nav.management'),
            items: [
              ...(user?.role === 'ADMIN' || user?.role === 'ANALYST'
                ? ([['/reports', t('nav.reports')]] as [string, string][])
                : []),
              ...(user?.role === 'ADMIN'
                ? ([
                    ['/audit', t('nav.audit')],
                    ['/users', t('nav.users')],
                  ] as [string, string][])
                : []),
              ['/account', t('nav.myAccount')],
            ],
          },
        ];

  const iconMap: Record<string, ReactNode> = {
    '/': <IconDashboard />,
    '/alerts': <IconAlerts />,
    '/emails': <IconMail />,
    '/executives': <IconExecutive />,
    '/vendors': <IconVendor />,
    '/reports': <IconReports />,
    '/audit': <IconAudit />,
    '/users': <IconUsers />,
    '/account': <IconAccount />,
  };

  return (
    <div className="app">
      {user && <LiveUpdates key={user.id} />}
      <UsageAudit />
      <Assistant />
      <a className="skip" href="#content">
        {t('nav.skip')}
      </a>
      <aside className={menu ? 'sidebar expanded' : 'sidebar'}>
        <Link className="brand" to="/">
          <span className="brand-mark" aria-hidden="true">
            <IconShield width="20" height="20" />
          </span>
          <span>BEC Guard</span>
        </Link>
        <button
          className="menu-toggle secondary"
          aria-expanded={menu}
          aria-controls="main-nav"
          onClick={() => setMenu(!menu)}
        >
          {t('nav.menu')}
        </button>
        <nav id="main-nav" aria-label={t('nav.main')}>
          {sections.map((sec) => (
            <div key={sec.title} className="nav-group">
              <span className="nav-group-title">{sec.title}</span>
              {sec.items.map(([path, title]) => (
                <NavLink
                  key={path}
                  to={path}
                  end={path === '/'}
                  onClick={() => setMenu(false)}
                >
                  <span className="nav-icon" aria-hidden="true">
                    {iconMap[path]}
                  </span>
                  <span>{title}</span>
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
        <p className="sidebar-note">
          {t('nav.sidebarNote1')}
          <br />
          {t('nav.sidebarNote2')}
        </p>
      </aside>
      <div className="workspace">
        <header className="topbar">
          <div className="topbar-title">
            <span className="live-dot" aria-hidden="true" />
            <span>{t('nav.reviewCenter')}</span>
          </div>
          <div className="topbar-user">
            <NotificationBell />
            <LocaleToggle />
            <ThemeToggle />
            <div className="user-profile-badge">
              <span className="user-avatar" aria-hidden="true">
                {user?.name ? user.name[0].toUpperCase() : 'U'}
              </span>
              <span className="identity">
                <span className="user-name">{user?.name}</span>
                <small>{label(user?.role)}</small>
              </span>
            </div>
            <button className="secondary logout-button" onClick={logout}>
              <IconLogOut aria-hidden="true" />
              <span>{t('nav.logout')}</span>
            </button>
          </div>
        </header>
        <main id="content" tabIndex={-1}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
export function AppRoutes() {
  const { user } = useAuth();
  return (
    <LocaleProvider>
      <ThemeProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route element={<Protected />}>
            <Route element={<Shell />}>
              <Route
                index
                element={
                  user?.role === 'EMPLOYEE' ? (
                    <Navigate to="/emails" replace />
                  ) : (
                    <Dashboard />
                  )
                }
              />
              <Route path="alerts" element={<Alerts />} />
              <Route path="alerts/:alertId" element={<AlertDetail />} />
              <Route path="emails" element={<Emails />} />
              <Route path="emails/:emailId" element={<EmailDetail />} />
              <Route
                path="executives"
                element={<ContextPage key="executives" kind="executives" />}
              />
              <Route
                path="vendors"
                element={<ContextPage key="vendors" kind="vendors" />}
              />
              <Route path="audit" element={<Audit />} />
              <Route path="reports" element={<Reports />} />
              <Route path="users" element={<Users />} />
              <Route path="account" element={<Account />} />
            </Route>
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </ThemeProvider>
    </LocaleProvider>
  );
}
export function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </BrowserRouter>
  );
}
