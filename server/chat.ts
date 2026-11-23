import { Router } from 'express';
import type { Knex } from 'knex';
import { z } from 'zod';
import { ADMIN_CHAT_VIEWS, SHOP_CHAT_VIEWS, type ChatProduct, type ChatReply } from '../shared/chat.js';
import { CURRENCY } from '../shared/contracts.js';
import { identifier } from './catalog.js';
import { validate } from './http.js';

const shopQuery = z.object({
  view: z.enum(SHOP_CHAT_VIEWS),
  previousProductId: identifier.optional(),
});
const adminQuery = shopQuery.extend({ view: z.enum(ADMIN_CHAT_VIEWS) });

const productColumns = ['p.id', 'p.name', 'p.sku', 'p.slug', 'p.image_url', 'p.price_cents', 'p.stock'];
const rankingSize = 3;

interface ProductRow {
  id: number;
  name: string;
  sku: string;
  slug: string;
  image_url: string;
  price_cents: number;
  stock: number;
}

interface SaleRow extends ProductRow {
  units_sold: number;
}

function publishedProducts(db: Knex) {
  return db('products as p').where('p.status', 'published');
}

function toChatProduct(row: ProductRow): ChatProduct {
  return {
    id: row.id,
    name: row.name,
    sku: row.sku,
    slug: row.slug,
    imageUrl: row.image_url,
    priceCents: row.price_cents,
    currency: CURRENCY,
    stock: row.stock,
  };
}

async function bestSellers(db: Knex): Promise<SaleRow[]> {
  return publishedProducts(db)
    .join('demo_product_sales as s', 's.product_id', 'p.id')
    .where('s.units_sold', '>', 0)
    .select(...productColumns, 's.units_sold')
    .orderBy('s.units_sold', 'desc')
    .orderBy('p.id')
    .limit(rankingSize);
}

function randomProduct(db: Knex, previousProductId?: number, preferInStock = false) {
  const query = publishedProducts(db).select(...productColumns);
  if (preferInStock) query.orderByRaw('p.stock > 0 DESC');
  if (previousProductId !== undefined) query.orderByRaw('p.id = ? ASC', [previousProductId]);
  return query.orderByRaw('RAND()').first();
}

export function chatRoutes(db: Knex) {
  const router = Router();

  router.get('/demo', async (request, response) => {
    const { view, previousProductId } = validate(shopQuery, request.query);
    if (view === 'top-sellers') {
      const products = (await bestSellers(db)).map(toChatProduct);
      response.json({ kind: 'shop-top-sellers', products } satisfies ChatReply);
      return;
    }

    const row: ProductRow | undefined = await randomProduct(db, previousProductId, true);
    response.json({
      kind: 'recommendation',
      product: row ? toChatProduct(row) : null,
    } satisfies ChatReply);
  });

  return router;
}

export function adminChatRoutes(db: Knex) {
  const router = Router();

  router.get('/demo', async (request, response) => {
    const { view, previousProductId } = validate(adminQuery, request.query);

    if (view === 'low-stock') {
      const products = await publishedProducts(db).select('p.id', 'p.name', 'p.sku', 'p.stock')
        .orderBy('p.stock').orderBy('p.id').limit(rankingSize);
      response.json({ kind: 'low-stock', products } satisfies ChatReply);
      return;
    }

    if (view === 'product-stats') {
      const row: (ProductRow & { units_sold: number | null }) | undefined = await randomProduct(db, previousProductId)
        .leftJoin('demo_product_sales as s', 's.product_id', 'p.id').select('s.units_sold');
      response.json({
        kind: 'product-stats',
        product: row ? { ...toChatProduct(row), unitsSold: row.units_sold ?? 0 } : null,
      } satisfies ChatReply);
      return;
    }

    const products = (await bestSellers(db)).map(({ id, name, sku, units_sold }) => ({ id, name, sku, unitsSold: units_sold }));
    if (view === 'sales-summary') {
      response.json({
        kind: 'sales-summary',
        leader: products[0] ?? null,
        productCount: products.length,
        totalUnitsSold: products.reduce((total, product) => total + product.unitsSold, 0),
      } satisfies ChatReply);
      return;
    }

    response.json({ kind: 'admin-top-sellers', products } satisfies ChatReply);
  });

  return router;
}
