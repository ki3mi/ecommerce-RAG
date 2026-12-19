# Contexto e instrucciones para el agente de desarrollo

> **Proyecto:** Chatbot inteligente para tienda online (ecommerce)  
> **Documento:** `agent.md`  
> **Propósito:** Ofrecer contexto y directrices a un agente de programación para diseñar, implementar, probar y documentar un asistente de atención al cliente basado en recuperación de información y generación de texto.  
> **Fuera de alcance:** n8n y cualquier dependencia de flujos de automatización externos.

## 1. Objetivo

Construir un chatbot integrado en una tienda online que responda en **español** a consultas de clientes sobre productos, características, precios, disponibilidad y contenido de ayuda. Debe usar información real de la tienda, evitando respuestas inventadas.

La solución separa dos tareas:

1. **Recuperación de información:** un modelo de *embeddings* transforma consultas y documentos del catálogo en vectores para encontrar contenido semánticamente relevante.
2. **Generación de respuestas:** un modelo de lenguaje (LLM) obtiene la consulta y datos recuperados para elaborar una respuesta clara y útil para el cliente.

Esta combinación constituye una arquitectura **RAG (Retrieval-Augmented Generation)**. El modelo de embeddings **no consulta la base de datos por sí mismo**: el backend genera vectores, ejecuta búsquedas y recupera datos mediante consultas autorizadas.

## 2. Contexto y decisiones actuales

### Confirmado

- Se trata de una **tienda online** con interfaz para compradores.
- El sistema tendrá un **chatbot de atención al cliente** integrado en el frontend.
- **Implementado:** los modelos corren en **Ollama local** (`OLLAMA_URL`, por defecto `http://127.0.0.1:11434`): embeddings con **`bge-m3`** (1024 dimensiones) y generación con **`qwen3:1.7b`**. No hay claves de API externas; todo el tráfico sale del backend. (La opción OpenRouter queda descartada por ahora; la capa `app/core/ollama.py` es el adaptador sustituible.)
- **Implementado:** el índice vectorial es **pgvector** en la propia PostgreSQL (extensión `vector`, tabla `product_embeddings`, índice HNSW por similitud de coseno). No se usa Qdrant.
- El desarrollo está orientado al stack **React + FastAPI (Python) + TypeScript + PostgreSQL**.
- **No integrar n8n** en la solución, la arquitectura, el despliegue ni las instrucciones.
- **Historial conversacional:** ventana de **5 mensajes** enviada por el cliente (`CHAT_HISTORY_MAX=5`); no se persiste en la base.
- **Frontend:** el chat de la tienda envía el texto real del usuario a `POST /api/chat`; los endpoints `/chat/demo` y `/admin/chat/demo` se conservan con sus vistas guionizadas.

## 3. Arquitectura de referencia

```text
                     ┌────────────────────────┐
                     │ Cliente en React       │
                     │ Chatbot en la tienda   │
                     └───────────┬────────────┘
                                 │ HTTPS
                                 ▼
                     ┌────────────────────────┐
                     │ Backend FastAPI / Py   │
                     │ POST /api/chat         │
                     │ Validación + seguridad │
                     └───────────┬────────────┘
                                 │
                  ┌──────────────┴────────────────┐
                  ▼                               ▼
        ┌───────────────────┐          ┌─────────────────────┐
        │ Ollama local      │          │ PostgreSQL + pgvector│
        │ bge-m3 (embeds)   │          │ Catálogo, stock,    │
        │ qwen3:1.7b (texto)│          │ precio, índice      │
        └─────────┬─────────┘          │ vectorial (HNSW)    │
                  │                    └──────────┬──────────┘
                  │                               │
                  └──────────────┬────────────────┘
                                 ▼
                     ┌─────────────────────────┐
                     │ Contexto validado RAG   │
                     │ Productos y condiciones │
                     └────────────┬────────────┘
                                  │
                                  ▼
                     ┌─────────────────────────┐
                     │ Respuesta estructurada  │
                     │ al frontend React       │
                     └─────────────────────────┘
```

**Principio central:** PostgreSQL es la **fuente de verdad** de precios, stock, identificadores, categorías y otros datos estructurados. Los embeddings sirven para localizar candidatos semánticos, no para determinar el precio actual ni la disponibilidad.

### Responsabilidades por componente

| Componente | Responsabilidad |
|---|---|
| React | Componente de chat, envío de mensajes, estados de carga y error, visualización de productos recomendados. |
| FastAPI + Python | Orquestación de consultas, validación, recuperación, construcción del contexto, llamadas a Ollama y control de acceso (`apps/api`, capas `routes` → `services` → `repositories`). |
| PostgreSQL + pgvector | Datos oficiales del catálogo, inventario, precios, categorías e índice vectorial (`product_embeddings`). |
| Ollama (`bge-m3`) | Producir vectores del texto de consulta y de los documentos indexados. |
| Ollama (`qwen3:1.7b`) | Redactar la respuesta usando únicamente los datos disponibles y las reglas del negocio. |

## 4. Casos de uso y estrategia de consulta

| Mensaje del cliente | Recuperación preferida |
|---|---|
| «Necesito una laptop para programar» | Embeddings + similitud semántica. |
| «Muéstrame productos de menos de S/ 200» | Filtro SQL por precio. |
| «¿Tienen el SKU-105?» | Búsqueda exacta por SKU. |
| «Una laptop para programar por menos de S/ 2500» | Búsqueda híbrida: semántica + filtro de precio. |
| «¿Este artículo está disponible?» | Consulta del stock actual a PostgreSQL. |
| «¿Cuáles son sus políticas de devolución?» | Recuperación documental si la tienda provee esas políticas. |
| «¿Dónde está mi pedido?» | Requiere sesión autenticada, autorización y consulta mediante el servicio de pedidos. **No implementarlo inicialmente sin aprobación.** |

No enviar todas las consultas indiscriminadamente al buscador vectorial. Las condiciones exactas (precio, marca, categoría, SKU, stock) se resuelven con reglas y filtros verificables. No confiar únicamente en un LLM para producir SQL ni ejecutar SQL generado libremente por un modelo.

## 5. Flujo de indexación de productos

1. Leer de PostgreSQL productos elegibles para indexar.
2. Construir un texto representativo por producto usando campos como nombre, categoría, descripción y atributos técnicos relevantes.
3. Generar embeddings con el **mismo modelo y configuración** que se usarán para las consultas de los usuarios.
4. Guardar en el índice vectorial el vector y metadatos mínimos: `product_id`, versión de contenido y, cuando proceda, filtros indexables.
5. Registrar el estado de indexación y manejar reintentos de errores transitorios.
6. Actualizar o eliminar vectores cuando los productos cambien de descripción o sean retirados del catálogo.

No indexar datos personales de clientes, tokens, contraseñas ni información que no deba exponerse. Los cambios de precio y stock deben reflejarse en PostgreSQL y consultarse en tiempo real al responder, sin exigir reindexación para cada variación numérica.

**Importante:** determinar y validar la dimensionalidad de los vectores al crear la colección del índice vectorial; no mezclar embeddings de modelos distintos en una misma colección sin migración completa.

## 6. Flujo de atención de una consulta

1. Recibir el mensaje desde React por `POST /api/chat`.
2. Validar longitud, formato, tasa de solicitudes y contexto de sesión.
3. Recortar el historial (últimos 5 turnos, 500 caracteres por mensaje) y reconstruir el estado conversacional a partir de él —sin persistencia—: filtros vigentes (merge por campo con tri-estado: valor, heredar, borrar), SKU ya citados por el asistente y tema activo.
4. Clasificar la intención del mensaje con reglas deterministas (0 ms, sin LLM): `NEW_QUERY` (tema nuevo), `FOLLOW_UP` (continuidad) o `DETAIL_QUERY` (detalle de un producto mostrado).
5. Decidir la consulta de recuperación según la intención: texto de búsqueda (solo el mensaje en temas nuevos y detalles referenciados; mensaje + turno previo en seguimientos), filtros (solo los del mensaje en `NEW_QUERY`; merge por campo en el resto) y exclusión de los SKU ya citados cuando el usuario pide alternativas («otros?», «más baratos»); en `DETAIL_QUERY` nunca se excluye.
6. Convertir el texto de consulta a embedding (una sola llamada a `bge-m3`).
7. Recuperar candidatos del índice vectorial y aplicar filtros de negocio; si la exclusión no deja candidatos, responder «ya te mostré todas las opciones…» sin invocar al LLM; si no hay exclusión, respaldos por SKU exacto y después sin filtros.
8. Obtener productos y atributos **actuales** desde PostgreSQL mediante consultas parametrizadas.
9. Construir un contexto RAG acotado con los resultados confiables y el mensaje del cliente.
10. Invocar el LLM (Ollama `qwen3:1.7b`) indicando que no invente precios, stock, políticas, promociones ni características.
11. Devolver una respuesta estructurada, idealmente con identificadores de productos citados para renderizarlos desde el frontend.
12. Ante ausencia de resultados o problemas del proveedor, ofrecer una respuesta de respaldo explícita, sin afirmar datos no verificados.

### Contrato HTTP implementado

Solicitud (`apps/api/app/schemas/inputs.py` → `ChatInput`):

```http
POST /api/chat
Content-Type: application/json
Origin: http://127.0.0.1:5173
```

```json
{
  "message": "Busco una laptop para programar por menos de S/ 2500",
  "history": [
    { "role": "user", "content": "hola" },
    { "role": "assistant", "content": "¡Hola! ¿Qué necesitas?" }
  ]
}
```

`message` admite 1 a 1000 caracteres; `history` es opcional (máx. 20 turnos enviados, el servidor conserva los últimos 5 y trunca cada contenido a 500 caracteres). No hay `conversationId`: el historial vive en el cliente.

Respuesta (`ChatAnswer`; `products` incluye **solo los productos cuyo SKU aparece en `reply`**, en orden de similitud — el modelo debe citar el SKU de cada producto que recomienda):

```json
{
  "reply": "Encontré opciones que podrían ajustarse a tu presupuesto.",
  "products": [
    {
      "id": 1,
      "name": "Laptop Atlas 14",
      "sku": "SKU-105",
      "slug": "atlas-14",
      "imageUrl": "/images/atlas-14.jpg",
      "priceCents": 229990,
      "currency": "PEN",
      "stock": 12
    }
  ]
}
```

Errores con el formato estándar `{error:{code,message}}`: `INVALID_INPUT`, `ORIGIN_REJECTED`, `RATE_LIMITED` (20 req/min), `CHAT_UNAVAILABLE` (503, Ollama caído).

## 7. Configuración y credenciales

Variables de entorno reales (`.env` en la raíz del monorepo; `.env.example` documenta las claves):

```dotenv
OLLAMA_URL=http://127.0.0.1:11434
OLLAMA_EMBED_MODEL=bge-m3
OLLAMA_CHAT_MODEL=qwen3:1.7b
OLLAMA_KEEP_ALIVE=30m
OLLAMA_EMBED_TIMEOUT=30
OLLAMA_CHAT_TIMEOUT=120

CHAT_TOP_K=5
CHAT_HISTORY_MAX=5
CHAT_HISTORY_MESSAGE_LIMIT=500
CHAT_RATE_LIMIT=20
CHAT_RATE_WINDOW=60
```

- No hay claves de API: Ollama corre localmente y solo el backend lo contacta por HTTP.
- Mantener `.env` fuera de Git y proporcionar un `.env.example` sin secretos reales.
- Los identificadores de modelo son parametrizables por variable de entorno; no codificarlos en la lógica de negocio.
- Comprobar latencia (qwen3:1.7b puede tardar segundos), errores de conexión y agotamiento de memoria. La API responde `503 CHAT_UNAVAILABLE` si Ollama no está disponible, sin caer la interfaz.
- Incorporar límites de tiempo, registro de errores sin datos sensibles y un mensaje de recuperación para el usuario.

## 8. Seguridad, privacidad y fiabilidad

- Validar entradas tanto en frontend como en backend; la validación del backend es obligatoria.
- Implementar *rate limiting* para evitar abuso y agotamiento de cuota.
- Usar HTTPS en conexiones externas y restringir el acceso a PostgreSQL/Qdrant desde la red pública.
- Aplicar acceso por rol y verificación de propiedad antes de mostrar cualquier pedido o dato personal.
- No permitir que el LLM ejecute consultas SQL arbitrarias ni acciones de compra o devolución sin un flujo autorizado.
- Tratar el contenido recuperado como **datos no confiables**: puede contener instrucciones maliciosas (*prompt injection*).
- Mantener delimitación explícita entre instrucciones del sistema, mensaje del usuario y documentos recuperados.
- Minimizar datos enviados al proveedor externo; revisar condiciones de tratamiento de datos antes de producción.
- Evitar afirmar disponibilidad o promociones sin verificarlas en la base de datos.
- Registrar métricas operativas sin almacenar secretos ni historiales innecesarios.

## 9. Recomendaciones para el agente que implemente el proyecto

1. **Inspeccionar primero el repositorio existente.** Identificar framework, estructura, modelos de datos, rutas, autenticación y convenciones. No reemplazar funcionalidades sin justificación.
2. Trabajar en **TypeScript** para backend y frontend cuando corresponda; respetar los patrones del proyecto.
3. Separar módulos de `chat`, `retrieval`, `embeddings`, `ollama`, `catalog` e `indexing` (ya presentes en `apps/api/app/{services,repositories,core}`).
4. Encapsular el proveedor de modelos tras interfaces/adaptadores (`app/core/ollama.py`) para poder cambiar de modelo o proveedor sin reescribir la lógica de negocio.
5. Evitar suposiciones sobre el esquema de PostgreSQL: consultar las entidades reales antes de escribir SQL o migraciones.
6. Implementar recuperadores híbridos con filtros autorizados y consultas parametrizadas.
7. Diseñar la respuesta del backend de manera que React pueda presentar tarjetas enlazadas a productos reales.
8. No introducir Qdrant ni otro servicio adicional: pgvector ya cubre la escala actual (la extensión está instalada en el contenedor `rag-postgres`).
9. Introducir cambios pequeños, comprobables y reversibles; agregar pruebas y documentación por componente.
10. No introducir **n8n** ni otros orquestadores visuales como requisito.
11. No inventar políticas de ventas, plazos de entrega, esquemas o requisitos empresariales no proporcionados. Señalar las decisiones pendientes.

## 10. Plan incremental de desarrollo

> **Estado (2026-12-17):** las fases 1 a 4 están **implementadas** con Ollama local + pgvector (ver §2 «Confirmado»). La fase 5 queda pendiente.

### Fase 1 — Conexión con el proveedor de modelos ✅

- `app/core/ollama.py` llama a `POST /api/embeddings` (bge-m3) y `POST /api/chat` (qwen3:1.7b) con `keep_alive` y timeouts configurables.
- Sin credenciales; fallos traducidos a `503 CHAT_UNAVAILABLE`.

**Criterio de aceptación:** se reciben respuestas de texto y embeddings sin exponer credenciales al cliente.

### Fase 2 — Indexación y recuperación ✅

- Migración Alembic `0002_chat_rag`: extensión `vector`, tabla `product_embeddings` (`product_id`, `embedding vector(1024)`, `content_hash`, `updated_at`) e índice HNSW de coseno.
- `app/services/indexing.py`: documento por producto (nombre, marca, categoría, SKU, descripción, características — **sin precio ni stock**), hash SHA-256 para re-embeber solo lo que cambia; ganchos en el panel y en `db:seed`, más `npm run db:index`.
- `app/repositories/retrieval.py`: orden por `embedding <=> consulta` con filtros SQL (precio, categoría, SKU, disponibilidad, publicado) y respaldo sin filtro.

**Criterio de aceptación:** las búsquedas devuelven productos pertinentes y atributos vigentes.

### Fase 3 — RAG conversacional ✅

- `POST /api/chat` (`app/api/routes/rag.py`) con rate limit, validación Pydantic y flujo en `app/services/rag.py`.
- Prompt de sistema en español con prohibición explícita de inventar precios, stock, características o políticas; contexto con precio y stock actuales leídos de PostgreSQL. Primera regla de alcance: solo consultas de tienda; las peticiones ajenas (código, tareas, información general) se rechazan con «Solo puedo ayudarte con productos de Nodo Tecnología…», mientras que saludos y cortesía se responden con naturalidad.
- Red de seguridad determinista (`MIN_RELEVANCE_SCORE = 0.33` en `app/services/rag.py`): si el mejor score de recuperación queda por debajo del umbral (medido: ajenas 0.22–0.31, saludos 0.35–0.39, catálogo 0.36–0.59), se devuelve la frase de rechazo fija sin invocar al LLM. qwen3:1.7b no siempre obedece el prompt con peticiones directas, por eso el corte es por similitud.
- Respuesta `{reply, products[]}` con los productos citados.
- Estado conversacional derivado en cada petición (sin persistencia): `derive_state` reconstruye filtros, SKU citados y tema activo desde el historial; `classify_intent` asigna `NEW_QUERY` / `FOLLOW_UP` / `DETAIL_QUERY` con reglas puras (patrones de cambio, alternativas y detalle; cambio de categoría y término de catálogo con determinante); `plan_search` decide texto de búsqueda, merge de filtros por campo (con borrado explícito tipo «quita el precio») y exclusión de mostrados, con respuesta dedicada «ya te mostré todas las opciones…» cuando no queda alternativa.

**Criterio de aceptación:** el chatbot contesta preguntas reales sobre el catálogo, reconoce cuando la información es insuficiente y no cumple peticiones ajenas a la tienda.

### Fase 4 — Integración en React ✅

- `apps/web/src/chat.tsx`: el widget de la tienda envía el mensaje real y el historial (máx. 5 turnos) a `/api/chat`, renderiza `reply` y tarjetas enlazadas a `/productos/:slug`, con estados de carga, error/reintento y abort.
- El panel admin conserva sus vistas demo. **Cerrar chat** limpia el historial.

**Criterio de aceptación:** un usuario puede consultar productos desde la tienda sin abandonar el sitio.

### Fase 5 — Evaluación y endurecimiento (pendiente)

- Crear una batería de consultas en español: semánticas, exactas, mixtas, ambiguas y fuera de catálogo.
- Medir pertinencia de recuperación, fidelidad de respuesta, latencia y errores.
- Probar controles de seguridad, inyección de instrucciones y acceso indebido a datos.
- Documentar despliegue y proceso de actualización del índice (parcialmente cubierto en README).

**Criterio de aceptación:** el sistema no revela datos sensibles ni inventa hechos de negocio en los casos de prueba, y se conocen sus limitaciones de coste y disponibilidad.

## 11. Pruebas mínimas

- Consulta semántica: «Busco una computadora para estudiar programación».
- Consulta exacta: «¿Tienen el SKU-105?».
- Consulta híbrida: «Laptop para programar por menos de S/ 2500».
- Producto inexistente: respuesta transparente sin inventar alternativas.
- Producto agotado: verificación con stock real.
- Precio cambiado: respuesta basada en PostgreSQL y no en texto indexado obsoleto.
- Solicitud de datos de pedido de otro cliente: acceso denegado.
- Error de OpenRouter o límite 429: manejo controlado sin caída de la interfaz.
- Entrada hostil con instrucciones incrustadas: el chatbot no debe obedecerlas.
- Cambio de tema: «¿Tienen audífonos menos de S/ 30?» → «y una laptop para programar» busca solo la laptop, sin el precio viejo.
- Alternativas: tras citar SKU-105, «¿otros?» no vuelve a mostrarlo; si no queda nada, responde «ya te mostré todas las opciones…».
- Detalle: «háblame más de la Laptop Atlas» recupera el producto ya mostrado (la exclusión no aplica).

## 12. Información pendiente antes de consolidar decisiones

- ~~Estructura exacta del repositorio, endpoints disponibles y esquema de tablas de PostgreSQL.~~ **Resuelto:** monorepo FastAPI + React con esquema Alembic descrito en `README.md`.
- Tamaño previsto del catálogo y frecuencia de actualización (hoy: 8 productos; el índice HNSW aguanta catálogos mucho mayores).
- ~~Modelo de texto y modelo de embeddings definitivos.~~ **Resuelto:** `qwen3:1.7b` y `bge-m3` vía Ollama local.
- ~~Índice vectorial definitivo.~~ **Resuelto:** pgvector en PostgreSQL.
- Políticas comerciales verificadas, documentación de ayuda y condiciones de envío (el prompt prohíbe inventarlas).
- Requisitos de persistencia de conversaciones (hoy: historial solo en cliente, ventana de 5).
- Si una versión posterior habilitará herramientas transaccionales para carrito y pedidos.
- Fase 5: batería de evaluación de pertinencia y latencia.

---

**Directriz final para el agente:** priorizar una implementación simple, segura y verificable del flujo **consulta → recuperación semántica/híbrida → datos oficiales de PostgreSQL → respuesta del LLM → React**. La solución debe funcionar **sin n8n**. Antes de tomar decisiones que dependan del repositorio o de capacidades actuales del proveedor, verificarlas en las fuentes correspondientes.
