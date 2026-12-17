import { LoaderCircle, MessageCircle, SendHorizontal, X } from 'lucide-react';
import { useEffect, useId, useRef, useState, type FormEvent, type MouseEvent } from 'react';
import { Link } from 'react-router-dom';
import type { ChatAnswer, ChatProduct, ChatReply, ChatTurn, ChatView } from '@nodo/shared/chat';
import { api, errorMessage, money } from './api.js';
import { ChatText } from './markdown.js';
import { ProductImage } from './ui.js';
import './chat.css';

type Audience = 'shop' | 'admin';
type ChatStage = { view: ChatView; prompt: string };

const scripts = {
  shop: {
    title: 'Atención al cliente',
    launcher: 'Ayuda',
    path: '/chat/demo',
    greeting: '¡Hola! Te damos la bienvenida a Nodo Tecnología.',
    welcome: 'Pregúntame por productos, precios o disponibilidad y buscaré en el catálogo.',
    stages: [
      { view: 'top-sellers', prompt: '¿Cuáles son los productos más vendidos?' },
      { view: 'recommendation', prompt: 'Muéstrame otro producto de la tienda.' },
    ],
  },
  admin: {
    title: 'Asistente del panel',
    launcher: 'Asistente',
    path: '/admin/chat/demo',
    greeting: '¡Hola! Te damos la bienvenida al asistente de Nodo.',
    welcome: 'Escribe un mensaje para consultar ventas de demostración e inventario.',
    stages: [
      { view: 'sales-summary', prompt: 'Dame un resumen de los productos más vendidos.' },
      { view: 'top-sellers', prompt: 'Muéstrame los productos más vendidos.' },
      { view: 'low-stock', prompt: '¿Qué productos tienen menos stock?' },
      { view: 'product-stats', prompt: 'Muéstrame las estadísticas de un producto.' },
    ],
  },
} satisfies Record<Audience, {
  title: string;
  launcher: string;
  path: string;
  greeting: string;
  welcome: string;
  stages: ChatStage[];
}>;

interface Turn {
  prompt: string;
  reply?: ChatReply;
  answer?: ChatAnswer;
}

type QueryState = { status: 'idle' | 'pending' } | { status: 'failed'; message: string };
type ProductNavigation = (event: MouseEvent<HTMLAnchorElement>) => void;

function units(count: number) {
  return count + (count === 1 ? ' unidad' : ' unidades');
}

function ProductPreview({ product }: { product: ChatProduct }) {
  return (
    <div className="chat-product">
      <div className="chat-product-image"><ProductImage source={product.imageUrl} name="" /></div>
      <div className="chat-product-copy">
        <strong>{product.name}</strong>
        <span>{money(product.priceCents)} · {product.stock > 0 ? 'Disponible' : 'Agotado'}</span>
      </div>
    </div>
  );
}

function Answer({ reply, onNavigate }: { reply: ChatReply; onNavigate: ProductNavigation }) {
  switch (reply.kind) {
    case 'shop-top-sellers':
      return (
        <>
          <p className="chat-data-label">Ventas simuladas</p>
          {reply.products.length ? (
            <>
              <p>Estos son los productos más vendidos de la demo.</p>
              <ol className="chat-rank">
                {reply.products.map((product) => (
                  <li key={product.id}><ProductPreview product={product} /></li>
                ))}
              </ol>
            </>
          ) : <p>Aún no hay productos en el ranking de ventas simuladas.</p>}
        </>
      );

    case 'recommendation':
      if (!reply.product) return <p>Aún no hay productos publicados para recomendarte.</p>;
      return (
        <>
          <p>Te muestro otro producto del catálogo.</p>
          <div className="chat-result">
            <ProductPreview product={reply.product} />
            <Link className="button button--outline button--small" onClick={onNavigate}
              to={'/productos/' + encodeURIComponent(reply.product.slug)}>Ver detalles</Link>
          </div>
        </>
      );

    case 'sales-summary':
      return (
        <>
          <p className="chat-data-label">Ventas simuladas</p>
          {reply.leader ? (
            <dl className="chat-statistics">
              <div><dt>Producto líder</dt><dd>{reply.leader.name}</dd></div>
              <div><dt>Unidades del producto líder</dt><dd>{reply.leader.unitsSold}</dd></div>
              {reply.productCount > 1 && <div><dt>Unidades de los {reply.productCount} primeros</dt><dd>{reply.totalUnitsSold}</dd></div>}
            </dl>
          ) : <p>Aún no hay ventas simuladas para resumir.</p>}
        </>
      );

    case 'admin-top-sellers':
      return (
        <>
          <p className="chat-data-label">Ranking de ventas simuladas</p>
          {reply.products.length ? (
            <ol className="chat-rank">
              {reply.products.map((product) => (
                <li key={product.id} className="chat-report-row">
                  <div><strong>{product.name}</strong><small>{product.sku}</small></div>
                  <span className="chat-quantity">{units(product.unitsSold)}</span>
                </li>
              ))}
            </ol>
          ) : <p>Aún no hay ventas simuladas para ordenar.</p>}
        </>
      );

    case 'low-stock':
      return (
        <>
          <p className="chat-data-label">Productos con menos stock</p>
          {reply.products.length ? (
            <ul className="chat-report">
              {reply.products.map((product) => (
                <li key={product.id} className="chat-report-row">
                  <div><strong>{product.name}</strong><small>{product.sku}</small></div>
                  <span className="chat-quantity">{product.stock ? units(product.stock) : 'Agotado'}</span>
                </li>
              ))}
            </ul>
          ) : <p>Aún no hay productos publicados para revisar.</p>}
        </>
      );

    case 'product-stats':
      if (!reply.product) return <p>Aún no hay productos publicados para revisar.</p>;
      return (
        <>
          <p className="chat-data-label">Estadísticas de producto</p>
          <div className="chat-result">
            <ProductPreview product={reply.product} />
            <dl className="chat-statistics">
              <div><dt>SKU</dt><dd>{reply.product.sku}</dd></div>
              <div><dt>Stock actual</dt><dd>{units(reply.product.stock)}</dd></div>
              <div><dt>Ventas simuladas</dt><dd>{units(reply.product.unitsSold)}</dd></div>
            </dl>
            <Link className="button button--outline button--small" onClick={onNavigate}
              to={'/admin/productos/' + reply.product.id}>Editar producto</Link>
          </div>
        </>
      );
  }
}

export function ChatWidget({ audience }: { audience: Audience }) {
  const script = scripts[audience];
  const panelId = useId();
  const [open, setOpen] = useState(false);
  const [draft, setDraft] = useState('');
  const [turns, setTurns] = useState<Turn[]>([]);
  const [previousProductId, setPreviousProductId] = useState<number>();
  const [query, setQuery] = useState<QueryState>({ status: 'idle' });
  const activeRequest = useRef<AbortController | null>(null);
  const launcher = useRef<HTMLButtonElement>(null);
  const input = useRef<HTMLInputElement>(null);
  const transcript = useRef<HTMLDivElement>(null);

  useEffect(() => () => activeRequest.current?.abort(), []);

  useEffect(() => {
    if (open) input.current?.focus({ preventScroll: true });
  }, [open]);

  useEffect(() => {
    if (open && transcript.current) transcript.current.scrollTop = transcript.current.scrollHeight;
  }, [open, query, turns]);

  function stageAt(index: number): ChatStage {
    return script.stages[Math.min(index, script.stages.length - 1)];
  }

  /** Historial de los últimos 5 turnos para el endpoint RAG. */
  function ragHistory(index: number): ChatTurn[] {
    const history: ChatTurn[] = [];
    for (const turn of turns.slice(0, index)) {
      history.push({ role: 'user', content: turn.prompt });
      if (turn.answer) history.push({ role: 'assistant', content: turn.answer.reply });
    }
    return history.slice(-10);
  }

  async function fetchRag(index: number, message: string) {
    if (activeRequest.current) return;
    const controller = new AbortController();
    activeRequest.current = controller;
    setQuery({ status: 'pending' });

    try {
      const answer = await api<ChatAnswer>('/chat', {
        method: 'POST',
        body: JSON.stringify({ message, history: ragHistory(index) }),
        signal: controller.signal,
      });
      if (controller.signal.aborted || activeRequest.current !== controller) return;
      setTurns((current) => current.map((turn, position) => position === index ? { ...turn, answer } : turn));
      setQuery({ status: 'idle' });
    } catch (error) {
      if (!controller.signal.aborted && activeRequest.current === controller) {
        setQuery({ status: 'failed', message: errorMessage(error) });
      }
    } finally {
      if (activeRequest.current === controller) activeRequest.current = null;
    }
  }

  async function fetchTurn(index: number) {
    if (activeRequest.current) return;
    const { view } = stageAt(index);
    const parameters = new URLSearchParams({ view });
    if (previousProductId !== undefined && (view === 'recommendation' || view === 'product-stats')) {
      parameters.set('previousProductId', String(previousProductId));
    }

    const controller = new AbortController();
    activeRequest.current = controller;
    setQuery({ status: 'pending' });

    try {
      const reply = await api<ChatReply>(script.path + '?' + parameters.toString(), { signal: controller.signal });
      if (controller.signal.aborted || activeRequest.current !== controller) return;
      setTurns((current) => current.map((turn, position) => position === index ? { ...turn, reply } : turn));
      if ((reply.kind === 'recommendation' || reply.kind === 'product-stats') && reply.product) {
        setPreviousProductId(reply.product.id);
      }
      setQuery({ status: 'idle' });
    } catch (error) {
      if (!controller.signal.aborted && activeRequest.current === controller) {
        setQuery({ status: 'failed', message: errorMessage(error) });
      }
    } finally {
      if (activeRequest.current === controller) activeRequest.current = null;
    }
  }

  function retry() {
    const index = turns.length - 1;
    if (index < 0) return;
    if (audience === 'shop') void fetchRag(index, turns[index].prompt);
    else void fetchTurn(index);
  }

  function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const message = draft.trim();
    if (!message || activeRequest.current || query.status !== 'idle') return;

    const index = turns.length;
    const prompt = audience === 'shop' ? message : stageAt(index).prompt;
    setTurns((current) => [...current, { prompt }]);
    setDraft('');
    input.current?.focus({ preventScroll: true });
    if (audience === 'shop') void fetchRag(index, message);
    else void fetchTurn(index);
  }

  function close() {
    activeRequest.current?.abort();
    activeRequest.current = null;
    setDraft('');
    setTurns([]);
    setPreviousProductId(undefined);
    setQuery({ status: 'idle' });
    setOpen(false);
    window.requestAnimationFrame(() => launcher.current?.focus({ preventScroll: true }));
  }

  function followProduct(event: MouseEvent<HTMLAnchorElement>) {
    const modifiedClick = event.altKey || event.ctrlKey || event.metaKey || event.shiftKey;
    if (!event.defaultPrevented && event.button === 0 && !modifiedClick && window.matchMedia('(max-width: 650px)').matches) {
      setOpen(false);
    }
  }

  return (
    <div className="chat-widget">
      {open ? (
        <section className="chat-panel" id={panelId} aria-labelledby={panelId + '-title'} onKeyDown={(event) => {
          if (event.key === 'Escape') close();
        }}>
          <header className="chat-header">
            <span className="chat-header-icon"><MessageCircle size={20} aria-hidden="true" /></span>
            <div><h2 id={panelId + '-title'}>{script.title}</h2><p>{audience === 'shop' ? 'Asistente de la tienda' : 'Chat de demostración'}</p></div>
            <button className="chat-close" type="button" aria-label="Cerrar chat" onClick={close}>
              <X size={20} aria-hidden="true" />
            </button>
          </header>
          <div className="chat-transcript" role="log" aria-label="Conversación" aria-live="polite" ref={transcript}>
            <div className="chat-bubble chat-bubble--received">
              <p><strong>{script.greeting}</strong></p>
              <p>{script.welcome}</p>
            </div>
            {turns.map(({ prompt, reply, answer }, index) => (
              <div className="chat-turn" key={index}>
                <p className="chat-bubble chat-bubble--sent">{prompt}</p>
                {answer && (
                  <div className="chat-bubble chat-bubble--received">
                    <ChatText text={answer.reply} />
                    {answer.products.length > 0 && (
                      <div className="chat-rag-products">
                        {answer.products.map((product) => (
                          <Link className="chat-rag-product" key={product.id} onClick={followProduct}
                            to={'/productos/' + encodeURIComponent(product.slug)}>
                            <ProductPreview product={product} />
                          </Link>
                        ))}
                      </div>
                    )}
                  </div>
                )}
                {reply && <div className="chat-bubble chat-bubble--received"><Answer reply={reply} onNavigate={followProduct} /></div>}
              </div>
            ))}
            {query.status === 'pending' && (
              <p className="chat-query-status" role="status"><LoaderCircle className="spinner" size={16} aria-hidden="true" /> {audience === 'shop' ? 'Pensando en una respuesta…' : 'Consultando la tienda…'}</p>
            )}
            {query.status === 'failed' && (
              <div className="chat-query-status chat-query-status--failed">
                <p role="alert">{query.message}</p>
                <button className="button button--outline button--small" type="button"
                  onClick={retry}>Reintentar</button>
              </div>
            )}
          </div>
          <form className="chat-composer" onSubmit={send}>
            <input ref={input} type="text" aria-label="Mensaje" placeholder="Escribe un mensaje" maxLength={1000}
              autoComplete="off" value={draft} onChange={(event) => setDraft(event.target.value)} />
            <button className="button button--primary chat-send" type="submit" aria-label="Enviar mensaje"
              disabled={!draft.trim() || query.status !== 'idle'}><SendHorizontal size={18} aria-hidden="true" /></button>
          </form>
        </section>
      ) : (
        <button ref={launcher} type="button" className="button button--primary chat-launcher"
          aria-label={script.title + ', abrir chat'} aria-expanded={false} aria-controls={panelId} onClick={() => setOpen(true)}>
          <MessageCircle size={21} aria-hidden="true" /> {script.launcher}
        </button>
      )}
    </div>
  );
}
