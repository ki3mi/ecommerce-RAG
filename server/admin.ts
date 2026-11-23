import { Router } from 'express';
import type { Knex } from 'knex';
import { z } from 'zod';
import type { Dashboard } from '../shared/contracts.js';
import { adminAuthentication } from './auth.js';
import {
  adminFilters, getAdminProduct, identifier, listAdminProducts, listCategories, numericId, priceCents, productStatus, stockUnits,
} from './catalog.js';
import { adminChatRoutes } from './chat.js';
import { ApiError, validate } from './http.js';

const categoryInput = z.object({ name: z.string().trim().min(2).max(80) });
const localPhoto = /^\/images\/[a-zA-Z0-9][a-zA-Z0-9_-]*\.(?:avif|webp|png|jpe?g)$/;
const externalPhoto = z.url({ protocol: /^https$/ });
const imageUrl = z.string().trim().max(1024).refine((value) => (
  localPhoto.test(value) || externalPhoto.safeParse(value).success
));
const productInput = z.object({
  name: z.string().trim().min(2).max(120),
  brand: z.string().trim().min(1).max(80),
  sku: z.string().trim().toUpperCase().regex(/^[A-Z0-9][A-Z0-9_-]{1,47}$/),
  categoryId: numericId,
  description: z.string().trim().min(1).max(4_000),
  specifications: z.array(z.object({
    name: z.string().trim().min(1).max(80),
    value: z.string().trim().min(1).max(300),
  })).max(24),
  imageUrl,
  priceCents,
  stock: stockUnits,
  featured: z.boolean(),
});

function slugFor(text: string) {
  return text.normalize('NFD').replace(/\p{Mark}/gu, '').toLowerCase()
    .replace(/[^\p{Letter}\p{Number}]+/gu, '-').replace(/^-|-$/g, '');
}

function productValues(input: z.output<typeof productInput>) {
  return {
    name: input.name,
    brand: input.brand,
    sku: input.sku,
    category_id: input.categoryId,
    description: input.description,
    specifications: JSON.stringify(input.specifications),
    image_url: input.imageUrl,
    price_cents: input.priceCents,
    stock: input.stock,
    featured: input.featured,
    updated_at: new Date(),
  };
}

async function readDashboard(db: Knex): Promise<Dashboard> {
  return db.transaction(async (transaction) => {
    const published = transaction('products').where('status', 'published');
    const categoryCounts = published.clone()
      .select('category_id').count({ products: '*' }).sum({ units: 'stock' })
      .groupBy('category_id').as('p');
    const categories = await transaction('categories as c')
      .leftJoin(categoryCounts, 'p.category_id', 'c.id')
      .select('c.id', 'c.name', 'p.products', 'p.units')
      .orderBy('c.name');
    const soldOut = await published.clone().where('stock', 0).select('id', 'name', 'sku').orderBy('name');
    const lowStock = await published.clone().whereBetween('stock', [1, 5])
      .select('id', 'name', 'sku', 'stock').orderBy(['stock', 'name']);
    const activeCarts = await transaction('carts as c')
      .where('c.expires_at', '>', new Date())
      .whereExists(transaction('cart_items as i').select(transaction.raw('1'))
        .whereRaw('?? = ??', ['i.cart_id', 'c.id']))
      .count({ count: 'c.id' }).first();

    const inventory = categories.map((row) => ({
      id: row.id, name: row.name, products: Number(row.products ?? 0), units: Number(row.units ?? 0),
    }));

    return {
      publishedProducts: inventory.reduce((total, row) => total + row.products, 0),
      availableUnits: inventory.reduce((total, row) => total + row.units, 0),
      outOfStock: soldOut.length,
      activeCarts: Number(activeCarts?.count ?? 0),
      categories: inventory,
      lowStock,
      soldOut,
    };
  });
}

export function adminRoutes(db: Knex, secure: boolean) {
  const router = Router();
  router.use(adminAuthentication(db, secure));
  router.use('/chat', adminChatRoutes(db));

  router.get('/dashboard', async (_request, response) => {
    response.json(await readDashboard(db));
  });

  router.get('/products', async (request, response) => {
    response.json(await listAdminProducts(db, validate(adminFilters, request.query)));
  });
  router.get('/products/:id', async (request, response) => {
    response.json(await getAdminProduct(db, validate(identifier, request.params.id)));
  });
  router.post('/products', async (request, response) => {
    const input = validate(productInput.safeExtend({ status: productStatus.default('published') }), request.body);
    const slug = (slugFor(input.name).slice(0, 108) || 'producto') + '-' + slugFor(input.sku);
    const [id] = await db('products').insert({ ...productValues(input), slug, status: input.status });
    response.status(201).json(await getAdminProduct(db, id));
  });
  router.put('/products/:id', async (request, response) => {
    const id = validate(identifier, request.params.id);
    const input = validate(productInput, request.body);
    await db('products').where('id', id).update(productValues(input));
    response.json(await getAdminProduct(db, id));
  });
  router.patch('/products/:id/status', async (request, response) => {
    const id = validate(identifier, request.params.id);
    const { status } = validate(z.object({ status: productStatus }), request.body);
    await db('products').where('id', id).update({ status, updated_at: new Date() });
    response.json(await getAdminProduct(db, id));
  });

  router.get('/categories', async (_request, response) => {
    response.json(await listCategories(db, true));
  });
  router.post('/categories', async (request, response) => {
    const { name } = validate(categoryInput, request.body);
    const slug = slugFor(name);
    if (!slug) throw new ApiError(400, 'INVALID_NAME', 'Escribe un nombre con letras o números.');
    const [id] = await db('categories').insert({ name, slug });
    response.status(201).json({ id, name, slug, productCount: 0 });
  });
  router.put('/categories/:id', async (request, response) => {
    const id = validate(identifier, request.params.id);
    const { name } = validate(categoryInput, request.body);
    await db('categories').where('id', id).update({ name });
    const category = (await listCategories(db, true)).find((item) => item.id === id);
    if (!category) throw new ApiError(404, 'CATEGORY_NOT_FOUND', 'No se encontró la categoría.');
    response.json(category);
  });
  router.delete('/categories/:id', async (request, response) => {
    const id = validate(identifier, request.params.id);
    const deleted = await db('categories').where('id', id).delete();
    if (!deleted) throw new ApiError(404, 'CATEGORY_NOT_FOUND', 'No se encontró la categoría.');
    response.status(204).end();
  });

  return router;
}
