import {
  Boxes, ChartNoAxesColumn, CircleAlert, Edit3, FolderOpen, LayoutDashboard,
  LogOut, Package, Plus, RefreshCw, Search, ShoppingBag, Trash2,
} from 'lucide-react';
import { type FormEvent, useEffect, useRef, useState } from 'react';
import { Link, NavLink, Outlet, useNavigate, useParams } from 'react-router-dom';
import type {
  AdminProduct, AdminUser, Category, Dashboard, ProductPage, ProductStatus, Specification,
} from '../shared/contracts.js';
import { api, errorMessage, money, RequestError, useResource } from './api.js';
import { ChatWidget } from './chat.js';
import { Brand, EmptyState, ErrorState, Loading, Pagination, ProductImage, useTitle } from './ui.js';

function Login({ onLogin }: { onLogin: (admin: AdminUser) => void }) {
  useTitle('Administración');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');

  async function signIn(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');
    setPending(true);
    const fields = new FormData(event.currentTarget);
    try {
      onLogin(await api<AdminUser>('/admin/session', {
        method: 'POST',
        body: JSON.stringify({ email: fields.get('email'), password: fields.get('password') }),
      }));
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setPending(false);
    }
  }

  return (
    <main className="login-page">
      <div className="login-card">
        <Brand />
        <h1>Administración</h1>
        <p>Inicia sesión para gestionar la tienda.</p>
        <form className="form-stack" onSubmit={signIn}>
          <label>Correo electrónico<input type="email" name="email" autoComplete="username" required /></label>
          <label>Contraseña<input type="password" name="password" autoComplete="current-password" required maxLength={128} /></label>
          {error && <p className="form-error" role="alert">{error}</p>}
          <button className="button button--primary" type="submit" disabled={pending}>
            {pending ? 'Ingresando…' : 'Iniciar sesión'}
          </button>
        </form>
        <Link className="button button--text" to="/">Volver a la tienda</Link>
      </div>
    </main>
  );
}

export function AdminLayout() {
  const session = useResource<AdminUser>('/admin/session');
  const [current, setCurrent] = useState<AdminUser | null>();
  const [logoutError, setLogoutError] = useState('');
  const [ending, setEnding] = useState(false);

  useEffect(() => {
    const expire = () => setCurrent(null);
    window.addEventListener('nodo:admin-session-expired', expire);
    return () => window.removeEventListener('nodo:admin-session-expired', expire);
  }, []);

  if (current === undefined && session.result.state === 'loading') {
    return <main className="login-page"><Loading label="Verificando acceso…" /></main>;
  }
  if (current === undefined && session.result.state === 'error' &&
    !(session.result.error instanceof RequestError && session.result.error.status === 401)) {
    return <main className="login-page"><ErrorState error={session.result.error} retry={session.refresh} /></main>;
  }

  const admin = current === undefined
    ? session.result.state === 'ready' ? session.result.data : null
    : current;
  if (!admin) return <Login onLogin={setCurrent} />;

  async function signOut() {
    setEnding(true);
    setLogoutError('');
    try {
      await api<void>('/admin/session', { method: 'DELETE' });
      setCurrent(null);
    } catch (failure) {
      if (failure instanceof RequestError && failure.status === 401) setCurrent(null);
      else setLogoutError(errorMessage(failure));
    } finally {
      setEnding(false);
    }
  }

  return (
    <div className="admin-layout">
      <a className="skip-link" href="#admin-content">Saltar al contenido</a>
      <aside className="admin-sidebar">
        <Brand />
        <nav aria-label="Administración">
          <NavLink to="/admin" end><LayoutDashboard size={19} aria-hidden="true" /> Resumen</NavLink>
          <NavLink to="/admin/productos"><Package size={19} aria-hidden="true" /> Productos</NavLink>
          <NavLink to="/admin/categorias"><FolderOpen size={19} aria-hidden="true" /> Categorías</NavLink>
        </nav>
        <Link to="/" className="admin-store-link"><ShoppingBag size={18} aria-hidden="true" /> Ver tienda</Link>
      </aside>
      <div className="admin-body">
        <header className="admin-topbar">
          <span>Panel de administración</span>
          <div><span className="admin-email">{admin.email}</span>
            <button className="button button--outline button--small" type="button" onClick={signOut} disabled={ending}>
              <LogOut size={16} aria-hidden="true" /> Salir
            </button>
          </div>
        </header>
        <main className="admin-content" id="admin-content" tabIndex={-1}>
          {logoutError && <p className="form-error" role="alert">{logoutError}</p>}
          <Outlet />
        </main>
      </div>
      <ChatWidget audience="admin" />
    </div>
  );
}

export function DashboardPage() {
  useTitle('Resumen de tienda');
  const { result, refresh } = useResource<Dashboard>('/admin/dashboard');

  return (
    <>
      <div className="page-heading admin-heading">
        <h1>Resumen de tienda</h1>
        <button className="button button--outline" type="button" onClick={refresh} disabled={result.state === 'loading'}>
          <RefreshCw size={16} aria-hidden="true" /> Actualizar
        </button>
      </div>
      {result.state === 'loading' && <Loading label="Cargando estadísticas…" />}
      {result.state === 'error' && <ErrorState error={result.error} retry={refresh} />}
      {result.state === 'ready' && <DashboardContent data={result.data} />}
    </>
  );
}

function DashboardContent({ data }: { data: Dashboard }) {
  const maxInventory = Math.max(1, ...data.categories.map((category) => category.units));
  const metrics = [
    { label: 'Productos publicados', value: data.publishedProducts, icon: Package },
    { label: 'Unidades en stock', value: data.availableUnits, icon: Boxes },
    { label: 'Productos agotados', value: data.outOfStock, icon: CircleAlert },
    { label: 'Carritos activos', value: data.activeCarts, icon: ShoppingBag, period: 'Últimos 30 días' },
  ];

  return (
    <>
      <div className="metric-grid">
        {metrics.map(({ label, value, icon: Icon, period }) => (
          <article key={label} className="metric-card">
            <span className="metric-icon"><Icon size={21} strokeWidth={1.8} aria-hidden="true" /></span>
            <span className="metric-label">{label}</span><strong>{value}</strong>
            {period && <span className="metric-period">{period}</span>}
          </article>
        ))}
      </div>
      <div className="dashboard-grid">
        <section className="panel inventory-panel">
          <h2><ChartNoAxesColumn size={21} aria-hidden="true" /> Inventario por categoría</h2>
          {data.categories.length ? (
            <div className="inventory-chart">
              {data.categories.map((category) => (
                <div key={category.id} className="inventory-row">
                  <div><strong>{category.name}</strong><span>{category.units} unidades · {category.products} productos</span></div>
                  <meter aria-label={category.name + ', unidades en inventario'} min={0} max={maxInventory} value={category.units} />
                </div>
              ))}
            </div>
          ) : <p className="panel-empty">Crea una categoría para empezar a organizar el inventario.</p>}
        </section>
        <section className="panel inventory-panel">
          <h2>Stock bajo</h2>
          {data.lowStock.length ? (
            <ul className="stock-list">
              {data.lowStock.map((product) => (
                <li key={product.id}>
                  <Link to={'/admin/productos/' + product.id}>{product.name}<small>{product.sku}</small></Link>
                  <span className="status status--warning">{product.stock} {product.stock === 1 ? 'unidad' : 'unidades'}</span>
                </li>
              ))}
            </ul>
          ) : <p className="panel-empty">Los productos con 1 a 5 unidades aparecerán aquí.</p>}
        </section>
        <section className="panel inventory-panel">
          <h2>Agotados</h2>
          {data.soldOut.length ? (
            <ul className="stock-list">
              {data.soldOut.map((product) => (
                <li key={product.id}>
                  <Link to={'/admin/productos/' + product.id}>{product.name}<small>{product.sku}</small></Link>
                  <span className="status status--neutral">Agotado</span>
                </li>
              ))}
            </ul>
          ) : <p className="panel-empty">Todos los productos publicados tienen existencias.</p>}
        </section>
      </div>
    </>
  );
}

export function AdminProductsPage() {
  useTitle('Gestionar productos');
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(1);
  const [updating, setUpdating] = useState<number>();
  const [error, setError] = useState('');
  const filters = new URLSearchParams({ q: query, page: String(page), sort: 'newest' });
  if (status) filters.set('status', status);
  const { result, refresh } = useResource<ProductPage<AdminProduct>>('/admin/products?' + filters.toString());

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setQuery(String(new FormData(event.currentTarget).get('q') ?? '').trim());
    setPage(1);
  }

  async function changeStatus(product: AdminProduct) {
    const next: ProductStatus = product.status === 'published' ? 'archived' : 'published';
    setUpdating(product.id);
    setError('');
    try {
      await api('/admin/products/' + product.id + '/status', { method: 'PATCH', body: JSON.stringify({ status: next }) });
      refresh();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setUpdating(undefined);
    }
  }

  return (
    <>
      <div className="page-heading admin-heading">
        <h1>Productos</h1>
        <Link className="button button--primary" to="/admin/productos/nuevo"><Plus size={18} aria-hidden="true" /> Nuevo producto</Link>
      </div>
      <div className="admin-toolbar">
        <form className="search-form" onSubmit={search} role="search">
          <div className="search-field"><Search size={19} aria-hidden="true" />
            <input type="search" name="q" maxLength={120} placeholder="Nombre, marca o SKU" aria-label="Buscar productos" />
          </div>
          <button className="button button--outline" type="submit">Buscar</button>
        </form>
        <select aria-label="Estado del producto" value={status} onChange={(event) => {
          setStatus(event.target.value);
          setPage(1);
        }}>
          <option value="">Todos los estados</option><option value="published">Publicados</option><option value="archived">Archivados</option>
        </select>
      </div>
      {error && <p className="form-error" role="alert">{error}</p>}
      {result.state === 'loading' && <Loading label="Cargando productos…" />}
      {result.state === 'error' && <ErrorState error={result.error} retry={refresh} />}
      {result.state === 'ready' && (
        <>
          {result.data.items.length === 0 ? <EmptyState title="No hay productos en esta vista" /> : (
            <div className="table-panel">
              <table className="admin-table">
                <thead><tr><th>Producto</th><th>Categoría</th><th>Precio</th><th>Stock</th><th>Estado</th><th>Acciones</th></tr></thead>
                <tbody>
                  {result.data.items.map((product) => (
                    <tr key={product.id}>
                      <td>
                        <Link className="table-product" to={'/admin/productos/' + product.id}>
                          <div className="table-photo"><ProductImage source={product.imageUrl} name={product.name} /></div>
                          <span><strong>{product.name}</strong><small>{product.sku}{product.featured ? ' · Destacado' : ''}</small></span>
                        </Link>
                      </td>
                      <td>{product.category.name}</td><td className="nowrap">{money(product.priceCents)}</td><td>{product.stock}</td>
                      <td><span className={'status status--' + (product.status === 'published' ? 'positive' : 'neutral')}>
                        {product.status === 'published' ? 'Publicado' : 'Archivado'}
                      </span></td>
                      <td><div className="table-actions">
                        <Link className="icon-button" title="Editar" aria-label={'Editar ' + product.name}
                          to={'/admin/productos/' + product.id}><Edit3 size={17} /></Link>
                        <button className="button button--small button--outline" type="button" disabled={updating !== undefined}
                          onClick={() => changeStatus(product)}>
                          {product.status === 'published' ? 'Archivar' : 'Publicar'}
                        </button>
                      </div></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <Pagination {...result.data} onPage={setPage} />
        </>
      )}
    </>
  );
}

export function EditProductPage() {
  const { id } = useParams();
  useTitle('Editar producto');
  const { result, refresh } = useResource<AdminProduct>('/admin/products/' + id);
  if (result.state === 'loading') return <Loading label="Cargando producto…" />;
  if (result.state === 'error') return <ErrorState error={result.error} retry={refresh} />;
  return <ProductEditor key={result.data.id} product={result.data} />;
}

export function NewProductPage() {
  useTitle('Nuevo producto');
  return <ProductEditor />;
}

function ProductEditor({ product }: { product?: AdminProduct }) {
  const categories = useResource<Category[]>('/admin/categories');

  return (
    <>
      <div className="page-heading admin-heading">
        <h1>{product ? 'Editar producto' : 'Nuevo producto'}</h1>
        <Link className="button button--outline" to="/admin/productos">Volver a productos</Link>
      </div>
      {categories.result.state === 'loading' && <Loading label="Cargando categorías…" />}
      {categories.result.state === 'error' && <ErrorState error={categories.result.error} retry={categories.refresh} />}
      {categories.result.state === 'ready' && (
        categories.result.data.length
          ? <ProductForm product={product} categories={categories.result.data} />
          : <EmptyState title="Crea una categoría para guardar tu primer producto">
            <Link className="button button--primary" to="/admin/categorias">Gestionar categorías</Link>
          </EmptyState>
      )}
    </>
  );
}

interface EditableSpecification extends Specification { key: number }

function ProductForm({ product, categories }: { product?: AdminProduct; categories: Category[] }) {
  const navigate = useNavigate();
  const [specs, setSpecs] = useState<EditableSpecification[]>(
    () => product?.specifications.map((spec, key) => ({ ...spec, key })) ?? [],
  );
  const nextKey = useRef(specs.length);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');

  function replaceSpec(key: number, field: keyof Specification, value: string) {
    setSpecs((current) => current.map((spec) => spec.key === key ? { ...spec, [field]: value } : spec));
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError('');
    setPending(true);
    const fields = new FormData(event.currentTarget);
    const specifications = specs.map(({ name, value }) => ({ name: name.trim(), value: value.trim() }))
      .filter(({ name, value }) => name || value);

    try {
      await api<AdminProduct>(product ? '/admin/products/' + product.id : '/admin/products', {
        method: product ? 'PUT' : 'POST',
        body: JSON.stringify({
          name: fields.get('name'),
          brand: fields.get('brand'),
          sku: fields.get('sku'),
          categoryId: Number(fields.get('categoryId')),
          description: fields.get('description'),
          imageUrl: fields.get('imageUrl'),
          priceCents: Math.round(Number(fields.get('price')) * 100),
          stock: Number(fields.get('stock')),
          featured: fields.has('featured'),
          specifications,
          ...(product ? {} : { status: fields.get('status') }),
        }),
      });
      navigate('/admin/productos');
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setPending(false);
    }
  }

  return (
    <form className="product-editor" onSubmit={save}>
      <section className="panel form-stack">
        <h2>Información del producto</h2>
        <div className="field-grid">
          <label>Nombre<input name="name" required minLength={2} maxLength={120} defaultValue={product?.name} /></label>
          <label>Marca<input name="brand" required maxLength={80} defaultValue={product?.brand} /></label>
          <label>SKU<input name="sku" required maxLength={48} pattern="[A-Za-z0-9][A-Za-z0-9_\-]{1,47}" defaultValue={product?.sku} /></label>
          <label>Categoría<select name="categoryId" required defaultValue={product?.category.id ?? ''}>
            <option value="" disabled>Selecciona una categoría</option>
            {categories.map((category) => <option key={category.id} value={category.id}>{category.name}</option>)}
          </select></label>
        </div>
        <label>Descripción<textarea name="description" required maxLength={4000} rows={4} defaultValue={product?.description} /></label>
        <label>URL de la imagen<input name="imageUrl" required maxLength={1024}
          placeholder="https://… o /images/atlas-14.jpg" defaultValue={product?.imageUrl} /></label>
      </section>
      <section className="panel form-stack">
        <h2>Precio y disponibilidad</h2>
        <div className="field-grid">
          <label>Precio (S/)<input name="price" type="number" required min={0} max={1000000} step="0.01" inputMode="decimal"
            defaultValue={product ? (product.priceCents / 100).toFixed(2) : undefined} /></label>
          <label>Stock<input name="stock" type="number" required min={0} max={100000} step="1" defaultValue={product?.stock ?? 0} /></label>
          {!product && <label>Publicación<select name="status"><option value="published">Publicado</option><option value="archived">Archivado</option></select></label>}
        </div>
        <label className="checkbox-label"><input name="featured" type="checkbox" defaultChecked={product?.featured} /> Mostrar como destacado en el inicio</label>
      </section>
      <section className="panel form-stack">
        <div className="section-header">
          <h2>Ficha técnica</h2>
          <button type="button" className="button button--outline button--small" disabled={specs.length >= 24}
            onClick={() => {
              const key = nextKey.current++;
              setSpecs((current) => [...current, { key, name: '', value: '' }]);
            }}><Plus size={16} aria-hidden="true" /> Añadir característica</button>
        </div>
        {specs.map((spec) => (
          <div className="spec-input-row" key={spec.key}>
            <label>Característica<input value={spec.name} maxLength={80} required={!!spec.value.trim()}
              onChange={(event) => replaceSpec(spec.key, 'name', event.target.value)} /></label>
            <label>Valor<input value={spec.value} maxLength={300} required={!!spec.name.trim()}
              onChange={(event) => replaceSpec(spec.key, 'value', event.target.value)} /></label>
            <button type="button" className="icon-button" aria-label="Quitar característica"
              onClick={() => setSpecs((current) => current.filter(({ key }) => spec.key !== key))}><Trash2 size={17} /></button>
          </div>
        ))}
      </section>
      {error && <p className="form-error" role="alert">{error}</p>}
      <button className="button button--primary" type="submit" disabled={pending}>{pending ? 'Guardando…' : 'Guardar producto'}</button>
    </form>
  );
}

export function CategoriesPage() {
  useTitle('Gestionar categorías');
  const { result, refresh } = useResource<Category[]>('/admin/categories');
  const [editing, setEditing] = useState<Category>();
  const [name, setName] = useState('');
  const [pending, setPending] = useState(false);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState('');

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setError('');
    setSaved('');
    try {
      await api<Category>(editing ? '/admin/categories/' + editing.id : '/admin/categories', {
        method: editing ? 'PUT' : 'POST',
        body: JSON.stringify({ name }),
      });
      setEditing(undefined);
      setName('');
      setSaved('Categoría guardada.');
      refresh();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setPending(false);
    }
  }

  async function remove(category: Category) {
    if (!window.confirm('¿Eliminar la categoría «' + category.name + '»?')) return;
    setPending(true);
    setError('');
    setSaved('');
    try {
      await api<void>('/admin/categories/' + category.id, { method: 'DELETE' });
      if (editing?.id === category.id) {
        setName('');
        setEditing(undefined);
      }
      setSaved('Categoría eliminada.');
      refresh();
    } catch (failure) {
      setError(errorMessage(failure));
    } finally {
      setPending(false);
    }
  }

  return (
    <>
      <div className="page-heading admin-heading"><h1>Categorías</h1></div>
      <div className="category-admin-layout">
        <section className="panel form-stack">
          <h2>{editing ? 'Editar categoría' : 'Nueva categoría'}</h2>
          <form className="form-stack" onSubmit={save}>
            <label>Nombre<input name="name" required minLength={2} maxLength={80} value={name}
              onChange={(event) => setName(event.target.value)} /></label>
            <button className="button button--primary" type="submit" disabled={pending}>Guardar categoría</button>
            {editing && <button className="button button--text" type="button" onClick={() => {
              setName('');
              setEditing(undefined);
            }}>Cancelar edición</button>}
          </form>
          {error && <p className="form-error" role="alert">{error}</p>}
          {saved && <p className="form-success" role="status">{saved}</p>}
        </section>
        <section aria-label="Categorías registradas">
          {result.state === 'loading' && <Loading label="Cargando categorías…" />}
          {result.state === 'error' && <ErrorState error={result.error} retry={refresh} />}
          {result.state === 'ready' && (
            result.data.length === 0 ? <EmptyState title="Aún no hay categorías" /> : (
              <div className="table-panel">
                <table className="admin-table">
                  <thead><tr><th>Nombre</th><th>Productos asociados</th><th>Acciones</th></tr></thead>
                  <tbody>
                    {result.data.map((category) => (
                      <tr key={category.id}>
                        <td><strong>{category.name}</strong></td><td>{category.productCount}</td>
                        <td><div className="table-actions">
                          <button className="icon-button" type="button" title="Editar" aria-label={'Editar ' + category.name}
                            disabled={pending} onClick={() => {
                              setSaved('');
                              setError('');
                              setEditing(category);
                              setName(category.name);
                            }}><Edit3 size={18} /></button>
                          <button className="icon-button" type="button" aria-label={'Eliminar ' + category.name}
                            title={category.productCount ? 'Mueve los productos asociados para eliminar esta categoría' : 'Eliminar categoría'}
                            disabled={pending || category.productCount > 0} onClick={() => remove(category)}><Trash2 size={18} /></button>
                        </div></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )
          )}
        </section>
      </div>
    </>
  );
}
