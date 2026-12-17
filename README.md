# Nodo Tecnología

Tienda de demostración en español con precios en soles. Incluye portada, catálogo filtrable, fichas técnicas, carrito persistente, un panel administrativo para gestionar productos, categorías e inventario y un chat de atención al cliente con RAG (pgvector + Ollama). El dashboard consulta PostgreSQL para calcular las existencias, los productos agotados y los carritos activos.

## Estructura

Monorepo con npm workspaces:

```text
apps/
  api/        FastAPI (Python) — API por capas: routes → services → repositories → models
  web/        React + Vite — tienda y panel administrativo
packages/
  shared/     @nodo/shared — contratos TypeScript compartidos (tipos de la API)
```

## Arranque local

Se necesita Node.js 24, Python 3.12+, PostgreSQL 16+ con pgvector accesible en `127.0.0.1:5432` y [Ollama](https://ollama.com) escuchando en `127.0.0.1:11434` con los modelos `bge-m3` (embeddings) y `qwen3:1.7b` (generación): `ollama pull bge-m3 && ollama pull qwen3:1.7b`. Ejecuta los comandos desde la raíz del proyecto.

1. Para una instalación nueva, copia `.env.example` a `.env` y asigna `POSTGRES_PASSWORD` y una `ADMIN_PASSWORD` de al menos 12 caracteres. `ADMIN_EMAIL` define el correo inicial.
2. Prepara el entorno de Python y las dependencias de Node:

   ```powershell
   cd apps/api
   python -m venv .venv
   .venv/Scripts/pip install -r requirements.txt
   cd ../..
   npm install
   ```

3. Crea el esquema y los datos iniciales (la base `POSTGRES_DB` debe existir):

   ```powershell
   npm run db:migrate
   npm run db:seed
   npm run admin:create
   npm run db:index
   ```

   `npm run db:index` genera el índice vectorial de los productos (bge-m3 → pgvector). Es el único paso que necesita Ollama; si no está disponible, repítelo después con `npm run db:index`.

4. Ejecuta `npm run dev` y abre [la tienda](http://127.0.0.1:5173). La API escucha en el puerto 3001 y Vite reenvía `/api`. Abre [Administración](http://127.0.0.1:5173/admin) con el correo y la contraseña configurados en `.env`.

Para servir el cliente compilado y la API desde un mismo origen, ejecuta `npm run build` y `npm start`. Abre [la tienda compilada](http://127.0.0.1:3001): FastAPI sirve `apps/web/dist` con enrutamiento SPA. `WEB_PORT` y `API_PORT` permiten cambiar los puertos locales.

## Gestión de la tienda

- **Productos** permite editar precio, inventario, imagen y características. La imagen admite una URL HTTPS o un archivo en `apps/web/public/images` referenciado como `/images/archivo.jpg`. El estado archivado retira la ficha del catálogo público y conserva su ID.
- **Categorías** permite crear, renombrar y eliminar categorías vacías.
- **Resumen** muestra inventario de productos publicados por categoría, stock bajo de 1 a 5 unidades y productos agotados. Un carrito cuenta como activo cuando contiene artículos y su cookie sigue vigente (30 días).
- **Carrito** toma el precio y el stock actuales de PostgreSQL. El subtotal suma las líneas con stock suficiente y el comprador puede ajustar o quitar las demás líneas.

## Chat RAG de la tienda

El chat de atención al cliente de la tienda es un asistente con recuperación aumentada (RAG):

- **Endpoint** `POST /api/chat` con `{message, history?}`. Responde `{reply, products[]}` con un texto generado por `qwen3:1.7b` (Markdown básico: negrita, cursiva, código y listas) y **solo los productos citados por el asistente en su respuesta** (identificados por SKU, máximo 5), presentados como tarjetas enlazadas a la ficha.
- **Recuperación híbrida**: similitud de coseno con pgvector sobre los embeddings de `bge-m3` (índice HNSW en `product_embeddings`) más filtros SQL extraídos del mensaje en español: precio máximo/mínimo («menos de S/ 2500»), categoría (tolerante a singular/plural), SKU exacto y disponibilidad. Si un filtro no deja candidatos, se repite la búsqueda sin filtro.
- **Precios y stock siempre actuales**: el documento indexado no incluye precio ni existencias; se leen de PostgreSQL en cada consulta para no responder con datos obsoletos.
- **Historial en el cliente**: el frontend envía los últimos 5 turnos; el servidor los recorta y acorta (500 caracteres por mensaje) antes de armar el prompt. No se guarda nada en la base.
- **Respuestas acotadas a la tienda**: el prompt de sistema exige tratar solo productos, precios, existencias y características, y ante peticiones ajenas (código, tareas, información general…) responder «Solo puedo ayudarte con productos de Nodo Tecnología…». Como red de seguridad, si el mejor candidato recupera un score de similitud inferior a `0.33`, la API devuelve esa frase fija **sin llamar al LLM** (los saludos puntúan por encima y siguen su curso natural).
- **Límite de uso**: 20 mensajes por minuto por cliente (`CHAT_RATE_LIMIT`); si Ollama no responde, la API devuelve `503 CHAT_UNAVAILABLE` sin romper la interfaz.
- El asistente del panel (`/admin/chat/demo`) conserva sus vistas guionizadas sobre ventas simuladas.

Reindexa el catálogo con `npm run db:index` (también se ejecuta solo tras `npm run db:seed` y al crear o editar un producto en el panel; si Ollama está caído en ese momento, el panel sigue funcionando y el índice se repara con `db:index`).

Variables relacionadas en `.env`: `OLLAMA_URL`, `OLLAMA_EMBED_MODEL`, `OLLAMA_CHAT_MODEL`, `OLLAMA_KEEP_ALIVE`, `CHAT_TOP_K`, `CHAT_HISTORY_MAX`, `CHAT_RATE_LIMIT`.

## Chats de demostración

El asistente del panel muestra un resumen de ventas, el ranking, los productos con menos stock y las estadísticas de un producto, con guion fijo y consultas a PostgreSQL al avanzar cada turno.

Al seguir un enlace del chat se conserva la conversación. En móvil, vuelve a abrir el chat desde su botón para retomarla. **Cerrar chat** reinicia la conversación (incluido el historial del RAG).

`npm run db:seed` es idempotente: recarga el catálogo, el ranking de demostración y el índice vectorial sin duplicar datos.

## API y catálogo para RAG

| Ruta | Uso |
| --- | --- |
| `GET /api/health` | Comprueba la conexión con PostgreSQL. |
| `GET /api/products` | Lista productos. Admite `q`, `sku`, `category`, `minPriceCents`, `maxPriceCents`, `available`, `featured`, `sort`, `page` y `pageSize`. |
| `GET /api/products/:slug` | Devuelve la ficha y las existencias actuales. |
| `GET /api/categories` | Lista categorías y productos publicados por categoría. |
| `GET /api/cart` | Devuelve el carrito de la sesión anónima. |
| `POST /api/cart/items` | Agrega `quantity` unidades de `productId`. |
| `PUT /api/cart/items/:productId` | Fija `quantity` para el producto. |
| `DELETE /api/cart/items/:productId` | Quita la línea. |
| `GET /api/chat/demo` | Consulta las vistas `top-sellers` y `recommendation` mediante `view`. |
| `POST /api/chat` | Chat RAG: `{message, history?}` → `{reply, products[]}`. |
| `GET /api/admin/chat/demo` | Consulta `sales-summary`, `top-sellers`, `low-stock` y `product-stats` con sesión administrativa. |
| `/api/admin` | Sesión, productos, categorías y dashboard. |

Los precios de la API se expresan como enteros en céntimos de PEN. `apps/api/app/repositories/catalog.py` centraliza la búsqueda estructurada y devuelve IDs estables, SKU, categoría, marca, descripción y atributos técnicos. Por ejemplo, `GET /api/products?sku=SKU-105&available=true&maxPriceCents=250000` devuelve la laptop de demostración si está disponible dentro del presupuesto. Ese módulo es el punto de partida para el recuperador descrito en [agent.md](./agent.md).

Las escrituras HTTP requieren el encabezado `Origin` del sitio. Si se configura `PUBLIC_ORIGIN`, su origen se usa para validar las escrituras y el esquema HTTPS activa cookies seguras. Las claves y contraseñas locales se configuran en `.env`.

## Arquitectura del backend

`apps/api/app` está organizado por capas:

- `api/` — rutas FastAPI, middlewares (origen, límite de cuerpo, caché y cabeceras) y traducción de excepciones a `{error:{code,message}}`.
- `services/` — reglas de negocio, conversión a los contratos de respuesta, indexación de productos (`indexing.py`) y el flujo RAG (`rag.py`).
- `repositories/` — consultas SQLAlchemy asíncronas sobre PostgreSQL, incluida la recuperación vectorial con pgvector (`retrieval.py`).
- `models/` — entidades SQLAlchemy (migraciones en `alembic/`), incluida `product_embeddings`.
- `schemas/` — contratos Pydantic idénticos al JSON que ya consume el frontend.
- `core/` — cliente HTTP de Ollama (`ollama.py`), seguridad, tokens, límite de intentos y errores de negocio.

## Pruebas

```powershell
npm test
npm run build
```

La suite pytest (`apps/api/tests`) crea la base `rag_store_test`, aplica las migraciones de Alembic, siembra el catálogo y comprueba filtros, sesiones, escrituras con origen válido, cambios de precio y stock en el carrito, gestión administrativa, límite de intentos de acceso, métricas de los chats y el flujo RAG (extracción de filtros, límite de historial, recuperación con pgvector, alcance de las respuestas a la tienda y `POST /api/chat`). Los tests de integración con Ollama se omiten automáticamente si el servicio no responde.

## Migración de datos

El esquema se crea desde cero con Alembic (`npm run db:migrate`); no hay migración desde la versión anterior en MySQL. Si el contenedor antiguo de MySQL todavía existe, detenlo y elimínalo con `docker rm -f` y borra su volumen cuando ya no lo necesites.

## Imágenes de demostración

La portada y las ocho fotos se generaron con la herramienta integrada ImageGen y se guardaron como JPEG locales en `apps/web/public/images`. Los nombres y las fichas del catálogo son datos de demostración.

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
