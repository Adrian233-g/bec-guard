import { useState } from 'react';
import type { FormEvent } from 'react';
import { api, ApiError, message } from '../api';
import { Badge, ErrorState, LoadingState, PageHeader } from '../components';
import { useI18n } from '../i18n';
import type { Mailbox } from '../types';
import { useResource } from '../useResource';

export function Account() {
  const { t } = useI18n();
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');

  const [mailboxBusy, setMailboxBusy] = useState(false);
  const [mailboxNotice, setMailboxNotice] = useState('');
  const [mailboxError, setMailboxError] = useState('');

  const mailboxResource = useResource<Mailbox[]>('/mailboxes');
  const mailbox = mailboxResource.data?.[0];

  async function submitPassword(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = new FormData(form);
    if (data.get('new') !== data.get('confirm')) {
      setError(t('account.passwordMismatch'));
      return;
    }
    setBusy(true);
    setError('');
    setNotice('');
    try {
      await api('/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({
          current_password: data.get('current'),
          new_password: data.get('new'),
        }),
      });
      form.reset();
      setNotice(t('account.passwordUpdated'));
    } catch (e) {
      setError(
        e instanceof ApiError && e.status === 400
          ? t('account.passwordInvalid')
          : message(e),
      );
    } finally {
      setBusy(false);
    }
  }

  async function submitMailbox(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const form = e.currentTarget;
    const data = new FormData(form);
    const email = String(data.get('email_address') || '').trim();
    if (!email) return;

    setMailboxBusy(true);
    setMailboxError('');
    setMailboxNotice('');
    try {
      await api<Mailbox>('/mailboxes', {
        method: 'POST',
        body: JSON.stringify({ email_address: email, provider: 'gmail' }),
      });
      form.reset();
      setMailboxNotice(t('account.mailboxRegistered'));
      mailboxResource.reload();
    } catch (e) {
      setMailboxError(
        e instanceof ApiError && e.status === 409
          ? t('account.mailboxConflict')
          : message(e),
      );
    } finally {
      setMailboxBusy(false);
    }
  }

  async function connectMailbox(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!mailbox) return;
    const form = e.currentTarget;
    const appPassword = String(new FormData(form).get('app_password') || '');
    if (!appPassword) return;
    setMailboxBusy(true);
    setMailboxError('');
    setMailboxNotice('');
    try {
      await api(`/mailboxes/${mailbox.id}/connect`, {
        method: 'POST',
        body: JSON.stringify({ app_password: appPassword }),
      });
      setMailboxNotice(t('account.gmailConnected'));
      mailboxResource.reload();
    } catch (e) {
      setMailboxError(
        e instanceof ApiError && e.status === 400
          ? t('account.gmailRejected')
          : t('account.connectionFailed'),
      );
      mailboxResource.reload();
    } finally {
      form.reset();
      setMailboxBusy(false);
    }
  }

  async function disconnectMailbox() {
    if (!mailbox) return;
    setMailboxBusy(true);
    setMailboxError('');
    setMailboxNotice('');
    try {
      await api(`/mailboxes/${mailbox.id}/disconnect`, { method: 'POST' });
      setMailboxNotice(t('account.gmailDisconnected'));
      mailboxResource.reload();
    } catch {
      setMailboxError(t('account.disconnectFailed'));
      mailboxResource.reload();
    } finally {
      setMailboxBusy(false);
    }
  }

  return (
    <>
      <PageHeader
        title={t('account.title')}
        description={t('account.description')}
      />
      {notice && (
        <p role="status" className="notice">
          {notice}
        </p>
      )}
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}

      <section className="panel" aria-labelledby="mailbox-heading">
        <h2 id="mailbox-heading">{t('account.mailboxTitle')}</h2>
        <p className="muted">{t('account.mailboxHint')}</p>

        {mailboxNotice && (
          <p role="status" className="notice">
            {mailboxNotice}
          </p>
        )}
        {mailboxError && (
          <p role="alert" className="error">
            {mailboxError}
          </p>
        )}

        {mailboxResource.loading ? (
          <LoadingState />
        ) : mailboxResource.error ? (
          <ErrorState
            error={mailboxResource.error}
            retry={mailboxResource.reload}
          />
        ) : mailbox ? (
          <div className="mailbox-card">
            <dl className="facts">
              <div>
                <dt>{t('account.address')}</dt>
                <dd>
                  <strong>{mailbox.email_address}</strong>
                </dd>
              </div>
              <div>
                <dt>{t('account.provider')}</dt>
                <dd>{mailbox.provider.toUpperCase()}</dd>
              </div>
              <div>
                <dt>{t('account.registryStatus')}</dt>
                <dd>
                  <Badge value={mailbox.status} />
                </dd>
              </div>
            </dl>
            {mailbox.status === 'ACTIVE' ? (
              <button
                disabled={mailboxBusy}
                onClick={() => void disconnectMailbox()}
              >
                {t('account.disconnect')}
              </button>
            ) : mailbox.needs_reconciliation ? (
              <p role="status" className="threshold-note">
                {t('account.reconciliation')}
              </p>
            ) : (
              <form onSubmit={(e) => void connectMailbox(e)}>
                <label htmlFor="app-password">
                  {t('account.appPasswordLabel')}
                </label>
                <input
                  id="app-password"
                  name="app_password"
                  type="password"
                  autoComplete="off"
                  required
                  maxLength={128}
                />
                <p className="muted">{t('account.appPasswordHint')}</p>
                <button disabled={mailboxBusy}>
                  {mailboxBusy ? t('account.connecting') : t('account.connect')}
                </button>
              </form>
            )}
          </div>
        ) : (
          <form onSubmit={(e) => void submitMailbox(e)}>
            <label htmlFor="mailbox-email">{t('account.emailLabel')}</label>
            <input
              id="mailbox-email"
              name="email_address"
              type="email"
              placeholder={t('account.emailPlaceholder')}
              required
              maxLength={320}
            />
            <button disabled={mailboxBusy}>
              {t('account.registerAddress')}
            </button>
          </form>
        )}
      </section>

      <section
        className="panel"
        aria-labelledby="password-heading"
        style={{ marginTop: '2rem' }}
      >
        <h2 id="password-heading">{t('account.securityTitle')}</h2>
        <form onSubmit={(e) => void submitPassword(e)}>
          <div className="form-group">
            <label htmlFor="current-password">
              {t('account.currentPassword')}
            </label>
            <input
              id="current-password"
              name="current"
              type="password"
              autoComplete="current-password"
              required
              maxLength={128}
            />
          </div>
          <div className="form-grid-2">
            <div>
              <label htmlFor="new-password">{t('account.newPassword')}</label>
              <input
                id="new-password"
                name="new"
                type="password"
                autoComplete="new-password"
                required
                minLength={12}
                maxLength={128}
              />
            </div>
            <div>
              <label htmlFor="confirm-password">
                {t('account.confirmPassword')}
              </label>
              <input
                id="confirm-password"
                name="confirm"
                type="password"
                autoComplete="new-password"
                required
                minLength={12}
                maxLength={128}
              />
            </div>
          </div>
          <div style={{ marginTop: '18px' }}>
            <button disabled={busy}>{t('account.changePassword')}</button>
          </div>
        </form>
      </section>
    </>
  );
}
