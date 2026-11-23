import { Router, type Request, type Response } from 'express';
import type { Knex } from 'knex';
import { z } from 'zod';
import { CURRENCY, type Cart, type CartLine, type ProductStatus } from '../shared/contracts.js';
import { identifier, numericId, stockUnits } from './catalog.js';
import { ApiError, validate } from './http.js';
import { newToken, readTokenHash } from './tokens.js';

const cookieName = 'nodo_cart';
const lifetime = 30 * 24 * 60 * 60 * 1000;
const quantity = stockUnits.min(1);
const addItem = z.object({ productId: numericId, quantity: quantity.default(1) });

interface CartRecord {
  id: number;
  expires_at: Date;
}

interface JoinedItem {
  product_id: number;
  quantity: number;
  name: string;
  slug: string;
  image_url: string;
  price_cents: number;
  stock: number;
  status: ProductStatus;
}

function activeCart(db: Knex, tokenHash: string) {
  return db<CartRecord>('carts')
    .where('token_hash', tokenHash)
    .where('expires_at', '>', new Date())
    .first();
}

async function cartSnapshot(db: Knex, id?: number): Promise<Cart> {
  const rows = id === undefined ? [] : await db<JoinedItem>('cart_items as item')
    .join('products as p', 'p.id', 'item.product_id')
    .where('item.cart_id', id)
    .select('item.product_id', 'item.quantity', 'p.name', 'p.slug', 'p.image_url', 'p.price_cents', 'p.stock', 'p.status')
    .orderBy('item.product_id');

  const lines: CartLine[] = rows.map((row) => {
    const published = row.status === 'published';
    const state = !published || row.stock === 0 ? 'unavailable'
      : row.quantity > row.stock ? 'limited' : 'available';
    return {
      productId: row.product_id,
      name: published ? row.name : 'Producto retirado',
      slug: published ? row.slug : null,
      imageUrl: published ? row.image_url : null,
      priceCents: published ? row.price_cents : null,
      stock: published ? row.stock : 0,
      quantity: row.quantity,
      state,
      subtotalCents: state === 'available' ? row.price_cents * row.quantity : 0,
    };
  });

  return {
    lines,
    itemCount: lines.reduce((total, line) => total + line.quantity, 0),
    subtotalCents: lines.reduce((total, line) => total + line.subtotalCents, 0),
    currency: CURRENCY,
  };
}

type Change =
  | { action: 'add' | 'set'; productId: number; quantity: number }
  | { action: 'remove'; productId: number };

async function changeCart(
  db: Knex,
  request: Request,
  response: Response,
  secure: boolean,
  change: Change,
) {
  const token = request.cookies[cookieName] as unknown;
  const tokenHash = readTokenHash(token);

  const updated = await db.transaction(async (transaction) => {
    const current = tokenHash && await activeCart(transaction, tokenHash).forUpdate();
    let cartId = current ? current.id : undefined;
    let sessionToken = current ? token as string : undefined;
    const now = new Date();
    const expires = new Date(now.getTime() + lifetime);

    if (change.action === 'remove') {
      if (cartId === undefined) return { cart: await cartSnapshot(transaction) };
      await transaction('cart_items').where({ cart_id: cartId, product_id: change.productId }).delete();
    } else {
      const product = await transaction('products').select('stock', 'status')
        .where('id', change.productId).forUpdate().first();
      if (!product || product.status !== 'published') {
        throw new ApiError(404, 'PRODUCT_NOT_FOUND', 'El producto ya no está en el catálogo.');
      }
      const item = cartId === undefined ? undefined : await transaction('cart_items')
        .where({ cart_id: cartId, product_id: change.productId }).first();
      const requested = change.quantity + (change.action === 'add' ? item?.quantity ?? 0 : 0);
      if (requested > product.stock) {
        throw new ApiError(409, 'INSUFFICIENT_STOCK', product.stock
          ? 'Hay ' + product.stock + ' unidades disponibles.'
          : 'El producto está agotado.');
      }

      if (cartId === undefined) {
        const created = newToken();
        [cartId] = await transaction('carts').insert({
          token_hash: created.hash,
          expires_at: expires,
          updated_at: now,
        });
        sessionToken = created.value;
      }

      await transaction('cart_items').insert({
        cart_id: cartId,
        product_id: change.productId,
        quantity: requested,
      }).onConflict(['cart_id', 'product_id']).merge(['quantity']);
    }

    await transaction('carts').where('id', cartId).update({ expires_at: expires, updated_at: now });
    return { cart: await cartSnapshot(transaction, cartId), sessionToken };
  });

  if (updated.sessionToken) {
    response.cookie(cookieName, updated.sessionToken, {
      httpOnly: true,
      sameSite: 'lax',
      secure,
      path: '/api/cart',
      maxAge: lifetime,
    });
  }
  response.json(updated.cart);
}

export function cartRoutes(db: Knex, secure: boolean) {
  const router = Router();

  router.get('/', async (request, response) => {
    const hash = readTokenHash(request.cookies[cookieName]);
    const cart = hash ? await activeCart(db, hash) : undefined;
    response.json(await cartSnapshot(db, cart?.id));
  });
  router.post('/items', async (request, response) => {
    const input = validate(addItem, request.body);
    await changeCart(db, request, response, secure, { action: 'add', ...input });
  });
  router.put('/items/:productId', async (request, response) => {
    const productId = validate(identifier, request.params.productId);
    const input = validate(z.object({ quantity }), request.body);
    await changeCart(db, request, response, secure, { action: 'set', productId, ...input });
  });
  router.delete('/items/:productId', async (request, response) => {
    const productId = validate(identifier, request.params.productId);
    await changeCart(db, request, response, secure, { action: 'remove', productId });
  });

  return router;
}
