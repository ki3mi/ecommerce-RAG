import { Router } from 'express';
import type { Knex } from 'knex';
import { z } from 'zod';
import {
  CURRENCY,
  type AdminProduct,
  type Category,
  type Product,
  type ProductPage,
  type ProductStatus,
  type Specification,
} from '../shared/contracts.js';
import { ApiError, validate } from './http.js';

export const numericId = z.number().int().positive().max(4_294_967_295);
export const identifier = z.string().regex(/^\d+$/).transform(Number).pipe(numericId);
export const priceCents = z.number().int().nonnegative().max(100_000_000);
export const stockUnits = z.number().int().nonnegative().max(100_000);
export const productStatus = z.enum(['published', 'archived']);

export const catalogFilters = z.object({
  q: z.string().trim().max(120).optional(),
  sku: z.string().trim().min(1).max(48).optional(),
  category: z.string().trim().max(100).optional(),
  minPriceCents: z.string().regex(/^\d+$/).transform(Number).pipe(priceCents).optional(),
  maxPriceCents: z.string().regex(/^\d+$/).transform(Number).pipe(priceCents).optional(),
  available: z.enum(['true', 'false']).optional(),
  featured: z.enum(['true', 'false']).optional(),
  sort: z.enum(['featured', 'price-asc', 'price-desc', 'name', 'newest']).default('featured'),
  page: z.coerce.number().int().min(1).max(10_000).default(1),
  pageSize: z.coerce.number().int().min(1).max(48).default(12),
}).refine(
  (filters) => filters.minPriceCents === undefined || filters.maxPriceCents === undefined ||
    filters.minPriceCents <= filters.maxPriceCents,
  { path: ['maxPriceCents'], message: 'El máximo debe ser mayor o igual al mínimo.' },
);

export const adminFilters = catalogFilters.safeExtend({ status: productStatus.optional() });

export interface ProductRow {
  id: number;
  category_id: number;
  category_name: string;
  category_slug: string;
  slug: string;
  sku: string;
  name: string;
  brand: string;
  description: string;
  specifications: string | Specification[];
  image_url: string;
  price_cents: number;
  stock: number;
  featured: boolean | number;
  status: ProductStatus;
  updated_at: Date;
}

const sortColumns: Record<z.output<typeof catalogFilters>['sort'], { column: string; order: 'asc' | 'desc' }[]> = {
  featured: [{ column: 'p.featured', order: 'desc' }, { column: 'p.created_at', order: 'desc' }],
  'price-asc': [{ column: 'p.price_cents', order: 'asc' }],
  'price-desc': [{ column: 'p.price_cents', order: 'desc' }],
  name: [{ column: 'p.name', order: 'asc' }],
  newest: [{ column: 'p.created_at', order: 'desc' }],
};

function toProduct(row: ProductRow): Product {
  return {
    id: row.id,
    slug: row.slug,
    sku: row.sku,
    name: row.name,
    brand: row.brand,
    category: { id: row.category_id, name: row.category_name, slug: row.category_slug },
    description: row.description,
    specifications: typeof row.specifications === 'string'
      ? JSON.parse(row.specifications) as Specification[]
      : row.specifications,
    imageUrl: row.image_url,
    priceCents: row.price_cents,
    currency: CURRENCY,
    stock: row.stock,
    available: row.stock > 0,
    featured: Boolean(row.featured),
    updatedAt: new Date(row.updated_at).toISOString(),
  };
}

function asAdminProduct(row: ProductRow): AdminProduct {
  return { ...toProduct(row), status: row.status };
}

function productQuery(db: Knex) {
  return db<ProductRow>('products as p')
    .join('categories as c', 'c.id', 'p.category_id')
    .select('p.*', 'c.name as category_name', 'c.slug as category_slug');
}

type ProductFilters = z.output<typeof adminFilters>;

async function queryCatalog(db: Knex, filters: ProductFilters) {
  const query = productQuery(db);
  if (filters.status) query.where('p.status', filters.status);
  if (filters.category) query.where('c.slug', filters.category);
  if (filters.sku) query.where('p.sku', filters.sku);
  if (filters.minPriceCents !== undefined) query.where('p.price_cents', '>=', filters.minPriceCents);
  if (filters.maxPriceCents !== undefined) query.where('p.price_cents', '<=', filters.maxPriceCents);
  if (filters.available !== undefined) {
    query.where('p.stock', filters.available === 'true' ? '>' : '=', 0);
  }
  if (filters.featured !== undefined) query.where('p.featured', filters.featured === 'true');
  if (filters.q) {
    const literal = filters.q.replace(/[\\%_]/g, (character) => '\\' + character);
    const term = '%' + literal + '%';
    query.where((search) => {
      search.where('p.name', 'like', term).orWhere('p.brand', 'like', term).orWhere('p.sku', 'like', term);
    });
  }

  const [rows, count] = await Promise.all([
    query.clone()
      .orderBy([...sortColumns[filters.sort], { column: 'p.id', order: 'asc' }])
      .limit(filters.pageSize)
      .offset((filters.page - 1) * filters.pageSize),
    query.clone().clearSelect().count({ total: 'p.id' }).first(),
  ]);

  return {
    rows: rows as ProductRow[],
    total: Number(count?.total ?? 0),
    page: filters.page,
    pageSize: filters.pageSize,
  };
}

export async function listProducts(
  db: Knex,
  filters: z.output<typeof catalogFilters>,
): Promise<ProductPage> {
  const { rows, ...paging } = await queryCatalog(db, { ...filters, status: 'published' });
  return { ...paging, items: rows.map(toProduct) };
}

export async function listAdminProducts(
  db: Knex,
  filters: ProductFilters,
): Promise<ProductPage<AdminProduct>> {
  const { rows, ...paging } = await queryCatalog(db, filters);
  return { ...paging, items: rows.map(asAdminProduct) };
}

export async function getProductBySlug(db: Knex, slug: string): Promise<Product> {
  const row = await productQuery(db).where({ 'p.slug': slug, 'p.status': 'published' }).first();
  if (!row) throw new ApiError(404, 'PRODUCT_NOT_FOUND', 'El producto no está en el catálogo.');
  return toProduct(row as ProductRow);
}

export async function getAdminProduct(db: Knex, id: number): Promise<AdminProduct> {
  const row = await productQuery(db).where('p.id', id).first();
  if (!row) throw new ApiError(404, 'PRODUCT_NOT_FOUND', 'No se encontró el producto.');
  return asAdminProduct(row as ProductRow);
}

export async function listCategories(db: Knex, includeArchived = false): Promise<Category[]> {
  const products = db('products').select('category_id').count({ count: '*' }).groupBy('category_id');
  if (!includeArchived) products.where('status', 'published');

  const rows = await db('categories as c')
    .leftJoin(products.as('p'), 'p.category_id', 'c.id')
    .select('c.id', 'c.name', 'c.slug', 'p.count')
    .orderBy('c.id');

  return rows.map((row) => ({
    id: row.id,
    name: row.name,
    slug: row.slug,
    productCount: Number(row.count ?? 0),
  }));
}

export function catalogRoutes(db: Knex) {
  const router = Router();

  router.get('/products', async (request, response) => {
    response.json(await listProducts(db, validate(catalogFilters, request.query)));
  });
  router.get('/products/:slug', async (request, response) => {
    const slug = validate(z.string().min(1).max(160), request.params.slug);
    response.json(await getProductBySlug(db, slug));
  });
  router.get('/categories', async (_request, response) => {
    response.json(await listCategories(db));
  });

  return router;
}
