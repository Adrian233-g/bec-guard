import { useState } from 'react';
import type { FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { useAuth } from '../auth';
import {
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  Pagination,
  date,
  label,
} from '../components';
import { useI18n } from '../i18n';
import {
  AUDIT_ACTIONS,
  AUDIT_RESOURCES,
  auditActionLabel,
  auditResourceLabel,
  getActiveLocale,
} from '../i18n/core';
import type { AuditEvent } from '../types';
import { useResource } from '../useResource';

export function Audit() {
  const { t } = useI18n();
  const { user } = useAuth();
  const [params] = useSearchParams();
  return user?.role === 'ADMIN' ? (
    <AuditList
      key={JSON.stringify([params.get('action'), params.get('resource_type')])}
    />
  ) : (
    <ErrorState error={t('audit.forbidden')} />
  );
}
function AuditList() {
  const { t } = useI18n();
  const locale = getActiveLocale();
  const [params, setParams] = useSearchParams();
  const [action, setAction] = useState(params.get('action') || '');
  const [resourceType, setResourceType] = useState(
    params.get('resource_type') || '',
  );
  const offset = Math.max(0, Number(params.get('offset')) || 0);
  const query = new URLSearchParams(params);
  query.set('limit', '25');
  query.set('offset', String(offset));
  const resource = useResource<AuditEvent[]>(`/audit?${query}`);
  function filter(e: FormEvent) {
    e.preventDefault();
    const next = new URLSearchParams();
    if (action.trim()) next.set('action', action.trim());
    if (resourceType.trim()) next.set('resource_type', resourceType.trim());
    setParams(next);
  }
  return (
    <>
      <PageHeader
        title={t('audit.title')}
        description={t('audit.description')}
      />
      <form className="filters audit-filters" onSubmit={filter}>
        <label>
          {t('audit.action')}
          <select value={action} onChange={(e) => setAction(e.target.value)}>
            <option value="">{t('audit.allActions')}</option>
            {action &&
              !(AUDIT_ACTIONS as readonly string[]).includes(action) && (
                <option value={action}>
                  {auditActionLabel(locale, action)}
                </option>
              )}
            {AUDIT_ACTIONS.map((value) => (
              <option key={value} value={value}>
                {auditActionLabel(locale, value)}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t('audit.resource')}
          <select
            value={resourceType}
            onChange={(e) => setResourceType(e.target.value)}
          >
            <option value="">{t('audit.allResources')}</option>
            {resourceType &&
              !(AUDIT_RESOURCES as readonly string[]).includes(
                resourceType,
              ) && (
                <option value={resourceType}>
                  {auditResourceLabel(locale, resourceType)}
                </option>
              )}
            {AUDIT_RESOURCES.map((value) => (
              <option key={value} value={value}>
                {auditResourceLabel(locale, value)}
              </option>
            ))}
          </select>
        </label>
        <button type="submit">{t('audit.apply')}</button>
        <button
          type="button"
          className="secondary"
          onClick={() => {
            setAction('');
            setResourceType('');
            setParams(new URLSearchParams());
          }}
          disabled={
            !action &&
            !resourceType &&
            !params.get('action') &&
            !params.get('resource_type')
          }
        >
          {t('audit.clear')}
        </button>
      </form>
      {resource.loading ? (
        <LoadingState />
      ) : resource.error ? (
        <ErrorState error={resource.error} retry={resource.reload} />
      ) : !resource.data?.length ? (
        <EmptyState>{t('audit.empty')}</EmptyState>
      ) : (
        <>
          <div className="table-toolbar">
            <span className="table-count-chip">
              {t('audit.eventsOnPage', { count: resource.data.length })}
            </span>
          </div>
          <div
            className="table-wrap"
            tabIndex={0}
            role="region"
            aria-label={t('audit.tableAria')}
          >
            <table>
              <thead>
                <tr>
                  <th>{t('common.date')}</th>
                  <th>{t('audit.action')}</th>
                  <th>{t('audit.actor')}</th>
                  <th>{t('common.role')}</th>
                  <th>{t('audit.resource')}</th>
                  <th>{t('common.ip')}</th>
                </tr>
              </thead>
              <tbody>
                {resource.data.map((e) => (
                  <tr key={e.id}>
                    <td>{date(e.created_at)}</td>
                    <td>
                      <strong>{auditActionLabel(locale, e.action)}</strong>
                      {e.details && Object.keys(e.details).length > 0 && (
                        <details>
                          <summary>{t('common.details')}</summary>
                          <dl className="facts">
                            {Object.entries(e.details).map(([key, value]) => (
                              <div key={key}>
                                <dt>{key}</dt>
                                <dd>{value}</dd>
                              </div>
                            ))}
                          </dl>
                        </details>
                      )}
                    </td>
                    <td>
                      {e.actor_name || e.actor_user_id || t('audit.noActor')}
                    </td>
                    <td>{label(e.actor_role)}</td>
                    <td>
                      {e.resource_type
                        ? auditResourceLabel(locale, e.resource_type)
                        : t('common.dash')}
                      <small className="mono">{e.resource_id}</small>
                    </td>
                    <td>
                      <span className="mono">
                        {e.ip_address || t('common.dash')}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      <Pagination
        offset={offset}
        count={resource.data?.length || 0}
        onChange={(n) => {
          const next = new URLSearchParams(params);
          next.set('offset', String(n));
          setParams(next);
        }}
      />
    </>
  );
}
