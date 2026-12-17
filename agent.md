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
- Se utilizará **OpenRouter** para consumir modelos de IA mediante API.
- Se desea un **modelo de texto** para conversar y un **modelo de embeddings** para recuperación semántica.
- El desarrollo está orientado al stack **React + FastAPI (Python) + TypeScript + PostgreSQL**.
- La clave API de OpenRouter debe almacenarse **exclusivamente en el backend**.
- **No integrar n8n** en la solución, la arquitectura, el despliegue ni las instrucciones.

### Propuestas iniciales (no tratarlas como decisiones irrevocables)

- **Motor de búsqueda vectorial:** Qdrant, manteniendo PostgreSQL como fuente de verdad de los productos.
- **Estrategia de consulta:** búsqueda híbrida (coincidencia semántica + filtros estructurados en PostgreSQL).
- **Modelos iniciales:** parametrizar los identificadores de OpenRouter mediante variables de entorno, priorizando opciones gratuitas aptas para pruebas. **Verificar disponibilidad, precios, límites y soporte de embeddings antes de seleccionarlos**; no codificar permanentemente identificadores asumidos.
- **Operaciones transaccionales** (agregar al carrito, cambios de pedido, devoluciones): fuera del alcance de la primera versión, salvo autorización explícita.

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
        │ API de embeddings │          │ PostgreSQL               │
        │ vía OpenRouter    │          │ Catálogo, stock,    │
        │ (consulta a vector)│         │ precio, pedidos, etc│
        └─────────┬─────────┘          └──────────┬──────────┘
                  │                               │
                  ▼                               │
        ┌───────────────────┐                     │
        │ Índice vectorial  │                     │
        │ Qdrant (opcional) │                     │
        │ IDs + similitud   │                     │
        └─────────┬─────────┘                     │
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
                     │ LLM vía OpenRouter      │
                     │ Respuesta en español    │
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
| FastAPI + Python | Orquestación de consultas, validación, recuperación, construcción del contexto, llamadas a OpenRouter y control de acceso (`apps/api`, capas `routes` → `services` → `repositories`). |
| PostgreSQL | Datos oficiales del catálogo, inventario, precios, categorías y demás datos de negocio. |
| OpenRouter (embeddings) | Producir vectores del texto de consulta y textos indexables. |
| Qdrant u otro índice vectorial | Recuperar identificadores candidatos por similitud semántica, sujeto a disponibilidad y decisión técnica. |
| OpenRouter (LLM) | Redactar la respuesta usando únicamente los datos disponibles y las reglas del negocio. |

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
3. Identificar si la consulta requiere búsqueda semántica, filtros estructurados, información documental o una combinación.
4. Convertir la parte semántica de la consulta a embedding, solo cuando corresponda.
5. Recuperar candidatos del índice vectorial (si existe) y aplicar filtros de negocio.
6. Obtener productos y atributos **actuales** desde PostgreSQL mediante consultas parametrizadas.
7. Construir un contexto RAG acotado con los resultados confiables y el mensaje del cliente.
8. Invocar el LLM de OpenRouter indicando que no invente precios, stock, políticas, promociones ni características.
9. Devolver una respuesta estructurada, idealmente con identificadores de productos citados para renderizarlos desde el frontend.
10. Ante ausencia de resultados o problemas del proveedor, ofrecer una respuesta de respaldo explícita, sin afirmar datos no verificados.

### Contrato HTTP inicial propuesto

Solicitud:

```http
POST /api/chat
Content-Type: application/json
```

```json
{
  "message": "Busco una laptop para programar por menos de S/ 2500",
  "conversationId": "opcional-id-de-sesion"
}
```

Respuesta orientativa:

```json
{
  "reply": "Encontré opciones que podrían ajustarse a tu presupuesto.",
  "products": [
    {
      "id": 101,
      "name": "Producto obtenido de PostgreSQL",
      "price": 2299.90,
      "currency": "PEN",
      "available": true
    }
  ],
  "conversationId": "id-de-sesion"
}
```

Este contrato es una **propuesta**, no una definición confirmada del esquema existente. Adaptarlo a las entidades, nombres y rutas reales del repositorio antes de implementarlo.

## 7. Configuración y credenciales

Definir variables de entorno equivalentes a:

```dotenv
OPENROUTER_API_KEY=REEMPLAZAR_EN_ENTORNO_SEGURO
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
OPENROUTER_CHAT_MODEL=MODELO_DE_TEXTO_VERIFICADO
OPENROUTER_EMBEDDING_MODEL=MODELO_DE_EMBEDDINGS_VERIFICADO

DATABASE_URL=CONFIGURAR_SEGUN_EL_PROYECTO
QDRANT_URL=http://localhost:6333
QDRANT_API_KEY=OPCIONAL_SEGUN_DESPLIEGUE

CHAT_MAX_MESSAGE_LENGTH=1000
CHAT_RETRIEVAL_TOP_K=5
```

- La API Key **nunca** debe incluirse en React ni exponerse mediante respuestas HTTP, registros o repositorios.
- Mantener `.env` fuera de Git y proporcionar un `.env.example` sin secretos reales.
- Una única API Key de OpenRouter puede autorizar el uso de varios modelos según disponibilidad y permisos de la cuenta.
- Comprobar límites, cuota, errores 429, latencia y fallos de proveedor. **No asumir capacidad gratuita ilimitada.**
- Incorporar límites de tiempo, reintentos prudentes, registro de errores sin datos sensibles y un mensaje de recuperación para el usuario.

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
3. Separar módulos de `chat`, `retrieval`, `embeddings`, `openrouter`, `catalog` y `indexing`, o sus equivalentes según la arquitectura encontrada.
4. Encapsular OpenRouter tras interfaces/adaptadores para poder cambiar de modelo o proveedor sin reescribir la lógica de negocio.
5. Evitar suposiciones sobre el esquema de PostgreSQL: consultar las entidades reales antes de escribir SQL o migraciones.
6. Implementar recuperadores híbridos con filtros autorizados y consultas parametrizadas.
7. Diseñar la respuesta del backend de manera que React pueda presentar tarjetas enlazadas a productos reales.
8. No introducir Qdrant ni otro servicio adicional hasta comprobar si la escala del catálogo y los requisitos justifican su despliegue. Si se adopta Qdrant, documentar su puesta en marcha y sincronización.
9. Introducir cambios pequeños, comprobables y reversibles; agregar pruebas y documentación por componente.
10. No introducir **n8n** ni otros orquestadores visuales como requisito.
11. No inventar políticas de ventas, plazos de entrega, esquemas o requisitos empresariales no proporcionados. Señalar las decisiones pendientes.

## 10. Plan incremental de desarrollo

### Fase 1 — Conexión con OpenRouter

- Crear una API Key y configurarla en el backend.
- Verificar una petición sencilla de texto.
- Verificar el endpoint de embeddings con el modelo elegido y registrar su dimensionalidad.
- Manejar fallos, cuotas y tiempos de espera.

**Criterio de aceptación:** se reciben respuestas de texto y embeddings sin exponer credenciales al cliente.

### Fase 2 — Indexación y recuperación

- Inspeccionar el esquema de productos en PostgreSQL.
- Construir el proceso de indexación inicial.
- Implementar búsqueda semántica con resultados ligados a `product_id`.
- Añadir filtros exactos por precio, stock y categoría donde existan los datos.

**Criterio de aceptación:** las búsquedas devuelven productos pertinentes y atributos vigentes.

### Fase 3 — RAG conversacional

- Implementar `POST /api/chat`.
- Preparar un prompt de sistema con prohibición explícita de inventar información comercial.
- Enviar al LLM contexto limitado y relevante.
- Devolver respuesta textual y referencias a productos.

**Criterio de aceptación:** el chatbot contesta preguntas reales sobre el catálogo y reconoce cuando la información es insuficiente.

### Fase 4 — Integración en React

- Crear el widget de chat y manejar estados de interfaz.
- Mostrar los productos recuperados con sus enlaces reales.
- Mantener contexto conversacional de forma controlada.
- Implementar fallback cuando el proveedor no responda.

**Criterio de aceptación:** un usuario puede consultar productos desde la tienda sin abandonar el sitio.

### Fase 5 — Evaluación y endurecimiento

- Crear una batería de consultas en español: semánticas, exactas, mixtas, ambiguas y fuera de catálogo.
- Medir pertinencia de recuperación, fidelidad de respuesta, latencia, errores y consumo de cuotas.
- Probar controles de seguridad, inyección de instrucciones y acceso indebido a datos.
- Documentar despliegue, variables de entorno y proceso de actualización del índice.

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

## 12. Información pendiente antes de consolidar decisiones

- Estructura exacta del repositorio, endpoints disponibles y esquema de tablas de PostgreSQL.
- Tamaño previsto del catálogo y frecuencia de actualización.
- Modelo de texto y modelo de embeddings definitivos; límites y costes actuales de OpenRouter.
- Índice vectorial definitivo (Qdrant u otra estrategia apropiada al volumen de productos).
- Políticas comerciales verificadas, documentación de ayuda y condiciones de envío.
- Requisitos de autenticación, persistencia de conversaciones y tratamiento de datos.
- Si una versión posterior habilitará herramientas transaccionales para carrito y pedidos.

---

**Directriz final para el agente:** priorizar una implementación simple, segura y verificable del flujo **consulta → recuperación semántica/híbrida → datos oficiales de PostgreSQL → respuesta del LLM → React**. La solución debe funcionar **sin n8n**. Antes de tomar decisiones que dependan del repositorio o de capacidades actuales del proveedor, verificarlas en las fuentes correspondientes.
