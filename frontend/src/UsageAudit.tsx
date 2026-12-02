import { useEffect, useRef } from 'react';
import { useLocation } from 'react-router-dom';
import { api } from './api';
import { useAuth } from './auth';

const pages = new Set([
  '/',
  '/alerts',
  '/emails',
  '/executives',
  '/vendors',
  '/reports',
  '/audit',
  '/users',
  '/account',
]);

function pageFor(pathname: string): string | null {
  if (pages.has(pathname)) return pathname;
  if (/^\/alerts\/[^/]+$/.test(pathname)) return '/alerts/:alertId';
  if (/^\/emails\/[^/]+$/.test(pathname)) return '/emails/:emailId';
  return null;
}

export function UsageAudit() {
  const { user } = useAuth();
  const { pathname } = useLocation();
  const lastVisit = useRef('');

  useEffect(() => {
    if (!user) return;
    const route = pageFor(pathname);
    if (!route) return;
    const visit = `${user.id}:${pathname}`;
    if (lastVisit.current === visit) return;
    lastVisit.current = visit;
    void api<void>('/activity/visit', {
      method: 'POST',
      body: JSON.stringify({ route }),
    }).catch(() => {
      // Activity logging must not interrupt a page the user can already access.
    });
  }, [pathname, user]);

  return null;
}
