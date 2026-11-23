import assert from 'node:assert/strict';
import { randomBytes } from 'node:crypto';
import { after, before, test } from 'node:test';
import request from 'supertest';
import type { ChatReply } from '../shared/chat.js';
import type { AdminProduct, Cart, Dashboard, Product, ProductPage } from '../shared/contracts.js';
import { createApp } from '../server/app.js';
import { passwordHash } from '../server/auth.js';
import { readConfig } from '../server/config.js';
import { migrateDatabase, openDatabase } from '../server/database.js';
import { seedCatalog } from '../server/seed.js';

const config = readConfig();
if (config.testPort === config.database.port || config.database.database === 'nodo_test') {
  throw new Error('Las pruebas requieren el servicio mysql-test en un puerto separado.');
}

const db = openDatabase({ ...config.database, host: '127.0.0.1', port: config.testPort, database: 'nodo_test' });
const origin = 'http://127.0.0.1:5173';
const app = createApp({ db, allowedOrigins: new Set([origin]), secureCookies: false });
const email = 'prueba@nodo.local';
const password = randomBytes(20).toString('hex');

before(async () => {
  await migrateDatabase(db);
  await db.transaction(async (transaction) => {
    for (const table of ['admin_sessions', 'admin_users', 'cart_items', 'carts', 'demo_product_sales', 'products', 'categories']) {
      await transaction(table).delete();
    }
  });
  await seedCatalog(db);
  await seedCatalog(db);
  await db('admin_users').insert({ email, password_hash: await passwordHash(password), role: 'admin' });
});

after(async () => {
  await db.destroy();
});

test('el catálogo usa SKU, marca, categoría, precio y disponibilidad actuales', async () => {
  await request(app).get('/api/health').expect(200);
  const all = await request(app).get('/api/products').expect(200);
  assert.equal((all.body as ProductPage).total, 8);

  const exact = await request(app).get('/api/products').query({
    sku: 'SKU-105', category: 'computacion', available: 'true', maxPriceCents: 250_000,
  }).expect(200);
  const [atlas] = (exact.body as ProductPage).items;
  assert.equal(atlas.slug, 'atlas-14');
  assert.equal(atlas.currency, 'PEN');
  assert.equal(atlas.priceCents, 229_990);
  assert.ok(atlas.specifications.some(({ name, value }) => name === 'Memoria' && value.includes('16 GB')));
  const search = await request(app).get('/api/products').query({ q: 'forma', available: 'false' }).expect(200);
  assert.deepEqual((search.body as ProductPage).items.map(({ sku }) => sku), ['SKU-202']);
  await request(app).get('/api/products').query({ minPriceCents: 50, maxPriceCents: 10 }).expect(400);
});

test('las mutaciones exigen origen válido y el panel exige sesión administrativa', async () => {
  await request(app).get('/api/admin/dashboard').expect(401);
  await request(app).post('/api/admin/session').send({ email, password }).expect(403);
  await request(app).post('/api/admin/session').set('Origin', 'https://otro.example')
    .send({ email, password }).expect(403);
  await request(app).post('/api/admin/session').set('Origin', origin)
    .send({ email, password: 'incorrecta' }).expect(401);
});

test('el carrito mantiene cantidades, relee precios y stock, y alimenta el dashboard', async () => {
  const product = (await request(app).get('/api/products/atlas-14').expect(200)).body as Product;
  const soldOut = (await request(app).get('/api/products/onda-mini').expect(200)).body as Product;
  const guest = request.agent(app);
  const created = await guest.post('/api/cart/items').set('Origin', origin)
    .send({ productId: product.id, quantity: 2 }).expect(200);
  assert.equal((created.body as Cart).subtotalCents, product.priceCents * 2);
  assert.match(String(created.headers['set-cookie']), /HttpOnly/);
  const otherGuest = await request(app).get('/api/cart').expect(200);
  assert.equal((otherGuest.body as Cart).itemCount, 0);
  await guest.post('/api/cart/items').set('Origin', origin).send({ productId: soldOut.id }).expect(409);

  await Promise.all([
    guest.post('/api/cart/items').set('Origin', origin).send({ productId: product.id }).expect(200),
    guest.post('/api/cart/items').set('Origin', origin).send({ productId: product.id }).expect(200),
  ]);
  const reloaded = await guest.get('/api/cart').expect(200);
  assert.equal((reloaded.body as Cart).itemCount, 4);

  const admin = request.agent(app);
  await admin.post('/api/admin/session').set('Origin', origin).send({ email, password }).expect(200);
  const initialDashboard = (await admin.get('/api/admin/dashboard').expect(200)).body as Dashboard;
  assert.equal(initialDashboard.publishedProducts, 8);
  assert.equal(initialDashboard.availableUnits, 68);
  assert.equal(initialDashboard.outOfStock, 1);
  assert.equal(initialDashboard.activeCarts, 1);
  assert.deepEqual(initialDashboard.lowStock.map(({ stock }) => stock), [3, 4]);

  const newPrice = product.priceCents + 990;
  const changed = {
    name: product.name,
    brand: product.brand,
    sku: product.sku,
    description: product.description,
    categoryId: product.category.id,
    imageUrl: product.imageUrl,
    specifications: product.specifications,
    featured: product.featured,
    priceCents: newPrice,
    stock: 2,
  };
  await admin.put('/api/admin/products/' + product.id).set('Origin', origin).send(changed).expect(200);
  const repriced = (await guest.get('/api/cart').expect(200)).body as Cart;
  assert.equal(repriced.lines[0].priceCents, newPrice);
  assert.equal(repriced.lines[0].state, 'limited');
  assert.equal(repriced.subtotalCents, 0);
  const fixed = await guest.put('/api/cart/items/' + product.id).set('Origin', origin)
    .send({ quantity: 2 }).expect(200);
  assert.equal((fixed.body as Cart).subtotalCents, newPrice * 2);

  await admin.put('/api/admin/products/' + product.id).set('Origin', origin)
    .send({ ...changed, stock: 0 }).expect(200);
  const unavailable = (await guest.get('/api/cart').expect(200)).body as Cart;
  assert.equal(unavailable.lines[0].state, 'unavailable');
  assert.equal(unavailable.subtotalCents, 0);
  const publicProduct = (await request(app).get('/api/products/atlas-14').expect(200)).body as Product;
  assert.equal(publicProduct.priceCents, newPrice);
  assert.equal(publicProduct.available, false);
  await guest.delete('/api/cart/items/' + product.id).set('Origin', origin).expect(200);
  const dashboard = (await admin.get('/api/admin/dashboard').expect(200)).body as Dashboard;
  assert.equal(dashboard.outOfStock, 2);
  assert.equal(dashboard.activeCarts, 0);
});

test('el administrador puede crear categorías y productos, archivarlos y cerrar sesión', async () => {
  const admin = request.agent(app);
  await admin.post('/api/admin/session').set('Origin', origin).send({ email, password }).expect(200);
  const category = await admin.post('/api/admin/categories').set('Origin', origin).send({ name: 'Pruebas' }).expect(201);
  await admin.put('/api/admin/categories/' + category.body.id).set('Origin', origin)
    .send({ name: 'Pruebas del catálogo' }).expect(200);
  const input = {
    name: 'Producto de prueba', sku: 'SKU-TEST', brand: 'Nodo', categoryId: category.body.id,
    priceCents: 8_000, stock: 5, description: 'Descripción de prueba', imageUrl: '/images/arc-7.jpg',
    featured: true, specifications: [{ name: 'Material', value: 'Aluminio' }],
  };
  const created = (await admin.post('/api/admin/products').set('Origin', origin).send(input).expect(201)).body as AdminProduct;
  await admin.post('/api/admin/products').set('Origin', origin).send(input).expect(409);
  await admin.delete('/api/admin/categories/' + category.body.id).set('Origin', origin).expect(409);
  await request(app).get('/api/products/' + created.slug).expect(200);
  await admin.patch('/api/admin/products/' + created.id + '/status').set('Origin', origin)
    .send({ status: 'archived' }).expect(200);
  await request(app).get('/api/products/' + created.slug).expect(404);
  const restored = await admin.patch('/api/admin/products/' + created.id + '/status').set('Origin', origin)
    .send({ status: 'published' }).expect(200);
  assert.equal(restored.body.id, created.id);

  const temporary = await admin.post('/api/admin/categories').set('Origin', origin)
    .send({ name: 'Categoría temporal' }).expect(201);
  await admin.delete('/api/admin/categories/' + temporary.body.id).set('Origin', origin).expect(204);
  await admin.delete('/api/admin/session').set('Origin', origin).expect(204);
  await admin.get('/api/admin/dashboard').expect(401);
});

test('los intentos fallidos de inicio de sesión activan el límite', async () => {
  const limitedApp = createApp({ db, allowedOrigins: new Set([origin]), secureCookies: false });
  for (let attempt = 0; attempt < 8; attempt += 1) {
    await request(limitedApp).post('/api/admin/session').set('Origin', origin)
      .send({ email, password: 'incorrecta' }).expect(401);
  }
  await request(limitedApp).post('/api/admin/session').set('Origin', origin)
    .send({ email, password }).expect(429);
});

test('el ranking público y el resumen administrativo consultan las ventas simuladas de MySQL', async () => {
  const publicChat = '/api/chat/demo';
  const adminChat = '/api/admin/chat/demo';
  await request(app).get(adminChat).query({ view: 'sales-summary' }).expect(401);
  await request(app).get(publicChat).query({ view: 'product-stats' }).expect(400);

  const ranking = await request(app).get(publicChat).query({ view: 'top-sellers' }).expect(200);
  const initial = ranking.body as Extract<ChatReply, { kind: 'shop-top-sellers' }>;
  assert.deepEqual(initial.products.map(({ sku }) => sku), ['SKU-201', 'SKU-301', 'SKU-105']);

  const admin = request.agent(app);
  await admin.post('/api/admin/session').set('Origin', origin).send({ email, password }).expect(200);
  const summary = await admin.get(adminChat).query({ view: 'sales-summary' }).expect(200);
  assert.equal(summary.body.leader.sku, 'SKU-201');
  assert.equal(summary.body.productCount, 3);
  assert.equal(summary.body.totalUnitsSold, 288);

  const hub = await db<{ id: number; stock: number }>('products').select('id', 'stock').where('sku', 'SKU-401').first();
  assert.ok(hub);
  try {
    await db('demo_product_sales').where('product_id', hub.id).update({ units_sold: 260 });
    await db('products').where('id', hub.id).update({ stock: 1 });
    const updated = await request(app).get(publicChat).query({ view: 'top-sellers' }).expect(200);
    assert.equal(updated.body.products[0].sku, 'SKU-401');
    assert.equal(updated.body.products[0].stock, 1);

    const detailedRanking = await admin.get(adminChat).query({ view: 'top-sellers' }).expect(200);
    assert.deepEqual(detailedRanking.body.products.map(({ unitsSold }: { unitsSold: number }) => unitsSold), [260, 118, 96]);
    const lowStock = (await admin.get(adminChat).query({ view: 'low-stock' }).expect(200))
      .body as Extract<ChatReply, { kind: 'low-stock' }>;
    assert.equal(lowStock.products[0].stock, 0);
    assert.ok(lowStock.products.some(({ id, stock }) => id === hub.id && stock === 1));
  } finally {
    await db('demo_product_sales').where('product_id', hub.id).update({ units_sold: 49 });
    await db('products').where('id', hub.id).update({ stock: hub.stock });
  }
});

test('las recomendaciones priorizan existencias y ambos chats evitan repetir con alternativas', async () => {
  const publicChat = '/api/chat/demo';
  const shop = await request(app).get(publicChat).query({ view: 'recommendation' }).expect(200);
  assert.ok(shop.body.product.stock > 0);
  const next = await request(app).get(publicChat).query({
    view: 'recommendation', previousProductId: shop.body.product.id,
  }).expect(200);
  assert.ok(next.body.product.stock > 0);
  assert.notEqual(next.body.product.id, shop.body.product.id);
  await request(app).get(publicChat).query({ view: 'recommendation', previousProductId: '0' }).expect(400);

  const admin = request.agent(app);
  await admin.post('/api/admin/session').set('Origin', origin).send({ email, password }).expect(200);
  const stats = await admin.get('/api/admin/chat/demo').query({ view: 'product-stats' }).expect(200);
  const another = await admin.get('/api/admin/chat/demo').query({
    view: 'product-stats', previousProductId: stats.body.product.id,
  }).expect(200);
  assert.notEqual(another.body.product.id, stats.body.product.id);
  const sale = await db('demo_product_sales').where('product_id', another.body.product.id).first();
  assert.equal(another.body.product.unitsSold, sale?.units_sold ?? 0);
});

test('los chats responden con datos vacíos o el único producto publicado según el catálogo', async () => {
  const publicChat = '/api/chat/demo';
  const adminChat = '/api/admin/chat/demo';
  const admin = request.agent(app);
  await admin.post('/api/admin/session').set('Origin', origin).send({ email, password }).expect(200);
  const published = await db<{ id: number; sku: string; stock: number }>('products')
    .where('status', 'published').select('id', 'sku', 'stock');
  const speaker = published.find(({ sku }) => sku === 'SKU-202');
  assert.ok(speaker);

  try {
    await db('products').where('status', 'published').update({ status: 'archived' });
    await request(app).get(publicChat).query({ view: 'top-sellers' })
      .expect(200, { kind: 'shop-top-sellers', products: [] });
    await request(app).get(publicChat).query({ view: 'recommendation' })
      .expect(200, { kind: 'recommendation', product: null });
    await admin.get(adminChat).query({ view: 'sales-summary' })
      .expect(200, { kind: 'sales-summary', leader: null, productCount: 0, totalUnitsSold: 0 });
    await admin.get(adminChat).query({ view: 'low-stock' }).expect(200, { kind: 'low-stock', products: [] });
    await admin.get(adminChat).query({ view: 'product-stats' }).expect(200, { kind: 'product-stats', product: null });

    await db('products').where('id', speaker.id).update({ status: 'published' });
    const only = await request(app).get(publicChat).query({
      view: 'recommendation', previousProductId: speaker.id,
    }).expect(200);
    assert.equal(only.body.product.id, speaker.id);
    assert.equal(only.body.product.stock, 0);
    const onlyStats = await admin.get(adminChat).query({
      view: 'product-stats', previousProductId: speaker.id,
    }).expect(200);
    assert.equal(onlyStats.body.product.id, speaker.id);
  } finally {
    await db('products').whereIn('id', published.map(({ id }) => id)).update({ status: 'published' });
  }
});
