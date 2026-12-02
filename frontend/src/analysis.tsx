import { Link } from 'react-router-dom';
import { Badge, EmptyState, date, label } from './components';
import { useI18n } from './i18n';
import { analysisErrorFor, getActiveLocale, signalLabel } from './i18n/core';
import type { TranslationKey } from './i18n/core';
import { IconExternalLink } from './icons';
import type { Analysis, EmailDetail, Signal } from './types';

export const ALERT_THRESHOLD = 50;

export function analysisError(code: string | null) {
  return analysisErrorFor(getActiveLocale(), code);
}

export function ErrorExplanation({ code }: { code: string | null }) {
  useI18n();
  const { title, detail } = analysisErrorFor(getActiveLocale(), code);
  return (
    <>
      <h2>{title}</h2>
      <p>{detail}</p>
      {code && <p className="error-code">{code}</p>}
    </>
  );
}

export function AlertThresholdNote({ analysis }: { analysis: Analysis }) {
  const { t } = useI18n();
  const score = analysis.risk_score ?? 0;
  const threshold =
    analysis.score_breakdown?.alert_threshold ?? ALERT_THRESHOLD;
  if (score >= threshold) return null;
  return (
    <p className="threshold-note">
      {t('analysis.threshold', {
        risk: label(analysis.risk_level).toLowerCase(),
        score,
        threshold,
      })}
      {analysis.risk_level === 'MEDIUM' && t('analysis.thresholdMedium')}
    </p>
  );
}

function SignalTable({ signals }: { signals: Signal[] }) {
  const { t } = useI18n();
  const locale = getActiveLocale();
  return (
    <div className="evidence-table-wrapper">
      <table className="evidence-table">
        <caption className="sr-only">
          {t('analysis.signalTableCaption')}
        </caption>
        <thead>
          <tr>
            <th scope="col">{t('analysis.code')}</th>
            <th scope="col">{t('analysis.source')}</th>
            <th scope="col">{t('analysis.evidence')}</th>
            <th scope="col">{t('analysis.contribution')}</th>
          </tr>
        </thead>
        <tbody>
          {signals.map((signal, index) => {
            const semantic = signal.source === 'SEMANTIC';
            return (
              <tr key={`${signal.code}-${index}`}>
                <td>
                  <code>{signal.code}</code>
                </td>
                <td>
                  {t(`analysis.source.${signal.source}` as TranslationKey)}
                </td>
                <td>
                  <strong>
                    {signalLabel(locale, signal.code) ??
                      (semantic
                        ? t('analysis.semanticSignal')
                        : t('analysis.signalDetected'))}
                  </strong>
                  <p>{signal.description}</p>
                </td>
                <td>
                  {semantic ? (
                    <span className="no-contribution">
                      {t('analysis.noScoreContribution')}
                    </span>
                  ) : signal.contribution == null ? (
                    <span className="no-contribution">
                      {t('analysis.notRecorded')}
                    </span>
                  ) : (
                    <span className="signal-contribution">
                      {t('analysis.points', { points: signal.contribution })}
                    </span>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function ScorePath({ analysis }: { analysis: Analysis }) {
  const { t } = useI18n();
  const breakdown = analysis.score_breakdown;
  if (!breakdown) {
    return (
      <details>
        <summary>{t('analysis.scorePath')}</summary>
        <dl className="facts">
          <div>
            <dt>{t('analysis.deterministic')}</dt>
            <dd>{analysis.deterministic_score}/100</dd>
          </div>
          <div>
            <dt>{t('analysis.semantic')}</dt>
            <dd>
              {analysis.semantic_score == null
                ? t('analysis.notAvailable')
                : `${analysis.semantic_score}/100`}
            </dd>
          </div>
          <div>
            <dt>{t('analysis.policy')}</dt>
            <dd>{analysis.policy_version}</dd>
          </div>
        </dl>
        <p className="muted">{t('analysis.historical')}</p>
      </details>
    );
  }
  const floorReason = breakdown.floor_reasons
    .map((reason) => {
      const key = `analysis.floor.${reason}`;
      const translated = t(key as TranslationKey);
      return translated === key ? reason : translated;
    })
    .join('; ');
  return (
    <details open>
      <summary>{t('analysis.scorePathSummary')}</summary>
      <p className="score-path-note">{t('analysis.scorePathNote')}</p>
      <div className="score-table-wrapper">
        <table className="score-table">
          <caption className="sr-only">
            {t('analysis.scoreTableCaption')}
          </caption>
          <tbody>
            <tr>
              <th scope="row">{t('analysis.rawTotal')}</th>
              <td>{breakdown.raw_deterministic_total}</td>
              <td>{t('analysis.ruleContext')}</td>
            </tr>
            <tr>
              <th scope="row">{t('analysis.appliedDeterministic')}</th>
              <td>{breakdown.deterministic_score}/100</td>
              <td>{t('analysis.capped')}</td>
            </tr>
            <tr>
              <th scope="row">{t('analysis.semanticScore')}</th>
              <td>
                {breakdown.semantic_score == null
                  ? t('analysis.notAvailable')
                  : `${breakdown.semantic_score}/100`}
              </td>
              <td>
                {breakdown.mode === 'FALLBACK'
                  ? t('analysis.providerUnavailable')
                  : t('analysis.structured')}
              </td>
            </tr>
            <tr>
              <th scope="row">{t('analysis.hybrid')}</th>
              <td>
                {breakdown.weighted_score == null
                  ? t('analysis.notApplicable')
                  : `${breakdown.weighted_score}/100`}
              </td>
              <td>{t('analysis.rounded')}</td>
            </tr>
            <tr>
              <th scope="row">{t('analysis.policyFloor')}</th>
              <td>{breakdown.floor_score}/100</td>
              <td>{floorReason || t('analysis.notApplied')}</td>
            </tr>
            <tr className="score-table-final">
              <th scope="row">{t('analysis.final')}</th>
              <td>{breakdown.final_score}/100</td>
              <td>
                {t('analysis.alertThreshold', {
                  threshold: breakdown.alert_threshold,
                  status: breakdown.alert_triggered
                    ? t('analysis.alertCreated')
                    : t('analysis.noAutoAlert'),
                })}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <p className="muted">
        {t('analysis.policyNotePrefix')}
        <code>{analysis.policy_version}</code>
        {t('analysis.policyNoteSuffix')}
      </p>
    </details>
  );
}

export function AnalysisView({ analysis }: { analysis: Analysis }) {
  const { t } = useI18n();
  if (analysis.status === 'ERROR')
    return (
      <section className="panel analysis-error">
        <ErrorExplanation code={analysis.error_code} />
      </section>
    );
  const ruleSignals = analysis.signals.filter(
    (signal) => signal.source === 'RULE',
  );
  const contextSignals = analysis.signals.filter(
    (signal) => signal.source === 'CONTEXT',
  );
  const semanticSignals = analysis.signals.filter(
    (signal) => signal.source === 'SEMANTIC',
  );
  return (
    <>
      {analysis.status === 'FALLBACK' && (
        <section className="panel analysis-error" role="status">
          <h2>{t('analysis.fallbackTitle')}</h2>
          <p>{t('analysis.fallbackText')}</p>
          {analysis.error_code && (
            <p className="error-code">{analysis.error_code}</p>
          )}
        </section>
      )}
      <section className="panel">
        <div className="section-heading">
          <h2>
            {analysis.status === 'COMPLETED'
              ? t('analysis.textualTitle')
              : t('analysis.deterministicResult')}
          </h2>
          <small>{date(analysis.analyzed_at)}</small>
        </div>
        <p className="evidence-disclaimer">
          {analysis.status === 'COMPLETED'
            ? t('analysis.disclaimerCompleted')
            : t('analysis.disclaimerFallback')}
        </p>
        <p className="summary">{analysis.summary}</p>
        <div className="recommendation">
          <h3>{t('analysis.recommended')}</h3>
          <p>{analysis.recommended_action}</p>
        </div>
      </section>
      <section className="panel evidence-panel">
        <h2>{t('analysis.evidenceTitle')}</h2>
        <p className="evidence-intro">{t('analysis.evidenceIntro')}</p>
        {!ruleSignals.length && !contextSignals.length && (
          <EmptyState>{t('analysis.noAdditionalSignals')}</EmptyState>
        )}
        {ruleSignals.length > 0 && (
          <div className="signal-group">
            <div className="signal-group-header">
              <h3>{t('analysis.ruleSignals')}</h3>
            </div>
            <SignalTable signals={ruleSignals} />
          </div>
        )}
        {contextSignals.length > 0 && (
          <div className="signal-group signal-group-context">
            <div className="signal-group-header">
              <h3>{t('analysis.contextSignals')}</h3>
            </div>
            <SignalTable signals={contextSignals} />
          </div>
        )}
        {analysis.status === 'COMPLETED' && semanticSignals.length > 0 && (
          <div className="signal-group signal-group-semantic">
            <div className="signal-group-header">
              <h3>{t('analysis.semanticSignals')}</h3>
            </div>
            <p className="semantic-disclaimer">
              {t('analysis.semanticDisclaimer')}
            </p>
            <SignalTable signals={semanticSignals} />
          </div>
        )}
        <ScorePath analysis={analysis} />
        <div className="uncertainty-note">
          <strong>{t('analysis.uncertaintyTitle')}</strong>
          <p>{t('analysis.uncertaintyText')}</p>
        </div>
      </section>
    </>
  );
}
export function EmailContent({ email }: { email: EmailDetail }) {
  const { t } = useI18n();
  return (
    <section className="panel">
      <div className="section-heading">
        <h2>{t('analysis.originalEmail')}</h2>
        <Link to={`/emails/${email.id}`} className="open-email-link">
          <span>{t('analysis.openEmail')}</span>
          <IconExternalLink aria-hidden="true" />
        </Link>
      </div>
      <h3 className="email-subject">
        {email.subject || t('common.noSubject')}
      </h3>
      <dl className="facts email-headers">
        <div>
          <dt>{t('common.from')}</dt>
          <dd>
            <span className="sender-name">{email.sender_name}</span>{' '}
            <span className="mono">&lt;{email.sender_email}&gt;</span>
          </dd>
        </div>
        <div>
          <dt>{t('common.replyTo')}</dt>
          <dd className="mono">{email.reply_to || t('common.dash')}</dd>
        </div>
        <div>
          <dt>{t('common.returnPath')}</dt>
          <dd className="mono">{email.return_path || t('common.dash')}</dd>
        </div>
        <div>
          <dt>{t('common.to')}</dt>
          <dd className="mono">
            {email.to_recipients.join(', ') || t('common.dash')}
          </dd>
        </div>
        <div>
          <dt>{t('common.cc')}</dt>
          <dd className="mono">
            {email.cc_recipients.join(', ') || t('common.dash')}
          </dd>
        </div>
        <div>
          <dt>{t('common.date')}</dt>
          <dd>{date(email.received_at)}</dd>
        </div>
        <div>
          <dt>{t('common.authenticationResults')}</dt>
          <dd className="mono">
            {email.authentication_results || t('common.noAuthResults')}
          </dd>
        </div>
      </dl>
      <details open>
        <summary>{t('analysis.plainText')}</summary>
        <pre className="email-body">
          {email.body_text || t('common.noContent')}
        </pre>
      </details>
    </section>
  );
}
export function AnalysisHeadline({ analysis }: { analysis: Analysis }) {
  const { t } = useI18n();
  return (
    <div className="risk-headline">
      <div className="risk-score-wrapper">
        <Badge value={analysis.risk_level} />
        <strong className="score">
          {analysis.risk_score}
          <small>/100</small>
        </strong>
      </div>
      <div className="threat-summary-meta">
        <p className="threat-bec-title">{label(analysis.bec_type)}</p>
        <div className="score-sub-metrics">
          <span className="score-sub-pill" title={t('analysis.riskTitleAttr')}>
            {t('analysis.rulesShort')}{' '}
            <strong>{analysis.deterministic_score ?? 0}</strong>
          </span>
          <span
            className="score-sub-pill"
            title={t('analysis.semanticTitleAttr')}
          >
            {t('analysis.semanticShort')}{' '}
            <strong>
              {analysis.semantic_score ?? t('analysis.notAvailable')}
            </strong>
          </span>
        </div>
      </div>
    </div>
  );
}
