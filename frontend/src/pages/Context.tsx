import { useState } from 'react';
import type { FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { api, message } from '../api';
import { useAuth } from '../auth';
import {
  Dialog,
  EmptyState,
  ErrorState,
  LoadingState,
  PageHeader,
  Pagination,
} from '../components';
import { useI18n } from '../i18n';
import type { TranslationKey } from '../i18n/core';
import type { Executive, Vendor } from '../types';
import { useResource } from '../useResource';
type Kind = 'executives' | 'vendors';
type ContextRow = Executive | Vendor;
const fields = {
  executives: [
    ['name', 'context.name', 'text', true, 200],
    ['position', 'context.position', 'text', true, 200],
    ['department', 'context.department', 'text', false, 200],
    ['email', 'context.email', 'email', true, 320],
    ['responsibilities', 'context.responsibilitiesLabel', 'text', false, 2000],
  ],
  vendors: [
    ['name', 'context.name', 'text', true, 200],
    ['domain', 'context.domain', 'text', true, 253],
    ['contact_email', 'context.contactEmail', 'email', false, 320],
    ['bank_account_reference', 'context.bankReference', 'text', false, 256],
    ['responsibilities', 'context.responsibilitiesLabel', 'text', false, 2000],
  ],
} as const;
export function ContextPage({ kind }: { kind: Kind }) {
  const { t } = useI18n();
  const { user } = useAuth();
  const write = user?.role === 'ADMIN';
  const [params, setParams] = useSearchParams();
  const offset = Math.max(0, Number(params.get('offset')) || 0);
  const includeInactive = params.get('include_inactive') !== 'false';
  const resource = useResource<ContextRow[]>(
    `/${kind}?limit=25&offset=${offset}&include_inactive=${includeInactive}`,
  );
  const [selected, setSelected] = useState<ContextRow | null | undefined>(
    undefined,
  );
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState('');
  const [error, setError] = useState('');
  const title =
    kind === 'executives'
      ? t('context.executivesTitle')
      : t('context.vendorsTitle');
  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    const body = Object.fromEntries(
      fields[kind].map(([name]) => [
        name,
        String(data.get(name) || '').trim() || null,
      ]),
    );
    const allowedActions = data.has('scope_defined')
      ? data.getAll('allowed_actions').map(String)
      : null;
    setBusy(true);
    setError('');
    try {
      await api(`/${kind}${selected ? `/${selected.id}` : ''}`, {
        method: selected ? 'PATCH' : 'POST',
        body: JSON.stringify({ ...body, allowed_actions: allowedActions }),
      });
      setSelected(undefined);
      setNotice(selected ? t('context.saved') : t('context.created'));
      resource.reload();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  async function toggle(row: ContextRow) {
    setBusy(true);
    setNotice('');
    try {
      await api(`/${kind}/${row.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_active: !row.is_active }),
      });
      setNotice(
        row.is_active ? t('context.deactivated') : t('context.activated'),
      );
      resource.reload();
    } catch (e) {
      setNotice(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <PageHeader
        title={title}
        description={
          kind === 'executives'
            ? t('context.executivesDescription')
            : t('context.vendorsDescription')
        }
      >
        {write && (
          <button
            onClick={() => {
              setError('');
              setSelected(null);
            }}
          >
            {kind === 'executives'
              ? t('context.addExecutive')
              : t('context.addVendor')}
          </button>
        )}
      </PageHeader>
      {notice && (
        <p role="status" className="notice">
          {notice}
        </p>
      )}
      <div className="filters">
        <label className="checkbox-label">
          <input
            type="checkbox"
            checked={includeInactive}
            onChange={(e) =>
              setParams({ include_inactive: String(e.target.checked) })
            }
          />
          {t('context.includeInactive')}
        </label>
        {!write && <p className="muted">{t('common.readOnly')}</p>}
      </div>
      {resource.loading ? (
        <LoadingState />
      ) : resource.error ? (
        <ErrorState error={resource.error} retry={resource.reload} />
      ) : !resource.data?.length ? (
        <EmptyState>
          {kind === 'executives'
            ? t('context.emptyExecutives')
            : t('context.emptyVendors')}
        </EmptyState>
      ) : (
        <>
          <div className="table-toolbar">
            <span className="table-count-chip">
              <strong>{resource.data.length}</strong>{' '}
              {kind === 'executives'
                ? t('context.registeredExecutives')
                : t('context.registeredVendors')}
            </span>
          </div>
          <div
            className="table-wrap"
            tabIndex={0}
            role="region"
            aria-label={t('context.tableAria')}
          >
            <table>
              <thead>
                <tr>
                  <th>{t('context.name')}</th>
                  {kind === 'executives' ? (
                    <>
                      <th>{t('context.position')}</th>
                      <th>{t('context.department')}</th>
                      <th>{t('context.legitEmail')}</th>
                    </>
                  ) : (
                    <>
                      <th>{t('context.legitDomain')}</th>
                      <th>{t('context.contact')}</th>
                    </>
                  )}
                  <th>{t('context.responsibilities')}</th>
                  <th>{t('common.status')}</th>
                  <th>{t('common.actions')}</th>
                </tr>
              </thead>
              <tbody>
                {resource.data.map((row) => (
                  <tr key={row.id}>
                    <td>
                      <strong>{row.name}</strong>
                    </td>
                    {'position' in row ? (
                      <>
                        <td>{row.position}</td>
                        <td>{row.department || t('common.dash')}</td>
                        <td>{row.email}</td>
                      </>
                    ) : (
                      <>
                        <td>{row.domain}</td>
                        <td>{row.contact_email || t('common.dash')}</td>
                      </>
                    )}
                    <td>{row.responsibilities || t('common.undefined')}</td>
                    <td>
                      <span
                        className={`badge ${row.is_active ? 'badge-low' : 'badge-closed'}`}
                      >
                        <span className="badge-dot" aria-hidden="true" />
                        {row.is_active
                          ? t('common.active')
                          : t('common.inactive')}
                      </span>
                    </td>
                    <td>
                      <div className="row-actions">
                        <button
                          className="secondary"
                          disabled={busy}
                          onClick={() => {
                            setError('');
                            setSelected(row);
                          }}
                          aria-label={`${write ? t('common.edit') : t('common.view')} ${row.name}`}
                        >
                          {write ? t('common.edit') : t('common.view')}
                        </button>
                        {write && (
                          <button
                            className="secondary"
                            disabled={busy}
                            onClick={() => void toggle(row)}
                            aria-label={`${row.is_active ? t('common.deactivate') : t('common.activate')} ${row.name}`}
                          >
                            {row.is_active
                              ? t('common.deactivate')
                              : t('common.activate')}
                          </button>
                        )}
                      </div>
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
        onChange={(n) =>
          setParams({
            offset: String(n),
            include_inactive: String(includeInactive),
          })
        }
      />
      {selected !== undefined && (
        <Dialog
          title={`${selected ? (write ? t('context.editEntity') : t('context.viewEntity')) : t('context.addEntity')} ${
            kind === 'executives' ? t('context.executive') : t('context.vendor')
          }`}
          busy={busy}
          onClose={() => setSelected(undefined)}
        >
          <form onSubmit={(e) => void save(e)}>
            <div className="form-grid-2">
              {fields[kind].map(
                ([name, titleKey, type, required, maxLength]) => (
                  <div key={name}>
                    <label htmlFor={`context-${name}`}>
                      {t(titleKey as TranslationKey)}
                      {!required && <small> {t('common.optional')}</small>}
                    </label>
                    <input
                      id={`context-${name}`}
                      name={name}
                      type={type}
                      required={required}
                      maxLength={maxLength}
                      readOnly={!write}
                      autoComplete="off"
                      defaultValue={
                        selected && name in selected
                          ? String(
                              (selected as unknown as Record<string, unknown>)[
                                name
                              ] || '',
                            )
                          : ''
                      }
                    />
                  </div>
                ),
              )}
            </div>
            <ContextScope selected={selected} write={write} />
            {kind === 'vendors' && (
              <p className="muted form-hint">{t('context.bankHint')}</p>
            )}
            {error && (
              <p role="alert" className="error">
                {error}
              </p>
            )}
            {write && (
              <div className="actions">
                <button type="submit" disabled={busy}>
                  {busy ? t('common.saving') : t('common.save')}
                </button>
                <button
                  type="button"
                  className="secondary"
                  disabled={busy}
                  onClick={() => setSelected(undefined)}
                >
                  {t('common.cancel')}
                </button>
              </div>
            )}
          </form>
        </Dialog>
      )}
    </>
  );
}

function ContextScope({
  selected,
  write,
}: {
  selected: ContextRow | null;
  write: boolean;
}) {
  const { t } = useI18n();
  const [defined, setDefined] = useState(selected?.allowed_actions != null);
  const choices = [
    ['PAYMENT_REQUEST', 'context.paymentRequests'],
    ['BANK_ACCOUNT_CHANGE', 'context.bankChanges'],
    ['SENSITIVE_DATA_REQUEST', 'context.sensitiveRequests'],
  ] as const;
  return (
    <fieldset className="context-scope">
      <legend>{t('context.scopeLegend')}</legend>
      <label className="checkbox-label">
        <input
          type="checkbox"
          name="scope_defined"
          checked={defined}
          disabled={!write}
          onChange={(event) => setDefined(event.target.checked)}
        />
        {t('context.defineCategories')}
      </label>
      <p className="muted">{t('context.scopeHint')}</p>
      {defined &&
        choices.map(([value, titleKey]) => (
          <label key={value} className="checkbox-label">
            <input
              type="checkbox"
              name="allowed_actions"
              value={value}
              disabled={!write}
              defaultChecked={
                selected?.allowed_actions?.includes(value) ?? false
              }
            />
            {t(titleKey)}
          </label>
        ))}
    </fieldset>
  );
}
