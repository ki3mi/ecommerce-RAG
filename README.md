# Nodo Tecnología

Tienda de demostración en español con precios en soles. Incluye portada, catálogo filtrable con búsqueda y paginación, fichas técnicas, carrito persistente por cookie, un panel administrativo con sesión autenticada para gestionar productos, categorías e inventario, y un chat de atención al cliente con RAG (pgvector + Ollama). El dashboard consulta PostgreSQL para calcular las existencias, los productos agotados y los carritos activos. La API valida el origen en las escrituras, limita el tamaño del cuerpo, aplica cabeceras de seguridad y publica su contrato en OpenAPI (`/docs`).

## Características

**Tienda**

- Portada con hero, acceso a las cuatro categorías y una selección de productos destacados.
- Catálogo con búsqueda por nombre, marca o SKU (`q`), filtros de categoría, precio mín./máx. y disponibilidad, y cinco órdenes (destacados, más recientes, menor precio, mayor precio, nombre A–Z). Los filtros y la paginación viven en la URL, con botón de limpiar y contador de resultados; en móvil los filtros se pliegan.
- Ficha de producto con miga de pan, control de cantidad limitado al stock, especificaciones técnicas y página 404 amigable.
- Imágenes con respaldo a icono si faltan o fallan, carga diferida (`loading="lazy"`) y prioridad de descarga en la portada.

**Carrito**

- Cookie `nodo_cart` (httponly, `path=/api/cart`, 30 días) con bloqueo pesimista `SELECT … FOR UPDATE` sobre carrito y producto al modificar líneas.
- Cada línea indica su estado: `available`, `limited` o `unavailable`; los productos archivados aparecen como «Producto retirado».
- El subtotal solo suma las líneas con stock suficiente; al superarlo la API responde `409 INSUFFICIENT_STOCK` con un mensaje según la existencia.
- El frontend refresca el carrito al recuperar el foco de la ventana y muestra un toast de éxito o error con enlace a «Ver carrito».

**Administración**

- Login con límite de 8 intentos por 15 minutos, cookie `nodo_admin` de 8 horas con rotación del token y limpieza de sesiones expiradas; el panel reacciona a la expiración de la sesión sin recargar.
- Resumen con productos publicados, unidades en stock, agotados y carritos activos, gráfico de inventario por categoría y listas de stock bajo (1 a 5 unidades) y agotados.
- CRUD de productos con búsqueda, filtro de estado, orden y paginación; alta y edición con precio en soles convertido a céntimos, checkbox de destacado y ficha técnica dinámica de hasta 24 características.
- Archivar o publicar un producto con reindexación silenciosa: si Ollama está caído, el panel sigue funcionando y el índice se repara con `npm run db:index`.

**Chat RAG**

- Asistente de la tienda con recuperación aumentada en español y tarjetas de productos citados enlazadas a la ficha.
- Estado conversacional derivado del historial: clasifica cada mensaje (tema nuevo, seguimiento o detalle), fusiona los filtros por campo («quita el precio» incluido) y excluye los productos ya citados cuando se piden alternativas.
- Widget con estados de carga y error, botón de reintento, cierre con `Escape`, cancelación de la petición al desmontar y reinicio total de la conversación con «Cerrar chat».
- Mini-intérprete de Markdown que nunca inyecta HTML: el contenido se renderiza sin `dangerouslySetInnerHTML`.

**Seguridad y calidad**

- `Origin` obligatorio en las escrituras (`403 ORIGIN_REJECTED`), cuerpos limitados a 32 KB (`413 PAYLOAD_TOO_LARGE`) y cabeceras de seguridad en todas las respuestas: CSP, `X-Content-Type-Options`, `X-Frame-Options`, Referrer-Policy, COOP/CORP, `X-Permitted-Cross-Domain-Policies` y HSTS cuando hay cookies seguras.
- Errores uniformes `{error:{code,message}}`, `Cache-Control: no-store` bajo `/api` y documentación OpenAPI en `/docs` y `/openapi.json`.
- Accesibilidad: skip-links, roles ARIA, gestión de foco, `aria-live` en el chat y respeto a `prefers-reduced-motion`; diseño responsivo en 1100/850/650/390 px.
- Suite pytest de 47 pruebas (8 de API y 39 de RAG) más `npm run build` con typecheck de TypeScript.

## Estructura

Monorepo con npm workspaces:

```text
apps/
  api/        FastAPI (Python) — API por capas: routes → services → repositories → models
  web/        React + Vite — tienda y panel administrativo
packages/
  shared/     @nodo/shared — contratos TypeScript compartidos (tipos de la API y del chat)
```

`@nodo/shared` exporta `./contracts` (tipos de productos, carrito y dashboard) y `./chat` (tipos de las vistas demo y del contrato RAG); sin build propio, lo consume directamente el TypeScript de `apps/web`.

## Arquitectura de la tienda

La tienda y el panel comparten el mismo backend y la misma base de datos; solo cambian las rutas del frontend y las credenciales de acceso.

```text
┌──────────────────────────────────────────────────────────────────┐
│  Navegador · React 19 + Vite + React Router                      │
│  Tienda:  / · /productos · /productos/:slug · /carrito           │
│  Panel:   /admin · /admin/productos · /admin/categorias          │
│  Estado:  React Context (carrito) + hooks · sin librería externa │
└───────────────────────────────┬──────────────────────────────────┘
                                │ HTTP · cookies nodo_cart / nodo_admin
                                ▼
                  ┌──────────────────────────────┐
                  │  Vite (dev) · proxy /api      │
                  │  → 127.0.0.1:API_PORT         │
                  └──────────────┬───────────────┘
                                 ▼
┌──────────────────────────────────────────────────────────────────┐
│  FastAPI (Python) · apps/api/app                                 │
│                                                                  │
│  ApiGuardMiddleware                                              │
│    Origin obligatorio · cuerpo ≤ 32 KB · cabeceras de seguridad   │
│                                                                  │
│  routes/    public · admin · rag      services/   reglas de       │
│  errors/    {error:{code,message}}               negocio         │
│             excepciones → código HTTP   repositories/ SQLAlchemy  │
│                                         models/    entidades     │
└───────────────────────────────┬──────────────────────────────────┘
                                │ asyncpg (pool asíncrono)
                                ▼
                 ┌───────────────────────────────┐
                 │  PostgreSQL 16                │
                 │  catálogo · stock · carritos  │
                 │  sesiones · ventas de demo    │
                 └───────────────────────────────┘
```

| Componente | Responsabilidad |
|---|---|
| React + Vite | Páginas de tienda y panel, estado del carrito, formulario de producto, widget de chat, peticiones con `AbortController` y estados de carga/error. |
| Vite (proxy) | En desarrollo reenvía `/api` a FastAPI para que todo salga del mismo origen. |
| `ApiGuardMiddleware` | Valida `Origin` en escrituras, limita el cuerpo a 32 KB y añade cabeceras de seguridad y `Cache-Control`. |
| `routes/` | Definen los endpoints, la validación Pydantic y la traducción de excepciones a `{error:{code,message}}`. |
| `services/` | Reglas de negocio: conversión a contratos, carrito, sesiones, indexación y flujo RAG. |
| `repositories/` | Consultas SQLAlchemy asíncronas con filtros, paginación y bloqueos `FOR UPDATE`. |
| PostgreSQL | Fuente de verdad de precios, stock, identificadores y sesiones. |

El flujo de una compra es anónimo: el carrito nace con una cookie de 30 días, el precio y el stock se leen de PostgreSQL en cada operación y no existe checkout, pedidos, cuentas de cliente ni favoritos. La sesión administrativa es independiente (`nodo_admin`, 8 horas) y protege `/api/admin`.

## Arquitectura del sistema RAG

El asistente combina recuperación semántica con filtros estructurados y genera la respuesta con un modelo local. PostgreSQL es la fuente de verdad de precios y stock: el documento indexado no los contiene.

```text
Indexación  ·  npm run db:index · db:seed · panel al crear o editar
──────────────────────────────────────────────────────────────────
  products (publicados)
     │  nombre · marca · categoría · SKU · descripción · características
     │  (sin precio ni existencias)
     ▼
  build_document ──► hash SHA-256 ──► ¿cambió?
     │                                    │ sí
     ▼                                    ▼
  Ollama bge-m3 (1024 dimensiones)
     ▼
  product_embeddings (upsert) ──► índice HNSW · similitud de coseno


Consulta  ·  POST /api/chat
──────────────────────────────────────────────────────────────────
  React ──► { message, history }
     ▼
  Validación Pydantic · rate limit 20/min por IP
     ▼
  Historial: últimos 5 turnos · 500 caracteres por mensaje
     ▼
  Estado derivado del historial (sin persistencia):
    filtros vigentes · SKU ya citados · tema activo
     ▼
  Clasificador de intención (reglas, 0 ms):
    NEW_QUERY · FOLLOW_UP · DETAIL_QUERY
     ▼
  Texto de búsqueda: solo el mensaje (tema nuevo o detalle)
    o mensaje + turno previo (seguimiento)
  Filtros: merge por campo — el mensaje gana, lo no mencionado
    se conserva y lo borrado («quita el precio») se elimina
  Exclusión: si pide alternativas, se omiten los SKU ya citados
     ▼
  bge-m3 → embedding de la consulta (una sola llamada, sin LLM extra)
     ▼
  pgvector: coseno + filtros SQL (solo publicados) − citados → top 5
     ▼
  ¿vacío con exclusión? ──sí──► «ya te mostré todas las opciones…» (sin LLM)
     ▼ no
  ¿vacío con filtros? ──sí──► SKU exacto publicado ──► búsqueda sin filtros
     ▼ no
  score ≥ 0.33 ? ──no──► frase fija de rechazo (sin llamar al LLM)
     ▼ sí
  Prompt con precio y stock ACTUALES de PostgreSQL
     ▼
  qwen3:1.7b (temperature 0.2) → respuesta que cita SKU
     ▼
  { reply, products[] } (solo los SKU citados, máx. 5)
```

| Componente | Responsabilidad |
|---|---|
| React (`apps/web/src/chat.tsx`) | Envía el mensaje real y los últimos 5 turnos, renderiza la respuesta y las tarjetas de productos citados. |
| FastAPI (`routes/rag.py`, `services/rag.py`) | Validación, límite de tasa, recorte de historial, estado conversacional derivado, clasificación de intención, extracción y merge de filtros, construcción del prompt y citación de productos. |
| `repositories/retrieval.py` | Recuperación vectorial con pgvector y filtros SQL parametrizados (con exclusión de SKU ya citados), con respaldos por SKU exacto y sin filtros. |
| PostgreSQL + pgvector | Catálogo oficial e índice vectorial `product_embeddings` (HNSW, coseno). |
| Ollama (`bge-m3`) | Embeddings de 1024 dimensiones para documentos y consultas, con el mismo modelo en ambos casos. |
| Ollama (`qwen3:1.7b`) | Redacción de la respuesta acotada a la tienda, con prohibición explícita de inventar precios, stock o políticas. |

Puntos clave:

- **Recuperación híbrida**: la similitud de coseno localiza candidatos y los filtros SQL (precio, categoría, SKU, disponibilidad) aplican condiciones exactas; si un filtro no deja candidatos, se reintenta primero por SKU exacto y después sin filtros.
- **Estado conversacional derivado**: en cada petición se reconstruye desde el historial (sin persistencia) el estado con los filtros vigentes, los SKU citados y el tema activo. Un clasificador de intención con reglas deterministas (0 ms, sin LLM) decide si el mensaje es un tema nuevo (`NEW_QUERY`: solo mensaje y filtros propios), un seguimiento (`FOLLOW_UP`: se concatena el turno previo y los filtros se fusionan por campo) o el detalle de un producto mostrado (`DETAIL_QUERY`: siempre accesible, sin exclusión).
- **Sin repetir productos**: cuando el usuario pide alternativas («otros?», «más baratos»), los SKU ya citados se excluyen de la búsqueda SQL; si no queda ningún candidato, se responde «ya te mostré todas las opciones…» en vez de volver a mostrar los mismos.
- **Datos siempre vigentes**: el índice no almacena precio ni existencias; el prompt los lee de PostgreSQL en cada consulta.
- **Red de seguridad**: con un score por debajo de `0.33` se devuelve la frase de rechazo sin invocar al LLM; por encima, el prompt exige responder solo sobre productos de Nodo Tecnología.
- **Historial solo en cliente**: el navegador envía los últimos 5 turnos y el servidor los recorta; no se persiste nada en la base.
- **Indexación incremental**: el hash SHA-256 del documento evita re-embedder productos que no cambiaron, y la reindexación es silenciosa para no tumbar el panel si Ollama cae.

Variables relacionadas en `.env`: `OLLAMA_URL`, `OLLAMA_EMBED_MODEL`, `OLLAMA_CHAT_MODEL`, `OLLAMA_KEEP_ALIVE`, `OLLAMA_EMBED_TIMEOUT`, `OLLAMA_CHAT_TIMEOUT`, `CHAT_TOP_K`, `CHAT_HISTORY_MAX`, `CHAT_HISTORY_MESSAGE_LIMIT`, `CHAT_RATE_LIMIT`, `CHAT_RATE_WINDOW`.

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

- **Productos** permite editar precio, inventario, imagen, destacado, estado y características. La imagen admite una URL HTTPS o un archivo en `apps/web/public/images` referenciado como `/images/archivo.jpg` (formatos avif, webp, png, jpg o jpeg). El estado archivado retira la ficha del catálogo público y conserva su ID.
- **Categorías** permite crear, renombrar y eliminar categorías vacías; si la categoría tiene productos, la API responde `409 CATEGORY_IN_USE`.
- **Resumen** muestra inventario de productos publicados por categoría, stock bajo de 1 a 5 unidades, productos agotados y carritos activos. Un carrito cuenta como activo cuando contiene artículos y su cookie sigue vigente (30 días).
- **Carrito** toma el precio y el stock actuales de PostgreSQL. El subtotal suma las líneas con stock suficiente (`available`) y el comprador puede ajustar o quitar las líneas `limited` y `unavailable`.
- **Catálogo público** admite búsqueda `q` (nombre, marca o SKU, con caracteres especiales escapados), filtros de categoría, precio, disponibilidad y destacados, cinco órdenes y paginación con total de resultados.

## Chat RAG de la tienda

El chat de atención al cliente de la tienda es un asistente con recuperación aumentada (RAG), descrito con detalle en [Arquitectura del sistema RAG](#arquitectura-del-sistema-rag):

- **Endpoint** `POST /api/chat` con `{message, history?}`. Responde `{reply, products[]}` con un texto generado por `qwen3:1.7b` (Markdown básico: negrita, cursiva, código y listas) y **solo los productos citados por el asistente en su respuesta** (identificados por SKU, máximo 5), presentados como tarjetas enlazadas a la ficha.
- **Recuperación híbrida**: similitud de coseno con pgvector sobre los embeddings de `bge-m3` (índice HNSW en `product_embeddings`) más filtros SQL extraídos del mensaje en español: precio máximo/mínimo («menos de S/ 2500», con números en formato `2.500,50`), categoría (tolerante a singular/plural y acentos), SKU exacto y disponibilidad. Si un filtro no deja candidatos, se busca primero por SKU publicado y, en su defecto, se repite la búsqueda sin filtro.
- **Consultas de seguimiento con intención**: un clasificador de reglas (sin LLM) decide en cada mensaje si es un tema nuevo («y una laptop…»: se busca solo con el mensaje y se descartan los filtros viejos), un seguimiento («¿y cuál tiene más stock?»: se concatena el turno previo) o el detalle de un producto mostrado («háblame de la Laptop Atlas»). Los filtros se fusionan por campo —el mensaje actual gana, lo no mencionado se conserva y se pueden borrar explícitamente («quita el precio»)— y, si el usuario pide alternativas («otros?», «más baratos»), los SKU ya citados se excluyen de la recuperación para no repetir productos.
- **Precios y stock siempre actuales**: el documento indexado no incluye precio ni existencias; se leen de PostgreSQL en cada consulta para no responder con datos obsoletos.
- **Historial en el cliente**: el frontend envía los últimos 5 turnos; el servidor los recorta y acorta (500 caracteres por mensaje) antes de armar el prompt. No se guarda nada en la base.
- **Respuestas acotadas a la tienda**: el prompt de sistema exige tratar solo productos, precios, existencias y características, y ante peticiones ajenas (código, tareas, información general…) responder «Solo puedo ayudarte con productos de Nodo Tecnología…». Como red de seguridad, si el mejor candidato recupera un score de similitud inferior a `0.33`, la API devuelve esa frase fija **sin llamar al LLM** (los saludos puntúan por encima y siguen su curso natural).
- **Límite de uso**: 20 mensajes por minuto por cliente (`CHAT_RATE_LIMIT`); si Ollama no responde, la API devuelve `503 CHAT_UNAVAILABLE` sin romper la interfaz. La generación usa `temperature 0.2`, sin streaming, con timeouts configurables (`OLLAMA_EMBED_TIMEOUT` y `OLLAMA_CHAT_TIMEOUT`).
- El asistente del panel (`/admin/chat/demo`) conserva sus vistas guionizadas sobre ventas simuladas.

Reindexa el catálogo con `npm run db:index` (también se ejecuta solo tras `npm run db:seed` y al crear o editar un producto en el panel; si Ollama está caído en ese momento, el panel sigue funcionando y el índice se repara con `db:index`).

## Chats de demostración

El asistente del panel muestra un resumen de ventas, el ranking, los productos con menos stock y las estadísticas de un producto, con guion fijo y consultas a PostgreSQL al avanzar cada turno. La tienda ofrece, además, las vistas `top-sellers` y `recommendation`, que evitan repetir el producto recomendado en la consulta anterior.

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
| `POST /api/admin/session` | Inicia sesión administrativa (8 intentos por 15 minutos). |
| `GET /api/admin/session` / `DELETE /api/admin/session` | Comprueba o cierra la sesión administrativa. |
| `GET /api/admin/dashboard` | Métricas del resumen: inventario, agotados, stock bajo y carritos activos. |
| `GET/POST /api/admin/products` | Lista (con `status` y `q`) o crea productos; `PUT` y `PATCH /:id/status` los actualizan o archivan/publican. |
| `GET/POST /api/admin/categories` | Lista (incluye archivadas) o crea categorías; `PUT` y `DELETE /:id` las renombran o eliminan. |
| `GET /api/admin/chat/demo` | Consulta `sales-summary`, `top-sellers`, `low-stock` y `product-stats` con sesión administrativa. |
| `/docs`, `/openapi.json` | Documentación OpenAPI generada por FastAPI. |

Los precios de la API se expresan como enteros en céntimos de PEN. `apps/api/app/repositories/catalog.py` centraliza la búsqueda estructurada y devuelve IDs estables, SKU, categoría, marca, descripción y atributos técnicos. Por ejemplo, `GET /api/products?sku=SKU-105&available=true&maxPriceCents=250000` devuelve la laptop de demostración si está disponible dentro del presupuesto. Ese módulo es el punto de partida para el recuperador descrito en [agent.md](./agent.md).

Las escrituras HTTP requieren el encabezado `Origin` del sitio. Si se configura `PUBLIC_ORIGIN`, su origen se usa para validar las escrituras y el esquema HTTPS activa cookies seguras. Las claves y contraseñas locales se configuran en `.env`.

### Códigos de error

Todas las respuestas de error usan el formato `{error:{code,message}}`:

| Código | HTTP | Cuándo |
| --- | --- | --- |
| `INVALID_INPUT`, `INVALID_JSON` | 400 | Validación fallida o cuerpo malformado. |
| `AUTH_REQUIRED`, `INVALID_CREDENTIALS` | 401 | Sesión administrativa ausente o credenciales inválidas. |
| `ORIGIN_REJECTED`, `FORBIDDEN` | 403 | Escritura sin `Origin` válido o permiso insuficiente. |
| `NOT_FOUND`, `PRODUCT_NOT_FOUND`, `CATEGORY_NOT_FOUND` | 404 | Recurso inexistente. |
| `DUPLICATE`, `INVALID_RELATION`, `CATEGORY_IN_USE`, `INSUFFICIENT_STOCK` | 409 | Conflicto de integridad, categoría con productos o stock insuficiente. |
| `PAYLOAD_TOO_LARGE` | 413 | Cuerpo de escritura mayor que 32 KB. |
| `RATE_LIMITED` | 429 | Límite de tasa alcanzado (chat o login). |
| `INTERNAL_ERROR` | 500 | Error no previsto. |
| `DATABASE_UNAVAILABLE`, `CHAT_UNAVAILABLE` | 503 | PostgreSQL u Ollama sin respuesta. |

## Arquitectura del backend

`apps/api/app` está organizado por capas:

- `api/` — rutas FastAPI, middlewares (origen, límite de cuerpo, caché y cabeceras) y traducción de excepciones a `{error:{code,message}}`.
- `services/` — reglas de negocio, conversión a los contratos de respuesta, indexación de productos (`indexing.py`) y el flujo RAG (`rag.py`).
- `repositories/` — consultas SQLAlchemy asíncronas sobre PostgreSQL, incluida la recuperación vectorial con pgvector (`retrieval.py`).
- `models/` — entidades SQLAlchemy (migraciones en `alembic/`), incluida `product_embeddings`.
- `schemas/` — contratos Pydantic idénticos al JSON que ya consume el frontend.
- `core/` — cliente HTTP de Ollama (`ollama.py`), seguridad (scrypt), tokens de sesión y carrito, límite de intentos y errores de negocio.

## Base de datos

El esquema se crea con dos migraciones de Alembic en `apps/api/alembic/versions/`:

- **`0001_initial_schema`** — tablas del comercio: `categories`, `products`, `carts`, `cart_items`, `admin_users`, `admin_sessions` y `demo_product_sales`.
- **`0002_chat_rag`** — extensión `vector`, tabla `product_embeddings` e índice HNSW de similitud de coseno.

| Tabla | Columnas clave | Notas |
| --- | --- | --- |
| `categories` | `name`, `slug` | Únicas. |
| `products` | `category_id`, `slug`, `sku`, `name`, `brand`, `description`, `specifications` (JSONB), `image_url`, `price_cents`, `stock`, `featured`, `status` | `sku` y `slug` únicos; checks de precio, stock y estado (`published`/`archived`); índices por `(status, category_id)` y `(status, price_cents)`. |
| `carts` | `token_hash`, `expires_at` | Índice sobre `expires_at`; el token solo se guarda con hash SHA-256. |
| `cart_items` | `cart_id` + `product_id`, `quantity` | PK compuesta; borrado en cascada desde `carts`. |
| `admin_users` | `email`, `password_hash`, `role` | `email` único; hash scrypt compatible con Node. |
| `admin_sessions` | `token_hash`, `user_id`, `expires_at` | PK por hash; índice sobre `expires_at`. |
| `demo_product_sales` | `product_id`, `units_sold` | Alimenta las vistas demo. |
| `product_embeddings` | `product_id`, `content_hash`, `embedding vector(1024)`, `updated_at` | PK/FK en cascada desde `products`; índice HNSW `vector_cosine_ops`. |

## Pruebas

```powershell
npm test
npm run build
```

La suite pytest (`apps/api/tests`) crea la base `rag_store_test`, aplica las migraciones de Alembic, siembra el catálogo y ejecuta 47 pruebas:

- **8 de API** (`test_api.py`): filtros del catálogo, origen obligatorio y sesión administrativa, carrito y dashboard, CRUD de productos y categorías, límite de intentos de acceso, métricas de los chats demo y contratos con datos vacíos.
- **39 de RAG** (`test_rag.py`): extracción de filtros y formato español de precios, límite de historial, estado conversacional (clasificación de intención, merge y borrado de filtros, citas de SKU) con una batería parametrizada de 15 conversaciones, recuperación con pgvector y exclusión de mostrados, citación por SKU, alcance de las respuestas a la tienda, contrato de `POST /api/chat`, alternativas y detalle de productos ya mostrados, rechazo de peticiones ajenas, rate limit y `503` con Ollama caído.

Los tests de integración con Ollama real se saltan automáticamente si el servicio no responde.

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
