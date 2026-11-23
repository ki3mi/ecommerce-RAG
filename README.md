# Nodo Tecnología

Tienda de demostración en español con precios en soles. Incluye portada, catálogo filtrable, fichas técnicas, carrito persistente y un panel administrativo para gestionar productos, categorías e inventario. El dashboard consulta MySQL para calcular las existencias, los productos agotados y los carritos activos.

## Arranque local

Se necesita Node.js 24 y Docker Desktop con Compose. Ejecuta los comandos desde la raíz del proyecto.

1. Para una instalación nueva, copia `.env.example` a `.env` y asigna valores a `MYSQL_ROOT_PASSWORD`, `MYSQL_PASSWORD` y `ADMIN_PASSWORD`. Usa una contraseña administrativa de al menos 12 caracteres. `ADMIN_EMAIL` define el correo inicial.
2. Instala las dependencias, inicia MySQL y prepara el esquema.

   ```powershell
   npm ci
   docker compose up -d --wait mysql
   npm run db:migrate
   npm run db:seed
   npm run admin:create
   ```

3. Ejecuta `npm run dev` y abre [la tienda](http://127.0.0.1:5173). La API escucha en el puerto 3001 y Vite reenvía `/api`. Abre [Administración](http://127.0.0.1:5173/admin) con el correo y la contraseña configurados en `.env`.

Para servir el cliente compilado y la API desde el mismo origen, ejecuta `npm run build` y `npm start`. Abre [la tienda compilada](http://127.0.0.1:3001). `WEB_PORT`, `API_PORT` y `MYSQL_PORT` permiten cambiar los puertos locales. El servicio MySQL publica su puerto únicamente en `127.0.0.1` y conserva los datos en el volumen `mysql-data` de Compose.

## Gestión de la tienda

- **Productos** permite editar precio, inventario, imagen y características. La imagen admite una URL HTTPS o un archivo en `public/images` referenciado como `/images/archivo.jpg`. El estado archivado retira la ficha del catálogo público y conserva su ID.
- **Categorías** permite crear, renombrar y eliminar categorías vacías.
- **Resumen** muestra inventario de productos publicados por categoría, stock bajo de 1 a 5 unidades y productos agotados. Un carrito cuenta como activo cuando contiene artículos y se modificó en los últimos 30 días.
- **Carrito** toma el precio y el stock actuales de MySQL. El subtotal suma las líneas con stock suficiente y el comprador puede ajustar o quitar las demás líneas.

## Chats de demostración

La tienda tiene un chat de atención al cliente con el ranking de ventas simuladas y recomendaciones del catálogo. El asistente del panel muestra un resumen de ventas, el ranking, los productos con menos stock y las estadísticas de un producto. Ambos siguen un guion fijo y consultan MySQL al avanzar cada turno.

Al enviar un mensaje aparece la frase del guion correspondiente. Al seguir un enlace del chat se conserva la conversación. En móvil, vuelve a abrir el chat desde su botón para retomarla. **Cerrar chat** reinicia el guion.

En una base local existente, ejecuta `npm run db:migrate` y `npm run db:seed` para cargar el ranking de demostración. El stock y el precio que muestran los chats corresponden al catálogo actual.

## API y catálogo para RAG

| Ruta | Uso |
| --- | --- |
| `GET /api/health` | Comprueba la conexión con MySQL. |
| `GET /api/products` | Lista productos. Admite `q`, `sku`, `category`, `minPriceCents`, `maxPriceCents`, `available`, `featured`, `sort`, `page` y `pageSize`. |
| `GET /api/products/:slug` | Devuelve la ficha y las existencias actuales. |
| `GET /api/categories` | Lista categorías y productos publicados por categoría. |
| `GET /api/cart` | Devuelve el carrito de la sesión anónima. |
| `POST /api/cart/items` | Agrega `quantity` unidades de `productId`. |
| `PUT /api/cart/items/:productId` | Fija `quantity` para el producto. |
| `DELETE /api/cart/items/:productId` | Quita la línea. |
| `GET /api/chat/demo` | Consulta las vistas `top-sellers` y `recommendation` mediante `view`. |
| `GET /api/admin/chat/demo` | Consulta `sales-summary`, `top-sellers`, `low-stock` y `product-stats` con sesión administrativa. |
| `/api/admin` | Sesión, productos, categorías y dashboard. |

Los precios de la API se expresan como enteros en céntimos de PEN. El módulo `server/catalog.ts` centraliza la búsqueda estructurada y devuelve IDs estables, SKU, categoría, marca, descripción y atributos técnicos. Por ejemplo, `GET /api/products?sku=SKU-105&available=true&maxPriceCents=250000` devuelve la laptop de demostración si está disponible dentro del presupuesto. Ese módulo es el punto de partida para el recuperador descrito en [agent.md](./agent.md).

Las escrituras HTTP requieren el encabezado `Origin` del sitio. Si se configura `PUBLIC_ORIGIN`, su origen se usa para validar las escrituras y el esquema HTTPS activa cookies seguras. Las claves y contraseñas locales se configuran en `.env`.

## Pruebas

```powershell
docker compose --profile test up -d --wait mysql-test
npm test
docker compose --profile test stop mysql-test
npm run build
```

Las pruebas usan la base `nodo_test` en el puerto `MYSQL_TEST_PORT`, separado del puerto de la tienda. El servicio de pruebas usa almacenamiento temporal. La suite comprueba filtros, sesiones, escrituras con origen válido, cambios de precio y stock en el carrito, gestión administrativa y métricas de inventario.

## Imágenes de demostración

La portada y las ocho fotos se generaron con la herramienta integrada ImageGen y se guardaron como JPEG locales en `public/images`. Los nombres y las fichas del catálogo son datos de demostración.

<details>
<summary>Prompts usados</summary>

**Portada** · `hero.jpg`

> Use case: ads-marketing. Asset type: wide responsive ecommerce landing banner photography. Premium campaign for an unbranded consumer technology boutique. In the right 53% of the image, beautifully arrange a slim open silver 14-inch laptop with an abstract flowing blue-purple wallpaper, ivory wireless over-ear headphones resting in front, a slim charcoal mechanical keyboard in the foreground, and a minimal graphite mouse on a stepped dark sculptural product plinth. Photorealistic high-end studio advertising, rich charcoal and midnight near-black with restrained saturated electric blue and periwinkle lighting falling on the products, a subtle lavender haze on the far right, tactile brushed aluminum and soft velvet. A clean dark navy-to-charcoal background with the entire left 42% pure calm negative space for a large separate HTML headline. Product edges and keyboard legible, dramatic but refined, no clutter, depth and strong composition. Wide landscape approximately 16:9. No text, no letters, no labels, no logos, no watermark.

**Fotos de catálogo** · Un prompt por producto con el mismo encuadre e iluminación.

> Use case: product-mockup. Asset type: local ecommerce product photography for a unified premium technology catalog. [Subject] Bright pale icy gray-lavender seamless studio tabletop background, understated soft contact shadow and diffused softbox lighting, realistic materials, clean commercial photography like a catalog packshot. Product centered, entirely in frame, fills about 68% of image width, calm empty margins. Landscape 4:3 image, similar to the product image on a high-end retail catalog. No extra objects, no graphics or text overlays, no badges, no logos, no watermark.

| Archivo | Subject |
| --- | --- |
| `atlas-14.jpg` | A thin, open, silver 14-inch laptop, purple and blue geometric screen with no interface or text, silver unmarked lid and black keyboard. Three-quarter elevated front angle. |
| `prisma-27.jpg` | One graphite 27-inch slim-bezel computer monitor with an elegant black stand and a soft violet and blue graphic on its display. Three-quarter front view. |
| `pulse-anc.jpg` | One pair of premium ivory and warm-gray over-ear wireless headphones, softly padded band and earcups, brushed metal details, floating upright on a small pale pedestal. Three-quarter front view. |
| `onda-mini.jpg` | One small graphite cylindrical portable Bluetooth speaker with dark woven fabric and clean rubber ends, sitting horizontally and turned at a three-quarter angle. |
| `tactil-t68.jpg` | One wired tenkeyless 68-key mechanical keyboard, charcoal keycaps with a single lavender escape key, matte graphite case. Three-quarter top-down angle. |
| `orbita.jpg` | One modern matte graphite wireless computer mouse with an ergonomic profile and clean silver scroll wheel, three-quarter elevated view. |
| `arc-7.jpg` | One compact brushed silver seven-port USB-C hub with subtly rounded ends and one short gray braided USB-C cable, ports visible in a three-quarter elevated view. |
| `frame.jpg` | One silver anodized aluminum adjustable laptop stand, empty, with an open raised platform and small gray grips, three-quarter elevated view. |

</details>
