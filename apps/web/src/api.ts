import { useEffect, useState } from 'react';

export class RequestError extends Error {
  constructor(public status: number, public code: string, message: string) {
    super(message);
  }
}

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const headers = new Headers(options?.headers);
  if (options?.body) headers.set('Content-Type', 'application/json');
  const response = await fetch('/api' + path, { ...options, headers, credentials: 'same-origin' });

  if (response.status === 204) return undefined as T;
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) {
    if (response.status === 401 && data?.error?.code === 'AUTH_REQUIRED' && path !== '/admin/session') {
      window.dispatchEvent(new Event('nodo:admin-session-expired'));
    }
    throw new RequestError(
      response.status,
      data?.error?.code ?? 'REQUEST_FAILED',
      data?.error?.message ?? 'No pudimos conectar con la tienda.',
    );
  }
  return data as T;
}

export function errorMessage(error: unknown) {
  return error instanceof RequestError ? error.message : 'No pudimos conectar con la tienda.';
}

export type Resource<T> =
  | { state: 'loading' }
  | { state: 'ready'; data: T }
  | { state: 'error'; error: unknown };

export function useResource<T>(path: string) {
  const [resource, setResource] = useState<{ path: string; result: Resource<T> }>({
    path, result: { state: 'loading' },
  });
  const [revision, setRevision] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    api<T>(path, { signal: controller.signal })
      .then((data) => {
        if (!controller.signal.aborted) setResource({ path, result: { state: 'ready', data } });
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setResource({ path, result: { state: 'error', error } });
      });
    return () => controller.abort();
  }, [path, revision]);

  const result: Resource<T> = resource.path === path ? resource.result : { state: 'loading' };
  return {
    result,
    refresh: () => {
      setResource({ path, result: { state: 'loading' } });
      setRevision((previous) => previous + 1);
    },
  };
}

const soles = new Intl.NumberFormat('es-PE', { style: 'currency', currency: 'PEN' });

export function money(cents: number) {
  return soles.format(cents / 100);
}
