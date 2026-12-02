import { useEffect, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import { api, ApiError, message } from './api';
import { useI18n } from './i18n';
import { useTheme } from './theme';

type AssistantIntent =
  | 'SET_THEME'
  | 'SET_LANGUAGE'
  | 'NAVIGATE'
  | 'OPEN_ALERT'
  | 'HELP'
  | 'SUMMARIZE_DASHBOARD'
  | 'UNKNOWN';

interface AssistantCommand {
  intent: AssistantIntent;
  args: {
    theme?: 'light' | 'dark' | null;
    language?: 'es' | 'en' | null;
    route?: string | null;
    alert_id?: string | null;
  };
  reply: string;
  requires_confirmation: boolean;
}

interface Message {
  id: number;
  role: 'user' | 'assistant';
  text: string;
}

interface PendingCommand {
  command: AssistantCommand;
  source: 'text' | 'voice';
  locale: 'es' | 'en';
}

type SpeechAlternative = { transcript: string };
type SpeechResult = { results: ArrayLike<ArrayLike<SpeechAlternative>> };
type SpeechRecognitionLike = {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  start: () => void;
  abort: () => void;
  onresult: ((event: SpeechResult) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
};
type SpeechWindow = Window & {
  SpeechRecognition?: new () => SpeechRecognitionLike;
  webkitSpeechRecognition?: new () => SpeechRecognitionLike;
};

function speechRecognitionConstructor():
  (new () => SpeechRecognitionLike) | null {
  const candidate = window as SpeechWindow;
  return (
    candidate.SpeechRecognition ?? candidate.webkitSpeechRecognition ?? null
  );
}

export function Assistant() {
  const { t, locale, setLocale } = useI18n();
  const { setTheme } = useTheme();
  const navigate = useNavigate();
  const location = useLocation();
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState('');
  const [messages, setMessages] = useState<Message[]>([]);
  const [busy, setBusy] = useState(false);
  const [listening, setListening] = useState(false);
  const [error, setError] = useState('');
  const [pending, setPending] = useState<PendingCommand | null>(null);
  const nextId = useRef(0);
  const recognition = useRef<SpeechRecognitionLike | null>(null);
  const request = useRef<AbortController | null>(null);
  const toggle = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    return () => {
      recognition.current?.abort();
      request.current?.abort();
      window.speechSynthesis?.cancel();
    };
  }, []);

  function close() {
    recognition.current?.abort();
    recognition.current = null;
    request.current?.abort();
    request.current = null;
    setBusy(false);
    setPending(null);
    setListening(false);
    window.speechSynthesis?.cancel();
    setOpen(false);
    toggle.current?.focus();
  }

  function append(role: Message['role'], text: string) {
    const id = nextId.current;
    nextId.current += 1;
    setMessages((rows) => [...rows, { id, role, text }]);
  }

  function execute(command: AssistantCommand) {
    const { intent, args } = command;
    if (intent === 'SET_THEME' && args.theme) setTheme(args.theme);
    if (intent === 'SET_LANGUAGE' && args.language) setLocale(args.language);
    if (
      (intent === 'NAVIGATE' || intent === 'SUMMARIZE_DASHBOARD') &&
      args.route
    )
      navigate(args.route);
    if (intent === 'OPEN_ALERT' && args.alert_id)
      navigate(`/alerts/${args.alert_id}`);
  }

  function speak(text: string, language: 'es' | 'en') {
    const synth = window.speechSynthesis;
    const Utterance = window.SpeechSynthesisUtterance;
    if (!synth || !Utterance) return;
    synth.cancel();
    const utterance = new Utterance(text);
    utterance.lang = language === 'es' ? 'es-ES' : 'en-US';
    synth.speak(utterance);
  }

  async function submit(raw: string, source: 'text' | 'voice' = 'text') {
    const text = raw.trim();
    if (!text || busy || pending) return;
    setDraft('');
    setError('');
    append('user', text);
    setBusy(true);
    const controller = new AbortController();
    request.current = controller;
    try {
      const command = await api<AssistantCommand>('/assistant/command', {
        method: 'POST',
        signal: controller.signal,
        body: JSON.stringify({
          message: text,
          locale,
          screen: location.pathname,
          source,
        }),
      });
      if (controller.signal.aborted) return;
      append('assistant', command.reply);
      if (command.requires_confirmation) {
        setPending({ command, source, locale });
      } else {
        execute(command);
        if (source === 'voice')
          speak(
            command.reply,
            command.intent === 'SET_LANGUAGE' && command.args.language
              ? command.args.language
              : locale,
          );
      }
    } catch (e) {
      if (controller.signal.aborted) return;
      setError(
        e instanceof ApiError
          ? e.status === 429
            ? t('assistant.rateLimited')
            : e.status === 503
              ? t('assistant.unavailable')
              : message(e)
          : message(e),
      );
    } finally {
      if (request.current === controller) {
        request.current = null;
        setBusy(false);
      }
    }
  }

  function toggleVoice() {
    if (listening) {
      recognition.current?.abort();
      recognition.current = null;
      setListening(false);
      return;
    }
    const Recognition = speechRecognitionConstructor();
    if (!Recognition) {
      setError(t('assistant.voiceUnsupported'));
      return;
    }
    const instance = new Recognition();
    instance.lang = locale === 'es' ? 'es-ES' : 'en-US';
    instance.continuous = false;
    instance.interimResults = false;
    instance.onresult = (event) => {
      if (recognition.current !== instance) return;
      const transcript = event.results[0]?.[0]?.transcript;
      if (transcript) void submit(transcript, 'voice');
    };
    instance.onerror = () => {
      if (recognition.current !== instance) return;
      setError(t('assistant.voiceError'));
      setListening(false);
      recognition.current = null;
    };
    instance.onend = () => {
      if (recognition.current !== instance) return;
      setListening(false);
      recognition.current = null;
    };
    recognition.current = instance;
    setError('');
    setListening(true);
    try {
      instance.start();
    } catch {
      setListening(false);
      recognition.current = null;
      setError(t('assistant.voiceError'));
    }
  }

  return (
    <div className="assistant">
      <button
        ref={toggle}
        type="button"
        className="assistant-toggle"
        aria-expanded={open}
        aria-controls="assistant-panel"
        aria-label={open ? t('assistant.close') : t('assistant.open')}
        title={open ? t('assistant.close') : t('assistant.open')}
        onClick={() => (open ? close() : setOpen(true))}
      >
        <svg
          width="20"
          height="20"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <path d="M21 12a8 8 0 0 1-8 8H7l-4 3v-7a8 8 0 0 1 8-8h2a8 8 0 0 1 8 4Z" />
          <path d="M8 12h.01M12 12h.01M16 12h.01" />
        </svg>
      </button>
      {open && (
        <section
          id="assistant-panel"
          className="assistant-panel"
          role="dialog"
          aria-labelledby="assistant-title"
          onKeyDown={(event) => {
            if (event.key === 'Escape') close();
          }}
        >
          <header>
            <div>
              <h2 id="assistant-title">{t('assistant.title')}</h2>
              <p>{t('assistant.description')}</p>
            </div>
            <button
              type="button"
              className="secondary"
              aria-label={t('assistant.close')}
              onClick={close}
            >
              {t('common.close')}
            </button>
          </header>
          <div className="assistant-messages" aria-live="polite">
            {messages.length === 0 ? (
              <p className="assistant-empty">{t('assistant.empty')}</p>
            ) : (
              messages.map((item) => (
                <div
                  key={item.id}
                  className={`assistant-message assistant-message-${item.role}`}
                >
                  <span className="assistant-role">
                    {item.role === 'user'
                      ? t('assistant.you')
                      : t('assistant.bot')}
                  </span>
                  <p>{item.text}</p>
                </div>
              ))
            )}
            {busy && (
              <p role="status" className="assistant-thinking">
                {t('assistant.thinking')}
              </p>
            )}
          </div>
          {error && (
            <p role="alert" className="error assistant-error">
              {error}
            </p>
          )}
          {pending && (
            <div
              className="assistant-confirmation"
              role="group"
              aria-label={t('assistant.confirmation')}
            >
              <p>{t('assistant.confirmation')}</p>
              <button
                type="button"
                onClick={() => {
                  execute(pending.command);
                  if (pending.source === 'voice')
                    speak(
                      pending.command.reply,
                      pending.command.intent === 'SET_LANGUAGE' &&
                        pending.command.args.language
                        ? pending.command.args.language
                        : pending.locale,
                    );
                  setPending(null);
                }}
              >
                {t('assistant.confirm')}
              </button>
              <button
                type="button"
                className="secondary"
                onClick={() => setPending(null)}
              >
                {t('common.cancel')}
              </button>
            </div>
          )}
          {messages.length === 0 && !pending && (
            <div className="assistant-suggestions">
              <button
                type="button"
                className="secondary"
                onClick={() => void submit(t('assistant.suggestionTheme'))}
              >
                {t('assistant.suggestionTheme')}
              </button>
              <button
                type="button"
                className="secondary"
                onClick={() => void submit(t('assistant.suggestionAlerts'))}
              >
                {t('assistant.suggestionAlerts')}
              </button>
              <button
                type="button"
                className="secondary"
                onClick={() => void submit(t('assistant.suggestionHelp'))}
              >
                {t('assistant.suggestionHelp')}
              </button>
            </div>
          )}
          <form
            className="assistant-form"
            onSubmit={(event) => {
              event.preventDefault();
              void submit(draft);
            }}
          >
            <label className="sr-only" htmlFor="assistant-input">
              {t('assistant.placeholder')}
            </label>
            <input
              id="assistant-input"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder={t('assistant.placeholder')}
              maxLength={500}
              autoComplete="off"
              autoFocus
              disabled={busy || !!pending}
            />
            <button
              type="button"
              className="secondary assistant-voice"
              aria-label={
                listening ? t('assistant.stopListening') : t('assistant.voice')
              }
              aria-pressed={listening}
              title={
                listening ? t('assistant.stopListening') : t('assistant.voice')
              }
              onClick={toggleVoice}
              disabled={busy || !!pending}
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
                <rect x="9" y="2" width="6" height="12" rx="3" />
                <path d="M5 10a7 7 0 0 0 14 0M12 19v3" />
              </svg>
            </button>
            <button type="submit" disabled={busy || !!pending || !draft.trim()}>
              {t('assistant.send')}
            </button>
          </form>
          {listening && (
            <p role="status" className="assistant-listening">
              {t('assistant.listening')}
            </p>
          )}
          <p className="assistant-hint">{t('assistant.hint')}</p>
        </section>
      )}
    </div>
  );
}
