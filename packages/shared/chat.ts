import type { Product } from './contracts.js';

export const SHOP_CHAT_VIEWS = ['top-sellers', 'recommendation'] as const;
export const ADMIN_CHAT_VIEWS = ['sales-summary', 'top-sellers', 'low-stock', 'product-stats'] as const;
export type ChatView = (typeof SHOP_CHAT_VIEWS)[number] | (typeof ADMIN_CHAT_VIEWS)[number];

export type ChatProduct = Pick<Product, 'id' | 'name' | 'sku' | 'slug' | 'imageUrl' | 'priceCents' | 'currency' | 'stock'>;
export type ChatSale = Pick<ChatProduct, 'id' | 'name' | 'sku'> & { unitsSold: number };
export type ChatInventory = Pick<ChatProduct, 'id' | 'name' | 'sku' | 'stock'>;

export type ChatReply =
  | { kind: 'shop-top-sellers'; products: ChatProduct[] }
  | { kind: 'recommendation'; product: ChatProduct | null }
  | { kind: 'sales-summary'; leader: ChatSale | null; productCount: number; totalUnitsSold: number }
  | { kind: 'admin-top-sellers'; products: ChatSale[] }
  | { kind: 'low-stock'; products: ChatInventory[] }
  | { kind: 'product-stats'; product: (ChatProduct & { unitsSold: number }) | null };

/** Respuesta del chat con recuperación semántica (RAG). `products` solo
 *  incluye los productos citados por el asistente en `reply` (por SKU). */
export type ChatAnswer = { reply: string; products: ChatProduct[] };

/** Turno de historial enviado al endpoint RAG (máx. 5 en el servidor). */
export type ChatTurn = { role: 'user' | 'assistant'; content: string };
