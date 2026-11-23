import {
  Cable, ChevronRight, Headphones, Keyboard, Laptop, Minus, Package, Plus,
  Search, ShoppingBag, SlidersHorizontal, Trash2,
} from 'lucide-react';
import { type FormEvent, useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useParams, useSearchParams } from 'react-router-dom';
import type { CartLine, Category, Product, ProductPage } from '../shared/contracts.js';
import { money, RequestError, useResource } from './api.js';
import { CartProvider, useCart } from './cart-context.js';
import { ChatWidget } from './chat.js';
import { Brand, EmptyState, ErrorState, Loading, Pagination, ProductImage, useTitle } from './ui.js';

const categoryIcons: Record<string, typeof Laptop> = {
  computacion: Laptop,
  audio: Headphones,
  perifericos: Keyboard,
  accesorios: Cable,
};

function ShopShell() {
  const { cart } = useCart();

  return (
    <>
      <a className="skip-link" href="#contenido">Saltar al contenido</a>
      <header className="shop-header">
        <div className="container header-inner">
          <Brand />
          <nav className="shop-nav" aria-label="Tienda">
            <NavLink to="/" end>Inicio</NavLink>
            <NavLink to="/productos">Catálogo</NavLink>
          </nav>
          <NavLink className="cart-link" to="/carrito"
            aria-label={'Carrito, ' + cart.itemCount + (cart.itemCount === 1 ? ' artículo' : ' artículos')}>
            <ShoppingBag size={20} strokeWidth={2} aria-hidden="true" />
            <span className="cart-link-label">Carrito</span>
            <span className="cart-count">{cart.itemCount}</span>
          </NavLink>
        </div>
      </header>
      <main className="shop-main" id="contenido" tabIndex={-1}><Outlet /></main>
      <footer className="shop-footer">
        <div className="container footer-inner">
          <div className="footer-brand"><Brand /><span>Catálogo de demostración</span></div>
          <nav aria-label="Enlaces del pie de página">
            <Link to="/productos">Catálogo</Link>
            <Link to="/admin">Administración</Link>
          </nav>
          <span className="footer-currency">Perú · PEN</span>
        </div>
      </footer>
      <ChatWidget audience="shop" />
    </>
  );
}

export function ShopLayout() {
  return <CartProvider><ShopShell /></CartProvider>;
}

function ProductCard({ product }: { product: Product }) {
  const { add, busy } = useCart();

  return (
    <article className="product-card">
      <Link className="product-card-link" to={'/productos/' + product.slug}>
        <div className="product-card-photo">
          <ProductImage source={product.imageUrl} name="" />
          {!product.available && <span className="product-sold-out">Agotado</span>}
        </div>
        <div className="product-card-copy">
          <span className="product-category">{product.category.name}</span>
          <h3>{product.name}</h3>
        </div>
      </Link>
      <div className="product-card-bottom">
        <strong>{money(product.priceCents)}</strong>
        <button type="button" className="icon-button add-to-cart"
          disabled={!product.available || busy} onClick={() => add(product)}
          aria-label={'Agregar ' + product.name + ' al carrito'}>
          <ShoppingBag size={18} aria-hidden="true" />
        </button>
      </div>
    </article>
  );
}

function ProductGrid({ products }: { products: Product[] }) {
  return <div className="product-grid">{products.map((product) => <ProductCard key={product.id} product={product} />)}</div>;
}

export function HomePage() {
  useTitle('');
  const categories = useResource<Category[]>('/categories');
  const featured = useResource<ProductPage>('/products?featured=true&pageSize=4');

  return (
    <div className="container home">
      <section className="hero" aria-labelledby="hero-title">
        <img className="hero-photo" src="/images/hero.jpg" alt="" fetchPriority="high" width={1672} height={941} />
        <div className="hero-content">
          <h1 id="hero-title">Tecnología<br />para <span>tu mundo.</span></h1>
          <p>Equipa tu espacio con tecnología para trabajar, estudiar y disfrutar.</p>
          <Link className="button button--hero" to="/productos">Explorar productos</Link>
        </div>
      </section>

      <section className="home-section" aria-labelledby="categories-heading">
        <div className="section-header"><h2 id="categories-heading">Explora por categoría</h2></div>
        {categories.result.state === 'loading' && <Loading label="Cargando categorías…" />}
        {categories.result.state === 'error' && <ErrorState error={categories.result.error} retry={categories.refresh} />}
        {categories.result.state === 'ready' && (
          <div className="category-grid">
            {categories.result.data.map((category) => {
              const Icon = categoryIcons[category.slug] ?? Package;
              return (
                <Link key={category.id} to={'/productos?category=' + encodeURIComponent(category.slug)}
                  className={'category-card category--' + category.slug}>
                  <span className="category-icon"><Icon size={23} strokeWidth={1.8} aria-hidden="true" /></span>
                  <span className="category-card-copy">
                    <strong>{category.name}</strong>
                    <span>{category.productCount} {category.productCount === 1 ? 'producto' : 'productos'}</span>
                  </span>
                </Link>
              );
            })}
          </div>
        )}
      </section>

      <section className="home-section featured-section" aria-labelledby="featured-heading">
        <div className="section-header">
          <h2 id="featured-heading">Productos destacados</h2>
          <Link className="button button--outline" to="/productos">Ver catálogo</Link>
        </div>
        {featured.result.state === 'loading' && <Loading label="Cargando productos…" />}
        {featured.result.state === 'error' && <ErrorState error={featured.result.error} retry={featured.refresh} />}
        {featured.result.state === 'ready' && featured.result.data.items.length > 0 && (
          <ProductGrid products={featured.result.data.items} />
        )}
        {featured.result.state === 'ready' && featured.result.data.items.length === 0 && (
          <EmptyState title="El catálogo está listo para explorar"><Link className="button button--primary" to="/productos">Ver productos</Link></EmptyState>
        )}
      </section>
    </div>
  );
}

function priceField(value: string | null) {
  return value === null || value === '' ? '' : String(Number(value) / 100);
}

function filterPrice(data: FormData, name: string) {
  const field = String(data.get(name) ?? '');
  return field ? String(Math.round(Number(field) * 100)) : '';
}

export function CatalogPage() {
  useTitle('Catálogo');
  const [params, setParams] = useSearchParams();
  const categories = useResource<Category[]>('/categories');
  const filters = new URLSearchParams(params);
  const products = useResource<ProductPage>('/products?' + filters.toString());
  const [filterError, setFilterError] = useState('');
  const [filtersOpen, setFiltersOpen] = useState(false);
  const activeFilters = ['category', 'available', 'minPriceCents', 'maxPriceCents'].filter((name) => params.has(name)).length;

  function update(values: Record<string, string>) {
    const next = new URLSearchParams(params);
    for (const [name, value] of Object.entries(values)) {
      if (value) next.set(name, value);
      else next.delete(name);
    }
    setFilterError('');
    setParams(next);
  }

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    update({ q: String(new FormData(event.currentTarget).get('q') ?? '').trim(), page: '' });
  }

  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget);
    const min = filterPrice(values, 'min');
    const max = filterPrice(values, 'max');
    if (min && max && Number(min) > Number(max)) {
      setFilterError('El precio máximo debe ser mayor o igual al mínimo.');
      return;
    }
    update({
      category: String(values.get('category') ?? ''),
      available: String(values.get('available') ?? ''),
      minPriceCents: min,
      maxPriceCents: max,
      page: '',
    });
    setFiltersOpen(false);
  }

  function clearFilters() {
    setFilterError('');
    setParams({});
  }

  return (
    <div className="container page-section catalog-page">
      <div className="page-heading"><h1>Catálogo</h1></div>
      <div className={'catalog-layout' + (filtersOpen ? ' catalog-layout--filters-open' : '')}>
        <div className="catalog-toolbar">
          <form className="search-form" role="search" key={params.get('q') ?? ''} onSubmit={search}>
            <div className="search-field"><Search size={20} aria-hidden="true" />
              <input aria-label="Buscar por nombre, marca o SKU" name="q" type="search" maxLength={120}
                placeholder="Nombre, marca o SKU" defaultValue={params.get('q') ?? ''} />
            </div>
            <button className="button button--primary" type="submit">Buscar</button>
          </form>
          <button type="button" className="button button--outline mobile-filters-toggle"
            aria-expanded={filtersOpen} aria-controls="catalog-filters" onClick={() => setFiltersOpen(!filtersOpen)}>
            <SlidersHorizontal size={18} aria-hidden="true" /> Filtros{activeFilters > 0 && ' (' + activeFilters + ')'}
          </button>
          <select className="sort-menu" aria-label="Ordenar productos" value={params.get('sort') ?? 'featured'}
            onChange={(event) => update({ sort: event.target.value, page: '' })}>
            <option value="featured">Destacados</option><option value="newest">Más recientes</option>
            <option value="price-asc">Menor precio</option><option value="price-desc">Mayor precio</option>
            <option value="name">Nombre A–Z</option>
          </select>
        </div>
        <aside className="filters-panel" id="catalog-filters" aria-labelledby="filter-heading">
          <h2 id="filter-heading"><SlidersHorizontal size={19} aria-hidden="true" /> Filtros</h2>
          <form className="form-stack" key={params.toString() + categories.result.state} onSubmit={apply}>
            <label>Categoría
              <select name="category" defaultValue={params.get('category') ?? ''}>
                <option value="">Todas</option>
                {categories.result.state === 'ready' && categories.result.data.map((category) => (
                  <option key={category.id} value={category.slug}>{category.name}</option>
                ))}
              </select>
            </label>
            <div className="price-filter">
              <label>Mínimo (S/)<input type="number" name="min" min="0" max="1000000" step="0.01" inputMode="decimal" defaultValue={priceField(params.get('minPriceCents'))} /></label>
              <label>Máximo (S/)<input type="number" name="max" min="0" max="1000000" step="0.01" inputMode="decimal" defaultValue={priceField(params.get('maxPriceCents'))} /></label>
            </div>
            <label>Disponibilidad
              <select name="available" defaultValue={params.get('available') ?? ''}>
                <option value="">Todos</option><option value="true">En stock</option><option value="false">Agotados</option>
              </select>
            </label>
            {filterError && <p className="form-error" role="alert">{filterError}</p>}
            <button className="button button--primary" type="submit">Aplicar filtros</button>
            {params.size > 0 && <button className="button button--text" type="button" onClick={clearFilters}>Limpiar filtros</button>}
          </form>
        </aside>

        <section className="catalog-results" aria-label="Productos">
          {products.result.state === 'loading' && <Loading label="Cargando productos…" />}
          {products.result.state === 'error' && <ErrorState error={products.result.error} retry={products.refresh} />}
          {products.result.state === 'ready' && (
            <>
              <p className="result-count" role="status">{products.result.data.total} {products.result.data.total === 1 ? 'producto' : 'productos'}</p>
              {products.result.data.items.length ? <ProductGrid products={products.result.data.items} /> : (
                <EmptyState title="No hay productos para esta búsqueda">
                  <button className="button button--outline" type="button" onClick={clearFilters}>Ver todos</button>
                </EmptyState>
              )}
              <Pagination {...products.result.data} onPage={(page) => {
                update({ page: String(page) });
                window.scrollTo(0, 0);
              }} />
            </>
          )}
        </section>
      </div>
    </div>
  );
}

function QuantityControl({
  value, limit, disabled, label, onChange,
}: {
  value: number; limit: number; disabled?: boolean; label: string; onChange: (quantity: number) => void;
}) {
  return (
    <div className="quantity-control" role="group" aria-label={label}>
      <button type="button" aria-label="Reducir cantidad" disabled={disabled || value <= 1}
        onClick={() => onChange(Math.min(value - 1, limit))}><Minus size={16} /></button>
      <output aria-label="Cantidad seleccionada">{value}</output>
      <button type="button" aria-label="Aumentar cantidad" disabled={disabled || value >= limit}
        onClick={() => onChange(value + 1)}><Plus size={16} /></button>
    </div>
  );
}

function ProductDetail({ product }: { product: Product }) {
  useTitle(product.name);
  const { add, busy } = useCart();
  const [quantity, setQuantity] = useState(1);
  const selected = Math.max(1, Math.min(quantity, product.stock));

  return (
    <>
      <nav className="breadcrumb" aria-label="Ruta">
        <Link to="/">Inicio</Link><ChevronRight size={14} aria-hidden="true" />
        <Link to="/productos">Catálogo</Link><ChevronRight size={14} aria-hidden="true" />
        <Link to={'/productos?category=' + encodeURIComponent(product.category.slug)}>{product.category.name}</Link>
      </nav>
      <div className="product-detail">
        <div className="detail-photo"><ProductImage source={product.imageUrl} name={product.name} eager /></div>
        <div className="detail-info">
          <span className="product-category">{product.brand} · {product.sku}</span>
          <h1>{product.name}</h1>
          <strong className="detail-price">{money(product.priceCents)}</strong>
          <p className="detail-description">{product.description}</p>
          <span className={'status status--' + (product.available ? 'positive' : 'neutral')}>
            {product.available ? product.stock + ' en stock' : 'Agotado'}
          </span>
          <div className="detail-purchase">
            <QuantityControl value={selected} limit={product.stock} disabled={!product.available || busy}
              label="Cantidad a agregar" onChange={setQuantity} />
            <button className="button button--primary" type="button" disabled={!product.available || busy}
              onClick={() => add(product, selected)}><ShoppingBag size={18} aria-hidden="true" /> Agregar al carrito</button>
          </div>
        </div>
      </div>
      {product.specifications.length > 0 && (
        <section className="specification-section" aria-labelledby="specification-heading">
          <h2 id="specification-heading">Características técnicas</h2>
          <dl className="specification-list">
            {product.specifications.map((specification, index) => (
              <div key={specification.name + index}><dt>{specification.name}</dt><dd>{specification.value}</dd></div>
            ))}
          </dl>
        </section>
      )}
    </>
  );
}

export function ProductPageView() {
  const { slug } = useParams();
  const { result, refresh } = useResource<Product>('/products/' + encodeURIComponent(slug ?? ''));
  return (
    <div className="container page-section">
      {result.state === 'loading' && <Loading label="Cargando producto…" />}
      {result.state === 'error' && (
        result.error instanceof RequestError && result.error.status === 404
          ? <EmptyState title="Producto fuera del catálogo"><Link to="/productos" className="button button--primary">Ver catálogo</Link></EmptyState>
          : <ErrorState error={result.error} retry={refresh} />
      )}
      {result.state === 'ready' && <ProductDetail key={result.data.id} product={result.data} />}
    </div>
  );
}

function CartItem({ line }: { line: CartLine }) {
  const { busy, remove, setQuantity } = useCart();
  const title = line.slug ? <Link to={'/productos/' + line.slug}>{line.name}</Link> : line.name;

  return (
    <article className="cart-item">
      <div className="cart-item-photo"><ProductImage source={line.imageUrl} name={line.name} /></div>
      <div className="cart-item-copy">
        <h2>{title}</h2>
        {line.priceCents !== null && <p>{money(line.priceCents)} por unidad</p>}
        {line.state === 'limited' && <p className="cart-item-note">Quedan {line.stock} disponibles. Ajusta la cantidad.</p>}
        {line.state === 'unavailable' && <p className="cart-item-note">{line.slug ? 'Producto agotado' : 'Retirado del catálogo'}</p>}
      </div>
      <QuantityControl value={line.quantity} limit={line.stock} disabled={busy || line.stock === 0}
        label={'Cantidad de ' + line.name} onChange={(quantity) => setQuantity(line.productId, quantity)} />
      <div className="cart-item-actions">
        {line.state === 'available' && <strong>{money(line.subtotalCents)}</strong>}
        <button type="button" className="icon-button" aria-label={'Quitar ' + line.name} disabled={busy}
          onClick={() => remove(line.productId)}><Trash2 size={17} /></button>
      </div>
    </article>
  );
}

export function CartPage() {
  useTitle('Carrito');
  const { cart, loading, error, refresh } = useCart();
  useEffect(() => { refresh(); }, [refresh]);
  const needsAdjustment = cart.lines.some((item) => item.state !== 'available');

  return (
    <div className="container page-section">
      <div className="page-heading"><h1>Tu carrito</h1></div>
      {loading && <Loading label="Cargando carrito…" />}
      {!loading && !!error && <ErrorState error={error} retry={refresh} />}
      {!loading && !error && (cart.lines.length === 0 ? (
        <EmptyState title="Tu carrito está vacío">
          <Link className="button button--primary" to="/productos">Explorar productos</Link>
        </EmptyState>
      ) : (
        <div className="cart-layout">
          <div className="cart-items">{cart.lines.map((line) => <CartItem key={line.productId} line={line} />)}</div>
          <aside className="cart-summary" aria-labelledby="summary-heading">
            <h2 id="summary-heading">Resumen</h2>
            <p><span>Artículos en el carrito</span><span>{cart.itemCount}</span></p>
            <div className="cart-total"><span>Subtotal de productos</span><strong>{money(cart.subtotalCents)}</strong></div>
            {needsAdjustment && <p className="cart-summary-note">El subtotal suma las líneas con stock suficiente.</p>}
            <Link className="button button--outline" to="/productos">Seguir explorando</Link>
          </aside>
        </div>
      ))}
    </div>
  );
}

export function MissingPage() {
  useTitle('Página no encontrada');
  return (
    <div className="container page-section">
      <EmptyState title="Página no encontrada"><Link className="button button--primary" to="/">Volver al inicio</Link></EmptyState>
    </div>
  );
}
