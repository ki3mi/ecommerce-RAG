import '@fontsource-variable/manrope';
import './styles.css';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import {
  AdminLayout, AdminProductsPage, CategoriesPage, DashboardPage, EditProductPage, NewProductPage,
} from './admin.js';
import { CartPage, CatalogPage, HomePage, MissingPage, ProductPageView, ShopLayout } from './shop.js';
import { PageEffects } from './ui.js';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <PageEffects />
      <Routes>
        <Route element={<ShopLayout />}>
          <Route index element={<HomePage />} />
          <Route path="productos" element={<CatalogPage />} />
          <Route path="productos/:slug" element={<ProductPageView />} />
          <Route path="carrito" element={<CartPage />} />
          <Route path="*" element={<MissingPage />} />
        </Route>
        <Route path="admin" element={<AdminLayout />}>
          <Route index element={<DashboardPage />} />
          <Route path="productos" element={<AdminProductsPage />} />
          <Route path="productos/nuevo" element={<NewProductPage />} />
          <Route path="productos/:id" element={<EditProductPage />} />
          <Route path="categorias" element={<CategoriesPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </StrictMode>,
);
