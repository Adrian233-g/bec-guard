import { en } from './en';
import { es } from './es';

export type Locale = 'es' | 'en';
export type TranslationKey = keyof typeof es;
export type TranslationVars = Record<string, string | number>;

const dictionaries: Record<Locale, Record<TranslationKey, string>> = {
  es,
  en,
};

export const DEFAULT_LOCALE: Locale = 'es';
export const LOCALES: Locale[] = ['es', 'en'];
export const LOCALE_TAGS: Record<Locale, string> = {
  es: 'es-PE',
  en: 'en-US',
};

let activeLocale: Locale = DEFAULT_LOCALE;

export function isLocale(value: unknown): value is Locale {
  return value === 'es' || value === 'en';
}

export function getActiveLocale(): Locale {
  return activeLocale;
}

export function setActiveLocale(locale: Locale): void {
  activeLocale = locale;
}

export function translate(
  locale: Locale,
  key: TranslationKey,
  vars?: TranslationVars,
): string {
  const template =
    dictionaries[locale][key] ??
    dictionaries[DEFAULT_LOCALE][key] ??
    String(key);
  if (!vars) return template;
  return template.replace(/\{(\w+)\}/g, (match, name) =>
    name in vars ? String(vars[name]) : match,
  );
}

function hasKey(locale: Locale, key: string): key is TranslationKey {
  return Object.prototype.hasOwnProperty.call(dictionaries[locale], key);
}

export function labelFor(
  locale: Locale,
  value: string | null | undefined,
): string {
  if (!value) return translate(locale, 'common.dash');
  const key = `labels.${value}`;
  return hasKey(locale, key) ? translate(locale, key) : value;
}

export function dateFor(
  locale: Locale,
  value: string | null | undefined,
): string {
  if (!value) return translate(locale, 'common.dash');
  return new Date(value).toLocaleString(LOCALE_TAGS[locale], {
    dateStyle: 'medium',
    timeStyle: 'short',
  });
}

export function shortDateFor(locale: Locale, isoDate: string): string {
  return new Date(`${isoDate}T12:00:00Z`).toLocaleDateString(
    LOCALE_TAGS[locale],
    { month: 'short', day: 'numeric', timeZone: 'UTC' },
  );
}

export const SIGNAL_CODES = [
  'EXECUTIVE_IDENTITY_MISMATCH',
  'EXECUTIVE_DOMAIN_LOOKALIKE',
  'VENDOR_IDENTITY_MISMATCH',
  'VENDOR_DOMAIN_LOOKALIKE',
  'REPLY_TO_MISMATCH',
  'RETURN_PATH_MISMATCH',
  'SPF_FAIL',
  'DKIM_FAIL',
  'DMARC_FAIL',
  'PAYMENT_REQUEST',
  'BANK_ACCOUNT_CHANGE',
  'SENSITIVE_DATA_REQUEST',
  'URGENCY',
  'AUTHORITY_PRESSURE',
  'SECRECY_REQUEST',
  'REQUEST_OUTSIDE_ROLE',
  'IMPERSONATION_REQUEST',
  'IMPERSONATION_SENSITIVE_REQUEST',
] as const;

export function signalLabel(locale: Locale, code: string): string | null {
  const key = `signals.${code}`;
  return hasKey(locale, key) ? translate(locale, key) : null;
}

export const ANALYSIS_ERROR_CODES = [
  'LLM_NOT_CONFIGURED',
  'LLM_TIMEOUT',
  'LLM_RATE_LIMITED',
  'LLM_PROVIDER_ERROR',
  'LLM_INVALID_OUTPUT',
] as const;

export function analysisErrorFor(
  locale: Locale,
  code: string | null,
): { title: string; detail: string } {
  const prefix = `analysis.error.${code ?? ''}`;
  const titleKey = `${prefix}.title`;
  const detailKey = `${prefix}.detail`;
  if (hasKey(locale, titleKey) && hasKey(locale, detailKey))
    return {
      title: translate(locale, titleKey),
      detail: translate(locale, detailKey),
    };
  return {
    title: translate(locale, 'analysis.error.fallback.title'),
    detail: translate(locale, 'analysis.error.fallback.detail'),
  };
}

export const AUDIT_ACTIONS = [
  'ADMIN_BOOTSTRAPPED',
  'USER_CREATED',
  'USER_UPDATED',
  'USER_PASSWORD_CHANGED',
  'LOGIN_SUCCEEDED',
  'LOGIN_FAILED',
  'LOGIN_INACTIVE',
  'LOGOUT',
  'PAGE_VIEW',
  'RBAC_DENIED',
  'EMAIL_INGESTED',
  'EMAIL_ANALYZED',
  'EMAIL_ANALYSIS_FAILED',
  'BEC_ALERT_CREATED',
  'BEC_ALERT_CLAIMED',
  'BEC_ALERT_RELEASED',
  'BEC_ALERT_CONFIRMED',
  'BEC_ALERT_FALSE_POSITIVE',
  'EXECUTIVE_CREATED',
  'EXECUTIVE_UPDATED',
  'EXECUTIVE_DEACTIVATED',
  'EXECUTIVE_REACTIVATED',
  'VENDOR_CREATED',
  'VENDOR_UPDATED',
  'VENDOR_DEACTIVATED',
  'VENDOR_REACTIVATED',
  'MAILBOX_CREATED',
  'MAILBOX_UPDATED',
  'MAILBOX_DISCONNECTED',
  'ASSISTANT_COMMAND',
] as const;

export const AUDIT_RESOURCES = [
  'user',
  'email',
  'email_analysis',
  'bec_alert',
  'executive',
  'vendor',
  'mailbox',
  'assistant',
  'page',
] as const;

export function auditActionLabel(locale: Locale, value: string): string {
  const key = `audit.actions.${value}`;
  return hasKey(locale, key)
    ? translate(locale, key)
    : value.replace(/_/g, ' ');
}

export function auditResourceLabel(locale: Locale, value: string): string {
  const key = `audit.resources.${value}`;
  return hasKey(locale, key)
    ? translate(locale, key)
    : value.replace(/_/g, ' ');
}
