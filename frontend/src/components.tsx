import { useEffect, useRef } from 'react';
import type { ReactNode } from 'react';
import { useI18n } from './i18n';
import { dateFor, getActiveLocale, labelFor } from './i18n/core';
import type { Risk } from './types';

export const label = (value: string | null | undefined) =>
  labelFor(getActiveLocale(), value);

export const date = (value: string | null | undefined) =>
  dateFor(getActiveLocale(), value);

export function Badge({ value }: { value: string | null | undefined }) {
  useI18n();
  return value ? (
    <span className={`badge badge-${value.toLowerCase()}`}>
      <span className="badge-dot" aria-hidden="true" />
      {label(value)}
    </span>
  ) : (
    <span>{label(null)}</span>
  );
}
export function RiskBadge({ risk }: { risk: Risk | null }) {
  return <Badge value={risk} />;
}
export function PageHeader({
  title,
  description,
  children,
}: {
  title: string;
  description?: string;
  children?: ReactNode;
}) {
  return (
    <div className="page-header">
      <div>
        <h1>{title}</h1>
        {description && <p>{description}</p>}
      </div>
      {children}
    </div>
  );
}
export function LoadingState() {
  const { t } = useI18n();
  return (
    <p className="state" role="status">
      {t('common.loading')}
    </p>
  );
}
export function ErrorState({
  error,
  retry,
}: {
  error: string;
  retry?: () => void;
}) {
  const { t } = useI18n();
  return (
    <div className="state error" role="alert">
      <p>{error}</p>
      {retry && (
        <button className="secondary" onClick={retry}>
          {t('common.retry')}
        </button>
      )}
    </div>
  );
}
export function EmptyState({ children }: { children: ReactNode }) {
  return <div className="state empty">{children}</div>;
}
export function Pagination({
  offset,
  count,
  onChange,
}: {
  offset: number;
  count: number;
  onChange: (offset: number) => void;
}) {
  const { t } = useI18n();
  return (
    <nav className="pagination" aria-label={t('common.pagination')}>
      <span>
        {count ? `${offset + 1}–${offset + count}` : t('common.noResults')}
      </span>
      <button
        className="secondary"
        disabled={!offset}
        onClick={() => onChange(Math.max(0, offset - 25))}
      >
        {t('common.previous')}
      </button>
      <button
        className="secondary"
        disabled={count < 25}
        onClick={() => onChange(offset + 25)}
      >
        {t('common.next')}
      </button>
    </nav>
  );
}
export function Dialog({
  title,
  children,
  onClose,
  busy = false,
}: {
  title: string;
  children: ReactNode;
  onClose: () => void;
  busy?: boolean;
}) {
  const { t } = useI18n();
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    const previous = document.activeElement as HTMLElement | null;
    dialog?.showModal();
    return () => {
      dialog?.close();
      previous?.focus();
    };
  }, []);
  return (
    <dialog
      ref={ref}
      aria-labelledby="dialog-title"
      onKeyDown={(event) => {
        if (event.key !== 'Tab') return;
        const controls = [
          ...event.currentTarget.querySelectorAll<HTMLElement>(
            'button:not(:disabled), input:not(:disabled), textarea:not(:disabled), select:not(:disabled), a[href], [tabindex="0"]',
          ),
        ].filter((element) => element.tabIndex >= 0 && !element.hidden);
        const first = controls[0];
        const last = controls[controls.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last?.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first?.focus();
        }
      }}
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) onClose();
      }}
    >
      <div className="dialog-header">
        <h2 id="dialog-title">{title}</h2>
        <button
          className="secondary"
          aria-label={t('common.closeDialog')}
          disabled={busy}
          onClick={onClose}
        >
          {t('common.close')}
        </button>
      </div>
      {children}
    </dialog>
  );
}
