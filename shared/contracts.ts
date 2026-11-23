export const CURRENCY = 'PEN' as const;

export interface Category {
  id: number;
  name: string;
  slug: string;
  productCount: number;
}

export interface Specification {
  name: string;
  value: string;
}

export interface Product {
  id: number;
  slug: string;
  sku: string;
  name: string;
  brand: string;
  category: Pick<Category, 'id' | 'name' | 'slug'>;
  description: string;
  specifications: Specification[];
  imageUrl: string;
  priceCents: number;
  currency: typeof CURRENCY;
  stock: number;
  available: boolean;
  featured: boolean;
  updatedAt: string;
}

export type ProductStatus = 'published' | 'archived';

export interface AdminProduct extends Product {
  status: ProductStatus;
}

export interface ProductPage<T extends Product = Product> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
}

export interface CartLine {
  productId: number;
  name: string;
  slug: string | null;
  imageUrl: string | null;
  priceCents: number | null;
  stock: number;
  quantity: number;
  state: 'available' | 'limited' | 'unavailable';
  subtotalCents: number;
}

export interface Cart {
  lines: CartLine[];
  itemCount: number;
  subtotalCents: number;
  currency: typeof CURRENCY;
}

export interface AdminUser {
  id: number;
  email: string;
  role: 'admin';
}

export interface Dashboard {
  publishedProducts: number;
  availableUnits: number;
  outOfStock: number;
  activeCarts: number;
  categories: { id: number; name: string; products: number; units: number }[];
  lowStock: { id: number; name: string; sku: string; stock: number }[];
  soldOut: { id: number; name: string; sku: string }[];
}
