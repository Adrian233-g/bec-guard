import {
  createContext,
  useContext,
  useLayoutEffect,
  useMemo,
  useState,
} from 'react';
import type { ReactNode } from 'react';
import {
  DEFAULT_LOCALE,
  LOCALES,
  getActiveLocale,
  isLocale,
  setActiveLocale,
  translate,
} from './core';
import type { Locale, TranslationKey, TranslationVars } from './core';

const LOCALE_STORAGE_KEY = 'bec-guard-locale';

type LocaleContextValue = {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  toggleLocale: () => void;
  t: (key: TranslationKey, vars?: TranslationVars) => string;
};

function readInitialLocale(): Locale {
  try {
    const stored = window.localStorage.getItem(LOCALE_STORAGE_KEY);
    if (isLocale(stored)) return stored;
  } catch {
    // Fall back to the default locale when storage is unavailable.
  }
  return DEFAULT_LOCALE;
}

const fallbackContext: LocaleContextValue = {
  locale: DEFAULT_LOCALE,
  setLocale: () => {},
  toggleLocale: () => {},
  t: (key, vars) => translate(getActiveLocale(), key, vars),
};

const LocaleContext = createContext<LocaleContextValue>(fallbackContext);

export function LocaleProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>(readInitialLocale);

  setActiveLocale(locale);

  useLayoutEffect(() => {
    document.documentElement.lang = locale;
  }, [locale]);

  const value = useMemo<LocaleContextValue>(() => {
    function setLocale(next: Locale) {
      setLocaleState(next);
      setActiveLocale(next);
      try {
        window.localStorage.setItem(LOCALE_STORAGE_KEY, next);
      } catch {
        // The selected locale still applies for the current page session.
      }
    }
    function toggleLocale() {
      const current = LOCALES.indexOf(locale);
      setLocale(LOCALES[(current + 1) % LOCALES.length]);
    }
    return {
      locale,
      setLocale,
      toggleLocale,
      t: (key, vars) => translate(locale, key, vars),
    };
  }, [locale]);

  return <LocaleContext value={value}>{children}</LocaleContext>;
}

export function useI18n() {
  return useContext(LocaleContext);
}

export function LocaleToggle({ className = '' }: { className?: string }) {
  const { locale, toggleLocale, t } = useI18n();
  const target = locale === 'es' ? 'en' : 'es';
  const label =
    target === 'en' ? t('locale.switchToEnglish') : t('locale.switchToSpanish');
  const text = target === 'en' ? t('locale.english') : t('locale.spanish');

  return (
    <button
      type="button"
      className={`secondary locale-toggle ${className}`.trim()}
      onClick={toggleLocale}
      aria-label={label}
      title={label}
    >
      <svg
        width="17"
        height="17"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        <circle cx="12" cy="12" r="9" />
        <path d="M3 12h18M12 3a15 15 0 0 1 0 18M12 3a15 15 0 0 0 0 18" />
      </svg>
      <span>{text}</span>
    </button>
  );
}

export { LOCALE_STORAGE_KEY };
