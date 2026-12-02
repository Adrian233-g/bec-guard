import { dashboard, response } from './fixtures';
import { describe, it, expect, vi } from 'vitest';
import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { AppRoutes } from '../App';
import { AuthProvider } from '../auth';
import { api, tokenKey } from '../api';
const user = {
  id: 'user-1',
  name: 'Lucía',
  role: 'ADMIN',
  email: 'lucia@example.com',
};
function renderApp(path = '/') {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <AppRoutes />
      </AuthProvider>
    </MemoryRouter>,
  );
}
describe('session', () => {
  it('protects routes and logs in using sessionStorage', async () => {
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(response({ access_token: 'test-token' }))
      .mockResolvedValueOnce(response(user))
      .mockResolvedValue(response([]));
    vi.stubGlobal('fetch', fetch);
    renderApp('/alerts');
    await userEvent.type(
      screen.getByLabelText('Correo electrónico'),
      user.email,
    );
    await userEvent.type(screen.getByLabelText('Contraseña'), 'test password');
    await userEvent.click(
      screen.getByRole('button', { name: 'Iniciar sesión' }),
    );
    await screen.findByText('Lucía');
    expect(sessionStorage.getItem(tokenKey)).toBe('test-token');
    expect(localStorage.length).toBe(0);
    expect(document.body.textContent).not.toContain('test-token');
    await waitFor(() =>
      expect(fetch).toHaveBeenCalledWith(
        '/api/activity/visit',
        expect.objectContaining({ body: JSON.stringify({ route: '/alerts' }) }),
      ),
    );
    await userEvent.click(
      screen.getByRole('button', { name: 'Cerrar sesión' }),
    );
    expect(sessionStorage.getItem(tokenKey)).toBeNull();
    expect(fetch).toHaveBeenCalledWith(
      '/api/auth/logout',
      expect.objectContaining({ method: 'POST', keepalive: true }),
    );
  });
  it.each(['ADMIN', 'ANALYST', 'EMPLOYEE'])(
    'navigation reflects %s',
    async (role) => {
      sessionStorage.setItem(tokenKey, 'test-token');
      vi.stubGlobal(
        'fetch',
        vi
          .fn()
          .mockImplementation((url: string) =>
            Promise.resolve(
              response(
                url.endsWith('/auth/me')
                  ? { ...user, role }
                  : url.includes('/dashboard/')
                    ? dashboard
                    : [],
              ),
            ),
          ),
      );
      renderApp();
      await screen.findByText('Lucía');
      expect(!!screen.queryByRole('link', { name: 'Auditoría' })).toBe(
        role === 'ADMIN',
      );
    },
  );
  it('clears the session on authenticated 401', async () => {
    sessionStorage.setItem(tokenKey, 'test-token');
    const fetch = vi
      .fn()
      .mockResolvedValueOnce(response(user))
      .mockImplementation((url: string) =>
        Promise.resolve(
          response(
            url.includes('/dashboard/') ? dashboard : [],
            url.includes('/dashboard/') || url.includes('/alerts') ? 200 : 401,
          ),
        ),
      );
    vi.stubGlobal('fetch', fetch);
    renderApp();
    await screen.findByText('Lucía');
    await expect(api('/emails')).rejects.toThrow();
    await screen.findByLabelText('Correo electrónico');
    expect(sessionStorage.getItem(tokenKey)).toBeNull();
  });
  it('keeps session on 403', async () => {
    sessionStorage.setItem(tokenKey, 'test-token');
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response({}, 403)));
    await expect(api('/audit')).rejects.toThrow('permisos');
    expect(sessionStorage.getItem(tokenKey)).toBe('test-token');
  });
  it('shows generic invalid credentials', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(response({}, 401)));
    renderApp('/login');
    await userEvent.type(
      screen.getByLabelText('Correo electrónico'),
      user.email,
    );
    await userEvent.type(screen.getByLabelText('Contraseña'), 'wrong');
    await userEvent.click(
      screen.getByRole('button', { name: 'Iniciar sesión' }),
    );
    await waitFor(() =>
      expect(screen.getByRole('alert')).toHaveTextContent(
        'Correo o contraseña incorrectos',
      ),
    );
  });
});

it('does not restore an expired session from an older me response', async () => {
  sessionStorage.setItem(tokenKey, 'old-session');
  let finish: (value: Response) => void = () => {};
  vi.stubGlobal(
    'fetch',
    vi.fn(
      () =>
        new Promise<Response>((resolve) => {
          finish = resolve;
        }),
    ),
  );
  renderApp();
  await act(async () => {
    sessionStorage.removeItem(tokenKey);
    window.dispatchEvent(new Event('bec-session-expired'));
  });
  await screen.findByLabelText('Correo electrónico');
  await act(async () => {
    finish(response(user));
  });
  expect(screen.queryByText('Lucía')).not.toBeInTheDocument();
});
