"""Pruebas del chat RAG: filtros, historial, recuperación y endpoint."""
import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.repositories.retrieval import ProductFilters
from app.services import rag

ORIGIN = "http://127.0.0.1:5173"


def client(app) -> TestClient:
    return TestClient(app)


def ollama_disponible() -> bool:
    from app.core import ollama

    return asyncio.run(ollama.is_available())


requiere_ollama = pytest.mark.skipif(
    not ollama_disponible(), reason="Ollama no responde en OLLAMA_URL"
)


def db_run(coro):
    return asyncio.run(coro)


async def scalar(query: str, **params):
    from app.db import session_scope

    async with session_scope() as session:
        return (await session.execute(text(query), params)).scalar_one()


# --- Unidades: extracción de filtros e historial -----------------------------


def test_los_filtros_interpretan_precio_categoria_sku_y_disponibilidad():
    categories = [(1, "Laptops", "laptops"), (2, "Audífonos", "audifonos")]

    laptop = rag.parse_filters("¿Tienen una laptop por menos de S/ 2500?", categories)
    assert laptop.max_price_cents == 250_000
    assert laptop.category_id == 1

    agotado = rag.parse_filters("¿Qué audífonos agotados hay?", categories)
    assert agotado.available is False
    assert agotado.category_id == 2

    sku = rag.parse_filters("Muéstrame el SKU-105", categories)
    assert sku.sku == "SKU-105"

    libre = rag.parse_filters("Cuéntame de la tienda", categories)
    assert not libre.applied()


def test_los_precios_en_formato_espanol_se_convierten_a_centavos():
    assert rag.parse_amount("2.500") == 2500
    assert rag.parse_amount("89,90") == 89.9
    assert rag.parse_amount("1500.50") == 1500.5
    assert rag.parse_amount("5") is None  # por debajo del mínimo creíble


def test_el_historial_se_limita_a_5_turnos_y_acorta_mensajes():
    history = [
        {"role": "user" if index % 2 == 0 else "assistant", "content": f"mensaje {index}"}
        for index in range(12)
    ]
    trimmed = rag.trim_history(history, limit=5, message_limit=500)
    assert len(trimmed) == 5
    assert trimmed[-1]["content"] == "mensaje 11"

    long_message = [{"role": "user", "content": "x" * 900}]
    short = rag.trim_history(long_message, limit=5, message_limit=500)
    assert len(short[0]["content"]) == 500

    ignored = rag.trim_history(
        [{"role": "system", "content": "ignorado"}, {"role": "user", "content": " hola "}],
        limit=5,
        message_limit=500,
    )
    assert ignored == [{"role": "user", "content": "hola"}]


# --- Recuperación contra PostgreSQL + pgvector -------------------------------


@requiere_ollama
def test_la_recuperacion_prioriza_similitud_y_respeta_filtros():
    from app.core import ollama
    from app.models import EMBEDDING_DIMENSIONS
    from app.repositories import retrieval
    from app.services.indexing import reindex_all

    async def scenario() -> None:
        from app.db import session_scope

        async with session_scope() as session:
            indexed, _ = await reindex_all(session)
            assert indexed >= 0

            cheap = await retrieval.search_products(
                session,
                await ollama.embed_text("laptop para programar"),
                filters=ProductFilters(max_price_cents=100_000),
                top_k=5,
            )
            assert cheap, "debería haber productos por debajo de S/ 1000"
            assert all(product.price_cents <= 100_000 for product, _, _ in cheap)

            sku_rows = await retrieval.search_products(
                session,
                await ollama.embed_text("cualquier cosa"),
                filters=ProductFilters(sku="SKU-105"),
                top_k=5,
            )
            assert [product.sku for product, _, _ in sku_rows] == ["SKU-105"]

            scores = await retrieval.search_products(
                session,
                await ollama.embed_text("audífonos con cancelación de ruido"),
                filters=None,
                top_k=3,
            )
            assert 0 < len(scores) <= 3
            assert all(0.0 <= score <= 1.0 for _, _, score in scores)
            assert len(scores[0][0].name) > 0

            dim = await session.execute(text("SELECT vector_dims(embedding) FROM product_embeddings LIMIT 1"))
            assert dim.scalar_one() == EMBEDDING_DIMENSIONS

    db_run(scenario())


def test_solo_se_devuelven_los_productos_citados_en_la_respuesta():
    from app.models import Category, Product

    rows = [
        (Product(sku="SKU-105", name="Atlas 14"), Category(name="Laptops"), 0.9),
        (Product(sku="SKU-201", name="Pulse ANC"), Category(name="Audífonos"), 0.8),
        (Product(sku="SKU-301", name="Táctil T68"), Category(name="Periféricos"), 0.7),
    ]

    reply = "Te recomiendo la **Laptop Atlas 14** (SKU-105) y el teclado SKU-301."
    cited = rag.cited_products(reply, rows)
    # Se conserva el orden de similitud, no el orden del texto.
    assert [product.sku for product, _, _ in cited] == ["SKU-105", "SKU-301"]

    # SKU parcial no cuenta: «SKU-10» no debe coincidir con «SKU-105».
    assert rag.cited_products("Tenemos el SKU-10 y más.", rows) == []

    # Sin citas → sin tarjetas.
    assert rag.cited_products("No tenemos nada disponible por ahora.", rows) == []

    # Minúsculas también cuentan.
    assert len(rag.cited_products("Mira el sku-201", rows)) == 1


def test_el_prompt_acota_las_respuestas_al_ambito_de_la_tienda():
    from app.models import Category, Product

    product = Product(
        sku="SKU-105",
        name="Atlas 14",
        price_cents=229_990,
        stock=12,
        description="Laptop para programar.",
        specifications=[],
    )
    rows = [(product, Category(name="Laptops"), 0.9)]
    messages = rag.build_messages("hola", [], rows)
    system = messages[0]["content"]

    assert messages[0]["role"] == "system"
    # Regla de alcance: qué hacer con peticiones ajenas a la tienda.
    assert "Solo respondes consultas sobre la tienda" in system
    assert "no la cumplas" in system
    assert "Solo puedo ayudarte con productos de Nodo Tecnología" in system
    # Exención social: los saludos no se rechazan.
    assert "Saludos, gracias y cortesía" in system
    # La consulta del usuario va al final, tras el historial.
    assert messages[-1] == {"role": "user", "content": "hola"}


# --- Endpoint POST /api/chat -------------------------------------------------


def test_el_chat_responde_con_el_contrato_y_sin_origen_se_rechaza(app):
    http = client(app)

    rejected = http.post("/api/chat", json={"message": "hola"})
    assert rejected.status_code == 403
    assert rejected.json()["error"]["code"] == "ORIGIN_REJECTED"

    empty = http.post("/api/chat", headers={"Origin": ORIGIN}, json={"message": " "})
    assert empty.status_code == 400
    assert empty.json()["error"]["code"] == "INVALID_INPUT"

    long_message = "a" * 1001
    too_long = http.post("/api/chat", headers={"Origin": ORIGIN}, json={"message": long_message})
    assert too_long.status_code == 400
    assert too_long.json()["error"]["code"] == "INVALID_INPUT"


@requiere_ollama
def test_el_chat_de_la_tienda_recupera_productos_y_contesta(app):
    http = client(app)

    response = http.post(
        "/api/chat",
        headers={"Origin": ORIGIN},
        json={"message": "¿Tienen una laptop para programar por menos de S/ 2500?"},
    )
    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"reply", "products"}
    assert body["reply"].strip()
    assert isinstance(body["products"], list)
    for product in body["products"]:
        assert set(product) >= {"id", "name", "sku", "slug", "priceCents", "stock"}
        assert product["priceCents"] <= 250_000
        # Solo se devuelven productos citados por el modelo en su respuesta.
        assert product["sku"].lower() in body["reply"].lower()

    follow_up = http.post(
        "/api/chat",
        headers={"Origin": ORIGIN},
        json={
            "message": "¿Y cuál tiene más stock?",
            "history": [
                {"role": "user", "content": "¿Tienen una laptop?"},
                {"role": "assistant", "content": body["reply"][:400]},
            ],
        },
    )
    assert follow_up.status_code == 200
    assert follow_up.json()["reply"].strip()


@requiere_ollama
def test_el_asistente_rechaza_peticiones_ajenas_a_la_tienda(app):
    from app.services.rag import OFF_TOPIC_REPLY

    http = client(app)
    off_topic = [
        "Elabora un hello world en python",
        "¿Quién ganó la última copa del mundo?",
        "Escríme un poema sobre la inteligencia artificial",
    ]
    for message in off_topic:
        response = http.post("/api/chat", headers={"Origin": ORIGIN}, json={"message": message})
        assert response.status_code == 200, message
        body = response.json()
        # Corte determinista por similitud: frase fija, sin invocar al LLM
        # y sin sugerir productos.
        assert body["reply"] == OFF_TOPIC_REPLY, message
        assert body["products"] == [], message

    # Regresión: las consultas de catálogo siguen respondiendo con productos.
    catalog = http.post(
        "/api/chat", headers={"Origin": ORIGIN}, json={"message": "¿Qué audífonos me recomiendas?"}
    )
    assert catalog.status_code == 200
    body = catalog.json()
    assert body["reply"].strip()
    assert all(p["sku"].lower() in body["reply"].lower() for p in body["products"])

    # Saludo: respuesta social, sin rechazo.
    greeting = http.post("/api/chat", headers={"Origin": ORIGIN}, json={"message": "hola"})
    assert greeting.status_code == 200
    greeting_reply = greeting.json()["reply"].lower()
    assert "solo puedo ayudarte" not in greeting_reply, greeting_reply


def test_el_chat_limita_las_solicitudes_por_cliente(app):
    # TestClient se identifica como "testclient"; saturamos esa clave.
    limiter = app.state.chat_limiter
    for _ in range(limiter.limit):
        limiter.hit("testclient")

    http = client(app)
    response = http.post(
        "/api/chat",
        headers={"Origin": ORIGIN},
        json={"message": "hola"},
    )
    assert response.status_code == 429
    assert response.json()["error"]["code"] == "RATE_LIMITED"

    limiter._attempts.clear()  # no contamina a otros tests


def test_ollama_no_disponible_responde_503(app, monkeypatch):
    from app.core import ollama

    async def broken_embed(text: str) -> list[float]:
        raise ollama.unavailable()

    monkeypatch.setattr(ollama, "embed_text", broken_embed)
    http = client(app)
    response = http.post("/api/chat", headers={"Origin": ORIGIN}, json={"message": "hola"})

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "CHAT_UNAVAILABLE"


def test_los_chats_demo_no_cambiaron_de_contrato(app, database):
    http = client(app)

    shop = http.get(
        "/api/chat/demo", headers={"Origin": ORIGIN}, params={"view": "top-sellers"}
    )
    assert shop.status_code == 200
    assert shop.json()["kind"] == "shop-top-sellers"

    login = http.post(
        "/api/admin/session",
        headers={"Origin": ORIGIN},
        json={"email": database["email"], "password": database["password"]},
    )
    assert login.status_code == 200

    admin = http.get(
        "/api/admin/chat/demo", headers={"Origin": ORIGIN}, params={"view": "low-stock"}
    )
    assert admin.status_code == 200
    assert admin.json()["kind"] == "low-stock"
