import { AlertCircle, CheckCircle2, X } from 'lucide-react';
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { CURRENCY, type Cart, type Product } from '../shared/contracts.js';
import { api, errorMessage } from './api.js';

const emptyCart: Cart = { lines: [], itemCount: 0, subtotalCents: 0, currency: CURRENCY };

interface CartContextValue {
  cart: Cart;
  loading: boolean;
  busy: boolean;
  error: unknown;
  refresh: () => void;
  add: (product: Product, quantity?: number) => void;
  setQuantity: (productId: number, quantity: number) => void;
  remove: (productId: number) => void;
}

const CartContext = createContext<CartContextValue | null>(null);

export function CartProvider({ children }: { children: ReactNode }) {
  const [cart, setCart] = useState(emptyCart);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>();
  const [notice, setNotice] = useState<{ message: string; type: 'added' | 'error' }>();
  const revision = useRef(0);
  const mutating = useRef(false);

  const refresh = useCallback(async () => {
    if (mutating.current) return;
    const version = ++revision.current;
    try {
      const latest = await api<Cart>('/cart');
      if (version === revision.current) {
        setCart(latest);
        setError(undefined);
      }
    } catch (failure) {
      if (version === revision.current) setError(failure);
    } finally {
      if (version === revision.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
    window.addEventListener('focus', refresh);
    return () => {
      revision.current += 1;
      window.removeEventListener('focus', refresh);
    };
  }, [refresh]);

  useEffect(() => {
    if (!notice) return;
    const timer = window.setTimeout(() => setNotice(undefined), 6500);
    return () => window.clearTimeout(timer);
  }, [notice]);

  async function change(path: string, options: RequestInit, added?: string) {
    if (mutating.current) return;
    mutating.current = true;
    revision.current += 1;
    setBusy(true);
    let failed = false;
    try {
      setCart(await api<Cart>(path, options));
      setError(undefined);
      setNotice(added ? { message: added + ' se agregó al carrito.', type: 'added' } : undefined);
    } catch (failure) {
      failed = true;
      setNotice({ message: errorMessage(failure), type: 'error' });
    } finally {
      mutating.current = false;
      setLoading(false);
      setBusy(false);
    }
    if (failed) void refresh();
  }

  const value: CartContextValue = {
    cart, loading, busy, error, refresh,
    add: (product, quantity = 1) => {
      void change('/cart/items', {
        method: 'POST',
        body: JSON.stringify({ productId: product.id, quantity }),
      }, product.name);
    },
    setQuantity: (productId, quantity) => {
      void change('/cart/items/' + productId, { method: 'PUT', body: JSON.stringify({ quantity }) });
    },
    remove: (productId) => {
      void change('/cart/items/' + productId, { method: 'DELETE' });
    },
  };

  return (
    <CartContext.Provider value={value}>
      {children}
      {notice && (
        <div className={'cart-toast cart-toast--' + notice.type}>
          {notice.type === 'added' ? <CheckCircle2 size={21} aria-hidden="true" /> : <AlertCircle size={21} aria-hidden="true" />}
          <p role={notice.type === 'added' ? 'status' : 'alert'}>{notice.message}</p>
          {notice.type === 'added' && <Link to="/carrito" onClick={() => setNotice(undefined)}>Ver carrito</Link>}
          <button className="icon-button" type="button" aria-label="Cerrar aviso" onClick={() => setNotice(undefined)}><X size={16} /></button>
        </div>
      )}
    </CartContext.Provider>
  );
}

export function useCart() {
  const context = useContext(CartContext);
  if (!context) throw new Error('CartProvider es obligatorio.');
  return context;
}
