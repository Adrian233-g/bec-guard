import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { AppRoutes } from '../App';
import { AuthProvider } from '../auth';
import { tokenKey } from '../api';
import { dashboard, response, user } from './fixtures';

function setup(command: unknown, status = 200) {
  sessionStorage.setItem(tokenKey, 't');
  const fetch = vi.fn(async (url: string) => {
    if (url.endsWith('/auth/me')) return response({ ...user, role: 'ADMIN' });
    if (url.includes('/dashboard/')) return response(dashboard);
    if (url.endsWith('/notifications/unread-count'))
      return response({ count: 0 });
    if (url.endsWith('/assistant/command')) return response(command, status);
    return response([]);
  });
  vi.stubGlobal('fetch', fetch);
  render(
    <MemoryRouter initialEntries={['/']}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>,
  );
  return fetch;
}

describe('assistant', () => {
  beforeEach(() => localStorage.removeItem('bec-guard-locale'));

  it('sends a command, shows the reply and applies the theme', async () => {
    const fetch = setup({
      intent: 'SET_THEME',
      args: { theme: 'dark' },
      reply: 'Activé el modo oscuro.',
      requires_confirmation: false,
    });
    await userEvent.click(
      await screen.findByRole('button', { name: 'Abrir asistente' }),
    );
    await userEvent.type(
      screen.getByLabelText('Escribe un comando…'),
      'modo oscuro',
    );
    await userEvent.click(screen.getByRole('button', { name: 'Enviar' }));
    expect(
      await screen.findByText('Activé el modo oscuro.'),
    ).toBeInTheDocument();
    expect(document.documentElement.dataset.theme).toBe('dark');
    const call = fetch.mock.calls.find(([url]) =>
      url.endsWith('/assistant/command'),
    );
    const init = (call as unknown as [string, RequestInit] | undefined)?.[1];
    expect(JSON.parse(String(init?.body))).toMatchObject({
      message: 'modo oscuro',
      locale: 'es',
      source: 'text',
    });
  });

  it('applies a language command and switches the interface', async () => {
    setup({
      intent: 'SET_LANGUAGE',
      args: { language: 'en' },
      reply: 'Language switched to English.',
      requires_confirmation: false,
    });
    await userEvent.click(
      await screen.findByRole('button', { name: 'Abrir asistente' }),
    );
    await userEvent.type(
      screen.getByLabelText('Escribe un comando…'),
      'cambia a inglés',
    );
    await userEvent.click(screen.getByRole('button', { name: 'Enviar' }));
    expect(
      await screen.findByText('Language switched to English.'),
    ).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { name: 'BEC Guard Assistant' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Send' })).toBeInTheDocument();
  });

  it('waits for confirmation before navigating when the contract requests it', async () => {
    setup({
      intent: 'NAVIGATE',
      args: { route: '/alerts' },
      reply: 'Abriendo Alertas.',
      requires_confirmation: true,
    });
    await userEvent.click(
      await screen.findByRole('button', { name: 'Abrir asistente' }),
    );
    await userEvent.click(screen.getByRole('button', { name: 'Abre alertas' }));
    expect(
      await screen.findByRole('button', { name: 'Confirmar comando' }),
    ).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Alertas' })).toBeNull();
    await userEvent.click(
      screen.getByRole('button', { name: 'Confirmar comando' }),
    );
    expect(
      await screen.findByRole('heading', { name: 'Alertas' }),
    ).toBeInTheDocument();
  });

  it.each([
    [503, 'El asistente no está disponible.'],
    [429, 'El asistente alcanzó su límite de solicitudes.'],
  ])('shows a useful error for HTTP %i', async (status, start) => {
    setup({ detail: 'Assistant unavailable' }, status);
    await userEvent.click(
      await screen.findByRole('button', { name: 'Abrir asistente' }),
    );
    await userEvent.click(screen.getByRole('button', { name: 'Ayuda' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(start);
  });

  it('dictates a command and reads the reply when speech is supported', async () => {
    const speak = vi.fn();
    vi.stubGlobal('speechSynthesis', { speak, cancel: vi.fn() });
    vi.stubGlobal(
      'SpeechSynthesisUtterance',
      class {
        lang = '';
        constructor(public text: string) {}
      },
    );
    vi.stubGlobal(
      'webkitSpeechRecognition',
      class {
        lang = '';
        continuous = false;
        interimResults = false;
        onresult:
          ((event: { results: { transcript: string }[][] }) => void) | null =
          null;
        onerror: (() => void) | null = null;
        onend: (() => void) | null = null;
        start() {
          this.onresult?.({ results: [[{ transcript: 'ayuda' }]] });
          this.onend?.();
        }
        abort() {}
      },
    );
    const fetch = setup({
      intent: 'HELP',
      args: {},
      reply: 'Puedo ayudarte.',
      requires_confirmation: false,
    });
    await userEvent.click(
      await screen.findByRole('button', { name: 'Abrir asistente' }),
    );
    await userEvent.click(
      screen.getByRole('button', { name: 'Dictar comando' }),
    );
    expect(await screen.findByText('Puedo ayudarte.')).toBeInTheDocument();
    const call = fetch.mock.calls.find(([url]) =>
      url.endsWith('/assistant/command'),
    );
    const init = (call as unknown as [string, RequestInit] | undefined)?.[1];
    expect(JSON.parse(String(init?.body))).toMatchObject({
      message: 'ayuda',
      source: 'voice',
      locale: 'es',
    });
    expect(speak).toHaveBeenCalledWith(
      expect.objectContaining({ text: 'Puedo ayudarte.', lang: 'es-ES' }),
    );
  });
});
