import { useState } from 'react';
import type { FormEvent } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api, ApiError, message } from '../api';
import { useAuth } from '../auth';
import { AnalysisHeadline, AnalysisView, EmailContent } from '../analysis';
import {
  Badge,
  Dialog,
  ErrorState,
  LoadingState,
  PageHeader,
  date,
  label,
} from '../components';
import { useI18n } from '../i18n';
import type { AlertDetail as AlertData, EmailDetail, Verdict } from '../types';
import { useResource } from '../useResource';
export function AlertDetail() {
  const { t } = useI18n();
  const { alertId } = useParams();
  const { user } = useAuth();
  const resource = useResource<AlertData>(`/alerts/${alertId}`);
  const [notice, setNotice] = useState('');
  const alert = resource.data;
  const email = useResource<EmailDetail>(
    alert ? `/emails/${alert.analysis.email_id}` : null,
  );
  return (
    <>
      <Link className="back-link" to="/alerts">
        {t('alertDetail.back')}
      </Link>
      <PageHeader
        title={t('alertDetail.title')}
        description={t('alertDetail.description')}
      />
      {notice && (
        <p role="status" className="notice">
          {notice}
        </p>
      )}
      {resource.loading ? (
        <LoadingState />
      ) : resource.error ? (
        <ErrorState error={resource.error} retry={resource.reload} />
      ) : (
        alert && (
          <>
            <section className="alert-overview">
              <div>
                <AnalysisHeadline analysis={alert.analysis} />
                {email.data && (
                  <div className="overview-identity">
                    <h2>{email.data.subject || t('common.noSubject')}</h2>
                    <p>
                      {email.data.sender_name} &lt;{email.data.sender_email}&gt;
                    </p>
                    <small>
                      {t('alertDetail.received', {
                        date: date(email.data.received_at),
                      })}
                    </small>
                  </div>
                )}
                {user?.role !== 'EMPLOYEE' && (
                  <dl className="facts">
                    <div>
                      <dt>{t('alertDetail.employee')}</dt>
                      <dd>{alert.owner_name || t('alerts.noOwner')}</dd>
                    </div>
                    <div>
                      <dt>{t('alertDetail.mailbox')}</dt>
                      <dd>{alert.mailbox_email || t('common.notAvailable')}</dd>
                    </div>
                  </dl>
                )}
              </div>
              <div className="overview-status">
                <Badge value={alert.status} />
                {alert.verdict && <Badge value={alert.verdict} />}
                <small>
                  {t('alertDetail.created', { date: date(alert.created_at) })}
                </small>
              </div>
            </section>
            <div className="detail-grid">
              <div>
                <AnalysisView analysis={alert.analysis} />
                {email.loading ? (
                  <LoadingState />
                ) : email.error ? (
                  <ErrorState error={email.error} retry={email.reload} />
                ) : (
                  email.data && <EmailContent email={email.data} />
                )}
              </div>
              <ReviewPanel
                alert={alert}
                onUpdate={resource.reload}
                notify={setNotice}
              />
            </div>
          </>
        )
      )}
    </>
  );
}
function ReviewPanel({
  alert,
  onUpdate,
  notify,
}: {
  alert: AlertData;
  onUpdate: () => void;
  notify: (text: string) => void;
}) {
  const { t } = useI18n();
  const { user } = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [verdict, setVerdict] = useState<Verdict | null>(null);
  const own = alert.assigned_to === user?.id;
  const allowed = user?.role === 'ADMIN' || user?.role === 'ANALYST';
  const supervisor = user?.role === 'ADMIN';
  async function mutate(action: string, body?: unknown) {
    setBusy(true);
    setError('');
    try {
      await api<AlertData>(`/alerts/${alert.id}/${action}`, {
        method: 'POST',
        body: body ? JSON.stringify(body) : undefined,
      });
      setVerdict(null);
      notify(
        action === 'claim'
          ? t('alertDetail.assignedNotice')
          : action === 'release'
            ? t('alertDetail.releasedNotice')
            : t('alertDetail.savedNotice'),
      );
      onUpdate();
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) {
        setVerdict(null);
        notify(t('alertDetail.conflictNotice'));
        onUpdate();
      } else setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  function resolve(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const resolution = String(
      new FormData(e.currentTarget).get('resolution') || '',
    ).trim();
    if (resolution) void mutate('resolve', { verdict, resolution });
  }
  return (
    <aside className="panel review-panel">
      <h2>{t('alertDetail.reviewTitle')}</h2>
      {alert.status === 'CLOSED' ? (
        <>
          <Badge value={alert.verdict} />
          <dl className="facts">
            <div>
              <dt>{t('alertDetail.owner')}</dt>
              <dd>{alert.assigned_to_name || alert.assigned_to}</dd>
            </div>
            <div>
              <dt>{t('alertDetail.closedAt')}</dt>
              <dd>{date(alert.closed_at)}</dd>
            </div>
          </dl>
          <h3>{t('alertDetail.resolution')}</h3>
          <p className="resolution">{alert.resolution}</p>
          <p className="muted">{t('alertDetail.finalDecision')}</p>
        </>
      ) : (
        <>
          <p>
            {alert.status === 'OPEN'
              ? t('alertDetail.available')
              : own
                ? t('alertDetail.inReviewByYou')
                : t('alertDetail.inReviewBy', {
                    name:
                      alert.assigned_to_name ||
                      alert.assigned_to ||
                      t('common.unassigned'),
                  })}
          </p>
          {!allowed && <p className="muted">{t('alertDetail.readOnlyRole')}</p>}
          {allowed && alert.status === 'OPEN' && (
            <button disabled={busy} onClick={() => void mutate('claim')}>
              {t('alertDetail.claim')}
            </button>
          )}
          {allowed &&
            alert.status === 'UNDER_REVIEW' &&
            (own || supervisor) && (
              <div className="review-actions">
                <button
                  disabled={busy}
                  onClick={() => setVerdict('CONFIRMED_BEC')}
                >
                  {t('alertDetail.confirmBec')}
                </button>
                <button
                  className="secondary"
                  disabled={busy}
                  onClick={() => setVerdict('FALSE_POSITIVE')}
                >
                  {t('alertDetail.markFalsePositive')}
                </button>
                <button
                  className="secondary"
                  disabled={busy}
                  onClick={() => void mutate('release')}
                >
                  {t('alertDetail.release')}
                </button>
              </div>
            )}
          {allowed &&
            alert.status === 'UNDER_REVIEW' &&
            !own &&
            !supervisor && (
              <p className="muted">{t('alertDetail.onlyAssigned')}</p>
            )}
        </>
      )}
      {error && !verdict && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {busy && <p role="status">{t('common.saving')}</p>}
      {verdict && (
        <Dialog
          title={label(verdict)}
          busy={busy}
          onClose={() => setVerdict(null)}
        >
          <p>{t('alertDetail.decisionWarning')}</p>
          <form onSubmit={resolve}>
            <label htmlFor="resolution">
              {t('alertDetail.resolutionLabel')}
            </label>
            <textarea
              id="resolution"
              name="resolution"
              required
              minLength={1}
              maxLength={2000}
              rows={5}
            />
            {error && (
              <p role="alert" className="error">
                {error}
              </p>
            )}
            <div className="actions">
              <button type="submit" disabled={busy}>
                {busy ? t('common.saving') : t('alertDetail.confirmDecision')}
              </button>
              <button
                type="button"
                className="secondary"
                disabled={busy}
                onClick={() => setVerdict(null)}
              >
                {t('common.cancel')}
              </button>
            </div>
          </form>
        </Dialog>
      )}
    </aside>
  );
}
