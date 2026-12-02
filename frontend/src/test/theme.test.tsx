import { beforeEach, describe, expect, it, vi } from 'vitest';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ThemeProvider, ThemeToggle } from '../theme';

const storageKey = 'bec-guard-theme';

function renderToggle() {
  return render(
    <ThemeProvider>
      <ThemeToggle />
    </ThemeProvider>,
  );
}

describe('theme', () => {
  beforeEach(() => {
    localStorage.clear();
    delete document.documentElement.dataset.theme;
    document.documentElement.style.colorScheme = '';
  });

  it('restores the stored theme before rendering', () => {
    localStorage.setItem(storageKey, 'dark');
    renderToggle();
    expect(document.documentElement.dataset.theme).toBe('dark');
    expect(document.documentElement.style.colorScheme).toBe('dark');
    expect(
      screen.getByRole('button', { name: 'Activar modo claro' }),
    ).toBeInTheDocument();
  });

  it('falls back to the system preference', () => {
    vi.stubGlobal(
      'matchMedia',
      vi.fn().mockReturnValue({ matches: true, addEventListener() {} }),
    );
    renderToggle();
    expect(document.documentElement.dataset.theme).toBe('dark');
  });

  it('toggles and persists the selected theme', async () => {
    localStorage.setItem(storageKey, 'light');
    renderToggle();
    expect(document.documentElement.dataset.theme).toBe('light');
    await userEvent.click(
      screen.getByRole('button', { name: 'Activar modo oscuro' }),
    );
    expect(document.documentElement.dataset.theme).toBe('dark');
    expect(localStorage.getItem(storageKey)).toBe('dark');
    expect(
      screen.getByRole('button', { name: 'Activar modo claro' }),
    ).toBeInTheDocument();
  });
});
