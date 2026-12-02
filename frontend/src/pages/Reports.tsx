import { useState } from 'react';
import { authenticatedDownload, message } from '../api';
import { useAuth } from '../auth';
import { ErrorState, PageHeader } from '../components';
import { useI18n } from '../i18n';
export function Reports() {
  const { t } = useI18n();
  const { user } = useAuth();
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');
  const [busy, setBusy] = useState<'pdf' | 'xlsx' | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const invalid = !!from && !!to && from > to;
  if (user?.role === 'EMPLOYEE')
    return <ErrorState error={t('reports.forbidden')} />;
  async function download(format: 'pdf' | 'xlsx') {
    if (invalid) return;
    setBusy(format);
    setError('');
    setNotice('');
    const params = new URLSearchParams();
    if (from) params.set('from_date', from);
    if (to) params.set('to_date', to);
    try {
      await authenticatedDownload(
        `/reports/operational.${format}${params.size ? '?' + params : ''}`,
      );
      setNotice(t('reports.downloaded'));
    } catch (error) {
      setError(message(error));
    } finally {
      setBusy(null);
    }
  }
  return (
    <>
      <PageHeader
        title={t('reports.title')}
        description={t('reports.description')}
      />
      <section className="panel reports-panel">
        <h2>{t('reports.periodTitle')}</h2>
        <p>{t('reports.periodText')}</p>
        <div className="report-scope" role="note">
          <strong>{t('reports.howToTitle')}</strong>
          <ul>
            <li>{t('reports.howTo1')}</li>
            <li>{t('reports.howTo2')}</li>
            <li>{t('reports.howTo3')}</li>
            <li>{t('reports.howTo4')}</li>
          </ul>
        </div>
        <div className="filters report-dates">
          <label htmlFor="report-from">
            {t('reports.from')}
            <input
              id="report-from"
              type="date"
              value={from}
              onChange={(e) => setFrom(e.target.value)}
              disabled={!!busy}
            />
          </label>
          <label htmlFor="report-to">
            {t('reports.to')}
            <input
              id="report-to"
              type="date"
              value={to}
              onChange={(e) => setTo(e.target.value)}
              disabled={!!busy}
            />
          </label>
        </div>
        <p className="muted">{t('reports.note')}</p>
        {invalid && (
          <p role="alert" className="error">
            {t('reports.invalid')}
          </p>
        )}
        <div className="actions">
          <button
            disabled={!!busy || invalid}
            onClick={() => void download('pdf')}
          >
            {busy === 'pdf'
              ? t('reports.generatingPdf')
              : t('reports.downloadPdf')}
          </button>
          <button
            className="secondary"
            disabled={!!busy || invalid}
            onClick={() => void download('xlsx')}
          >
            {busy === 'xlsx'
              ? t('reports.generatingExcel')
              : t('reports.downloadExcel')}
          </button>
        </div>
        {error && (
          <p role="alert" className="error report-feedback">
            {error}
          </p>
        )}
        {(busy || notice) && (
          <p role="status" className="report-feedback">
            {busy ? t('reports.preparing') : notice}
          </p>
        )}
      </section>
    </>
  );
}
