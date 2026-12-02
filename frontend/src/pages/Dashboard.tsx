import { Link } from 'react-router-dom';
import {
  Badge,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  date,
  label,
} from '../components';
import { useI18n } from '../i18n';
import { getActiveLocale, shortDateFor } from '../i18n/core';
import { IconArrowRight } from '../icons';
import type { AlertSummary, Dashboard as DashboardData } from '../types';
import { ALERT_THRESHOLD } from '../analysis';
import { useResource } from '../useResource';
export function Dashboard() {
  const { t } = useI18n();
  const resource = useResource<DashboardData>('/dashboard/summary');
  return (
    <>
      <PageHeader
        title={t('dashboard.title')}
        description={t('dashboard.description')}
      />
      {resource.loading ? (
        <LoadingState />
      ) : resource.error ? (
        <ErrorState error={resource.error} retry={resource.reload} />
      ) : (
        resource.data && <DashboardContent data={resource.data} />
      )}
    </>
  );
}
function DashboardContent({ data }: { data: DashboardData }) {
  const { t } = useI18n();
  const locale = getActiveLocale();
  const recent = useResource<AlertSummary[]>('/alerts?limit=5');
  const totalAlerts =
    data.alerts.open + data.alerts.under_review + data.alerts.closed;
  const risks = Object.entries(data.risk_distribution);
  const maxRisk = Math.max(1, ...risks.map(([, n]) => n));
  const maxTypes = Math.max(
    1,
    ...data.bec_type_distribution.map((t) => t.count),
  );
  const maxDays = Math.max(1, ...data.alerts_last_7_days.map((t) => t.count));
  return (
    <>
      <section className="workload">
        <div className="workload-summary">
          <div className="workload-badge">
            <span className="workload-badge-dot" aria-hidden="true" />
            <span>{t('dashboard.triage')}</span>
          </div>
          <span>{t('dashboard.pendingAlerts')}</span>
          <strong>{data.alerts.open + data.alerts.under_review}</strong>
          <Link to="/alerts">
            <span>{t('dashboard.viewQueue')}</span>
            <IconArrowRight aria-hidden="true" />
          </Link>
        </div>
        <div className="workload-breakdown">
          <p>{t('dashboard.statusOf', { count: totalAlerts })}</p>
          <div
            className="status-track"
            role="img"
            aria-label={t('dashboard.statusAria', {
              open: data.alerts.open,
              review: data.alerts.under_review,
              closed: data.alerts.closed,
            })}
          >
            {totalAlerts > 0 && (
              <>
                <span
                  className="status-open"
                  style={{
                    width: `${(data.alerts.open / totalAlerts) * 100}%`,
                  }}
                />
                <span
                  className="status-review"
                  style={{
                    width: `${(data.alerts.under_review / totalAlerts) * 100}%`,
                  }}
                />
                <span
                  className="status-closed"
                  style={{
                    width: `${(data.alerts.closed / totalAlerts) * 100}%`,
                  }}
                />
              </>
            )}
          </div>
          <dl>
            <div>
              <dt>{t('dashboard.open')}</dt>
              <dd>{data.alerts.open}</dd>
            </div>
            <div>
              <dt>{t('dashboard.underReview')}</dt>
              <dd>{data.alerts.under_review}</dd>
            </div>
            <div>
              <dt>{t('dashboard.closed')}</dt>
              <dd>{data.alerts.closed}</dd>
            </div>
          </dl>
        </div>
      </section>
      <section
        className="dashboard-section"
        aria-labelledby="email-summary-title"
      >
        <div className="dashboard-section-heading">
          <h2 id="email-summary-title">{t('dashboard.emailsAnalyses')}</h2>
          <p>{t('dashboard.activity')}</p>
        </div>
        <dl className="metric-strip email-metrics">
          <div>
            <dt>{t('dashboard.emailsReceived')}</dt>
            <dd>{data.emails_total}</dd>
          </div>
          <div>
            <dt>{t('dashboard.completed')}</dt>
            <dd>{data.analyses_completed}</dd>
          </div>
          <div>
            <dt>{t('dashboard.fallback')}</dt>
            <dd>{data.analyses_fallback}</dd>
          </div>
          <div>
            <dt>{t('dashboard.errors')}</dt>
            <dd className={data.analyses_error ? 'error' : ''}>
              {data.analyses_error}
            </dd>
          </div>
        </dl>
      </section>
      <div className="dashboard-grid">
        <section className="panel">
          <h2>{t('dashboard.riskTitle')}</h2>
          <p className="muted">
            {t('dashboard.riskDescription', { threshold: ALERT_THRESHOLD })}
          </p>
          <ul className="bar-list">
            {risks.map(([risk, count]) => (
              <li key={risk}>
                <div>
                  <Badge value={risk} />
                  <strong>{count}</strong>
                </div>
                <div className="bar-track">
                  <span
                    className={`bar-${risk.toLowerCase()}`}
                    style={{ width: `${(count / maxRisk) * 100}%` }}
                  />
                </div>
              </li>
            ))}
          </ul>
        </section>
        <section className="panel">
          <h2>{t('dashboard.patternsTitle')}</h2>
          <p className="muted">{t('dashboard.patternsDescription')}</p>
          {!data.bec_type_distribution.length ? (
            <EmptyState>{t('dashboard.noTypes')}</EmptyState>
          ) : (
            <ul className="bar-list">
              {data.bec_type_distribution.map((t) => (
                <li key={t.bec_type}>
                  <div>
                    <span>{label(t.bec_type)}</span>
                    <strong>{t.count}</strong>
                  </div>
                  <div className="bar-track">
                    <span style={{ width: `${(t.count / maxTypes) * 100}%` }} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
        <section className="panel activity-panel">
          <h2>{t('dashboard.dailyTitle')}</h2>
          <p className="muted">{t('dashboard.dailyDescription')}</p>
          <div className="activity">
            {data.alerts_last_7_days.map((d) => (
              <div key={d.date}>
                <strong>{d.count}</strong>
                <div className="activity-track">
                  <span style={{ height: `${(d.count / maxDays) * 100}%` }} />
                </div>
                <span>{shortDateFor(locale, d.date)}</span>
              </div>
            ))}
          </div>
        </section>
      </div>
      <section
        className="dashboard-section"
        aria-labelledby="alert-results-title"
      >
        <div className="dashboard-section-heading">
          <h2 id="alert-results-title">{t('dashboard.verdictTitle')}</h2>
          <p>{t('dashboard.verdictDescription')}</p>
        </div>
        <dl className="metric-strip verdict-metrics">
          <div>
            <dt>{t('dashboard.confirmed')}</dt>
            <dd>{data.verdicts.confirmed_bec}</dd>
          </div>
          <div>
            <dt>{t('dashboard.falsePositive')}</dt>
            <dd>{data.verdicts.false_positive}</dd>
          </div>
        </dl>
      </section>
      <section className="panel">
        <div className="section-heading">
          <h2>{t('dashboard.recentTitle')}</h2>
          <Link to="/alerts">{t('dashboard.viewAll')}</Link>
        </div>
        {recent.loading ? (
          <LoadingState />
        ) : recent.error ? (
          <ErrorState error={recent.error} retry={recent.reload} />
        ) : !recent.data?.length ? (
          <EmptyState>{t('dashboard.noAlerts')}</EmptyState>
        ) : (
          <ul className="recent-alerts">
            {recent.data.map((a) => (
              <li key={a.id}>
                <Badge value={a.risk_level} />
                <div>
                  <Link to={`/alerts/${a.id}`}>
                    {a.subject || t('common.noSubject')}
                  </Link>
                  <small>{a.sender_name || a.sender_email}</small>
                </div>
                <Badge value={a.status} />
                <small>{date(a.created_at)}</small>
              </li>
            ))}
          </ul>
        )}
      </section>
    </>
  );
}
