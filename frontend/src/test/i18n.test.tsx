import { beforeEach, describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Badge, LoadingState } from '../components';
import { LocaleProvider, LocaleToggle } from '../i18n';

function renderApp() {
  return render(
    <LocaleProvider>
      <LocaleToggle />
      <LoadingState />
      <Badge value="LOW" />
    </LocaleProvider>,
  );
}

describe('locale', () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.lang = 'es';
  });

  it('defaults to Spanish without writing to storage', () => {
    renderApp();
    expect(screen.getByText('Cargando información…')).toBeInTheDocument();
    expect(screen.getByText('Bajo')).toBeInTheDocument();
    expect(localStorage.length).toBe(0);
    expect(document.documentElement.lang).toBe('es');
  });

  it('switches to English, re-renders labels and persists the choice', async () => {
    renderApp();
    await userEvent.click(
      screen.getByRole('button', { name: 'Cambiar a inglés' }),
    );
    expect(screen.getByText('Loading…')).toBeInTheDocument();
    expect(screen.getByText('Low')).toBeInTheDocument();
    expect(localStorage.getItem('bec-guard-locale')).toBe('en');
    expect(document.documentElement.lang).toBe('en');
    expect(
      screen.getByRole('button', { name: 'Switch to Spanish' }),
    ).toBeInTheDocument();
  });

  it('restores the stored locale', () => {
    localStorage.setItem('bec-guard-locale', 'en');
    renderApp();
    expect(screen.getByText('Loading…')).toBeInTheDocument();
  });
});
