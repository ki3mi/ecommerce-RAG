import { AlertCircle, ChevronLeft, ChevronRight, Layers3, LoaderCircle, Package } from 'lucide-react';
import { type ReactNode, useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { errorMessage } from './api.js';

export function Brand() {
  return (
    <Link className="brand" to="/" aria-label="Nodo Tecnología, inicio">
      <span className="brand-mark"><Layers3 size={21} strokeWidth={2.5} aria-hidden="true" /></span>
      <span>nodo<span className="brand-period">.</span></span>
    </Link>
  );
}

export function PageEffects() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return null;
}

export function useTitle(title: string) {
  useEffect(() => {
    document.title = title ? title + ' | Nodo Tecnología' : 'Nodo Tecnología';
  }, [title]);
}

export function Loading({ label = 'Cargando…' }: { label?: string }) {
  return <div className="load-state" role="status"><LoaderCircle size={20} className="spinner" /> {label}</div>;
}

export function ErrorState({ error, retry }: { error: unknown; retry?: () => void }) {
  return (
    <div className="empty-state">
      <AlertCircle className="state-icon" size={28} aria-hidden="true" />
      <p role="alert">{errorMessage(error)}</p>
      {retry && <button className="button button--outline" type="button" onClick={retry}>Reintentar</button>}
    </div>
  );
}

export function EmptyState({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="empty-state">
      <Package className="state-icon" size={30} aria-hidden="true" />
      <h2>{title}</h2>
      {children}
    </div>
  );
}

export function ProductImage({ source, name, eager = false }: { source: string | null; name: string; eager?: boolean }) {
  const [failedSource, setFailedSource] = useState<string | null>(null);
  if (!source || failedSource === source) {
    return <span className="product-image-fallback"><Package aria-hidden="true" size={34} /></span>;
  }
  return <img src={source} alt={name} loading={eager ? 'eager' : 'lazy'} onError={() => setFailedSource(source)} />;
}

export function Pagination({
  page, pageSize, total, onPage,
}: {
  page: number; pageSize: number; total: number; onPage: (page: number) => void;
}) {
  const lastPage = Math.max(1, Math.ceil(total / pageSize));
  if (lastPage === 1 && page === 1) return null;

  return (
    <nav className="pagination" aria-label="Paginación">
      <button type="button" className="icon-button" aria-label="Página anterior" disabled={page <= 1}
        onClick={() => onPage(Math.min(page - 1, lastPage))}><ChevronLeft size={19} /></button>
      <span>Página {page} de {lastPage}</span>
      <button type="button" className="icon-button" aria-label="Página siguiente" disabled={page >= lastPage}
        onClick={() => onPage(page + 1)}><ChevronRight size={19} /></button>
    </nav>
  );
}
