"""Pruebas del chat RAG: filtros, historial, recuperación y endpoint."""
import asyncio

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.repositories.retrieval import ProductFilters
from app.seed import CATEGORIES as SEED_CATEGORIES, PRODUCTS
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


# --- Unidades: estado conversacional del chat --------------------------------

CATS = [
    (index, category["name"], category["slug"])
    for index, category in enumerate(SEED_CATEGORIES, start=1)
]
NAMES = [product["name"] for product in PRODUCTS]
NAME_BY_SKU = {product["sku"]: product["name"] for product in PRODUCTS}


def history(*pairs: tuple[str, str | None]) -> list[dict[str, str]]:
    """Guion de turnos a partir de pares (usuario, asistente | None)."""
    turns: list[dict[str, str]] = []
    for user, reply in pairs:
        turns.append({"role": "user", "content": user})
        if reply:
            turns.append({"role": "assistant", "content": reply})
    return turns


def decide(turns, message):
    """Aplica el flujo de decisión puro del chat sobre un guion de turnos."""
    terms = rag.catalog_terms(NAMES, CATS)
    state = rag.derive_state(turns, CATS, terms)
    previous_user = next(
        (turn["content"] for turn in reversed(turns) if turn["role"] == "user"), ""
    )
    shown_names = [
        NAME_BY_SKU[sku] for sku in state.shown_products if sku in NAME_BY_SKU
    ]
    return rag.plan_search(
        message,
        previous_user,
        state,
        categories=CATS,
        terms=terms,
        shown_names=shown_names,
    )


def test_catalog_terms_conoce_nombres_y_categorias():
    terms = rag.catalog_terms(NAMES, CATS)
    assert {"laptop", "atlas", "monitor", "prisma", "audifonos", "usb"} <= terms
    assert {"audio", "audios", "computacion", "perifericos"} <= terms
    assert "programar" not in terms  # solo vocabulario del catálogo


def test_cited_skus_extrae_las_citas_del_asistente():
    reply = "Te recomiendo la Laptop Atlas 14 (SKU-105) y el Monitor Prisma (sku-106)."
    assert rag.cited_skus(reply) == {"SKU-105", "SKU-106"}
    assert rag.cited_skus("No tengo esa información disponible.") == set()
    assert rag.cited_skus("sku") == set()  # una mención incompleta no es cita


def test_los_filtros_se_pisan_se_heradan_y_se_borran_por_campo():
    previous = ProductFilters(max_price_cents=300_000, category_id=1)
    incoming = ProductFilters(max_price_cents=200_000)

    merged = rag.merge_filters(previous, incoming, set())
    assert merged.max_price_cents == 200_000  # el mensaje actual pisa el precio
    assert merged.category_id == 1  # lo no mencionado se conserva

    cleared = rag.parse_clears("quita el precio y sigue buscando")
    assert cleared == {"max_price_cents", "min_price_cents"}
    merged = rag.merge_filters(previous, ProductFilters(), cleared)
    assert merged.max_price_cents is None
    assert merged.category_id == 1  # el borrado solo afecta al campo pedido


def test_derive_state_acumula_filtros_y_muestra_skus():
    turns = history(
        ("laptops menos de S/ 3000", "Te recomiendo la Laptop Atlas 14 (SKU-105)."),
        ("¿y con más stock?", "La misma Laptop Atlas 14 tiene 12 unidades (SKU-105)."),
    )
    state = rag.derive_state(turns, CATS, rag.catalog_terms(NAMES, CATS))
    assert state.filters.max_price_cents == 300_000
    assert state.shown_products == {"SKU-105"}
    assert "laptop" in state.current_terms


def test_derive_state_resetea_el_estado_en_un_cambio_de_tema():
    turns = history(
        ("audífonos menos de S/ 30", "Audífonos Pulse ANC (SKU-201)."),
        ("y una laptop para programar", None),
    )
    state = rag.derive_state(turns, CATS, rag.catalog_terms(NAMES, CATS))
    assert not state.filters.applied()  # el precio viejo no viaja a la laptop
    assert "laptop" in state.current_terms
    assert state.shown_products == {"SKU-201"}  # los mostrados no se olvidan


@pytest.mark.parametrize(
    "turns, message, expected_intent, expect_concat, expected_excluded",
    [
        # Búsqueda inicial: el mensaje va tal cual.
        ((), "¿Tienen una laptop por menos de S/ 2500?", "new_query", False, set()),
        # Añadir un filtro en follow-up: se concatena y se hereda el contexto.
        (
            history(
                ("¿Tienen una laptop?", "Te recomiendo la Laptop Atlas 14 (SKU-105).")
            ),
            "¿Y por menos de S/ 2000?",
            "follow_up",
            True,
            set(),
        ),
        # Modificar un precio existente: manda el del mensaje actual.
        (
            history(("laptops menos de S/ 3000", None)),
            "¿y menos de S/ 2000?",
            "follow_up",
            True,
            set(),
        ),
        # Cambio de categoría con sustantivo propio: tema nuevo, sin filtros viejos.
        (
            history(
                ("¿Qué audífonos hay?", "Audífonos Pulse ANC (SKU-201).")
            ),
            "¿y una laptop para programar?",
            "new_query",
            False,
            set(),
        ),
        # Pide alternativas: se concatena el contexto y se excluye lo citado.
        (
            history(("¿Tienen laptops?", "Laptop Atlas 14 (SKU-105).")),
            "¿otros?",
            "follow_up",
            True,
            {"SKU-105"},
        ),
        # Detalle de un producto mostrado: mensaje propio, sin exclusión.
        (
            history(("¿Tienen laptops?", "Laptop Atlas 14 (SKU-105).")),
            "háblame más de la Laptop Atlas",
            "detail_query",
            False,
            set(),
        ),
        # Comparativo sobre lo mostrado: continuidad, sin excluir nada.
        (
            history(("¿Tienen laptops?", "Laptop Atlas 14 (SKU-105).")),
            "¿y cuál tiene más stock?",
            "follow_up",
            True,
            set(),
        ),
        # SKU explícito: detalle del producto exacto.
        (
            history(("¿Tienen laptops?", "Laptop Atlas 14 (SKU-105).")),
            "muéstrame el SKU-105",
            "detail_query",
            False,
            set(),
        ),
        # Referencia indirecta («la segunda»): necesita el historial.
        (
            history(("¿Tienen laptops?", "Laptop Atlas 14 (SKU-105).")),
            "¿qué procesador tiene la segunda?",
            "detail_query",
            True,
            set(),
        ),
        # Escenario medido: audífonos con precio → laptop, sin filtrar por precio.
        (
            history(
                (
                    "¿Tienen audífonos menos de S/ 30?",
                    "Audífonos Pulse ANC (SKU-201).",
                )
            ),
            "y una laptop para programar",
            "new_query",
            False,
            set(),
        ),
        # Saludo: sin contexto previo que concatenar.
        ((), "hola", "follow_up", False, set()),
        # Cambio de tema explícito.
        (
            history(("laptops menos de S/ 3000", "Laptop Atlas 14 (SKU-105).")),
            "cambiemos de tema: ¿qué audífonos hay?",
            "new_query",
            False,
            set(),
        ),
        # Otra marca: pide alternativas y excluye lo mostrado.
        (
            history(("¿Tienen laptops?", "Laptop Atlas 14 (SKU-105).")),
            "¿y en otra marca?",
            "follow_up",
            True,
            {"SKU-105"},
        ),
        # Presupuesto heredado hacia una categoría nueva suave.
        (
            history(("presupuesto de S/ 1500", None)),
            "¿y de audio?",
            "follow_up",
            True,
            set(),
        ),
        # Tras citar un SKU, «otros?» lo excluye y el SKU no se hereda como filtro.
        (
            history(("muéstrame el SKU-105", "Laptop Atlas 14 (SKU-105).")),
            "otros?",
            "follow_up",
            True,
            {"SKU-105"},
        ),
    ],
    ids=[
        "inicial",
        "añadir_filtro",
        "modificar_precio",
        "cambio_categoria",
        "alternativas",
        "detalle_nombre",
        "comparativo",
        "detalle_sku",
        "referencia_indirecta",
        "audifonos_a_laptop",
        "saludo",
        "cambio_tema_explicito",
        "otra_marca",
        "presupuesto_heredado",
        "sku_no_se_hereda",
    ],
)
def test_plan_search_decide_intencion_texto_y_exclusion(
    turns, message, expected_intent, expect_concat, expected_excluded
):
    intent, search_text, _filters, excluded = decide(turns, message)

    assert intent.value == expected_intent
    previous_user = next(
        (turn["content"] for turn in reversed(turns) if turn["role"] == "user"), ""
    )
    if expect_concat:
        assert search_text == f"{previous_user}\n{message}"
    else:
        assert search_text == message
    assert excluded == expected_excluded


def test_plan_search_pisa_y_hereda_filtros_por_campo():
    laptop_turns = history(
        ("¿Tienen una laptop por menos de S/ 2500?", "Laptop Atlas 14 (SKU-105).")
    )

    _intent, _text, filters, _excluded = decide(laptop_turns, "¿y por menos de S/ 2000?")
    assert filters.max_price_cents == 200_000

    _intent, _text, filters, _excluded = decide(laptop_turns, "¿y con más stock?")
    assert filters.max_price_cents == 250_000  # lo no mencionado se conserva

    audio_turns = history(("presupuesto de S/ 1500", None))
    _intent, _text, filters, _excluded = decide(audio_turns, "¿y de audio?")
    assert filters.max_price_cents == 150_000
    assert filters.category_id == dict(
        (name, index) for index, name, _slug in CATS
    )["Audio"]


def test_plan_search_borra_filtros_y_descarta_los_viejos():
    _intent, _text, filters, _excluded = decide(
        history(("laptops menos de S/ 3000", None)), "quita el precio"
    )
    assert filters.max_price_cents is None

    # Escenario medido: el precio de los audífonos no se aplica a la laptop.
    _intent, _text, filters, _excluded = decide(
        history(
            ("¿Tienen audífonos menos de S/ 30?", "Audífonos Pulse ANC (SKU-201).")
        ),
        "y una laptop para programar",
    )
    assert filters.max_price_cents is None
    assert filters.applied() is False


def test_plan_search_no_hereda_el_sku_y_excluye_lo_mostrado():
    turns = history(("muéstrame el SKU-105", "Laptop Atlas 14 (SKU-105)."))
    intent, _text, filters, excluded = decide(turns, "otros?")
    assert intent is rag.Intent.FOLLOW_UP
    assert filters.sku is None  # el SKU es una consulta puntual
    assert excluded == {"SKU-105"}

    # Con SKU explícito en el mensaje no se excluye nada.
    _intent, _text, filters, excluded = decide(turns, "muéstrame el SKU-105 otra vez")
    assert filters.sku == "SKU-105"
    assert excluded == set()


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


# --- Exclusión de mostrados y respuestas dedicadas ---------------------------


@requiere_ollama
def test_la_exclusion_de_skus_no_repite_lo_mostrado():
    from app.core import ollama
    from app.db import session_scope
    from app.repositories import retrieval
    from app.services.indexing import reindex_all

    async def scenario() -> None:
        async with session_scope() as session:
            await reindex_all(session)
            vector = await ollama.embed_text("laptop para programar")
            all_rows = await retrieval.search_products(
                session, vector, filters=None, top_k=100
            )
            assert len(all_rows) >= 2
            first_sku = all_rows[0][0].sku

            without = await retrieval.search_products(
                session, vector, filters=None, top_k=100, exclude_skus={first_sku}
            )
            returned = {product.sku for product, _category, _score in without}
            expected = {product.sku for product, _category, _score in all_rows}
            assert first_sku not in returned
            assert returned == expected - {first_sku}

    db_run(scenario())


@requiere_ollama
def test_el_follow_up_de_alternativas_excluye_los_ya_citados(app):
    from sqlalchemy import select

    from app.db import session_scope
    from app.models import Product

    async def laptop_row() -> tuple[str, str]:
        async with session_scope() as session:
            row = (
                await session.execute(
                    select(Product.sku, Product.name)
                    .where(Product.status == "published", Product.name.ilike("%laptop%"))
                    .limit(1)
                )
            ).first()
            if row is None:
                row = (
                    await session.execute(
                        select(Product.sku, Product.name)
                        .where(Product.status == "published")
                        .limit(1)
                    )
                ).first()
            return row.sku, row.name

    shown_sku, shown_name = db_run(laptop_row())
    history = [
        {"role": "user", "content": "muéstrame una laptop"},
        {
            "role": "assistant",
            "content": f"Te recomiendo {shown_name} ({shown_sku}).",
        },
    ]

    follow_up = client(app).post(
        "/api/chat",
        headers={"Origin": ORIGIN},
        json={"message": "¿otros?", "history": history},
    )
    assert follow_up.status_code == 200
    body = follow_up.json()
    assert body["reply"].strip()
    assert body["reply"] != rag.NO_ALTERNATIVES_REPLY
    repeated = {product["sku"] for product in body["products"]} & {shown_sku}
    assert not repeated, f"repitió el producto ya mostrado: {repeated}"


@requiere_ollama
def test_el_detalle_recupera_un_producto_ya_mostrado(app):
    from sqlalchemy import select

    from app.db import session_scope
    from app.models import Product

    async def laptop_row() -> tuple[str, str]:
        async with session_scope() as session:
            row = (
                await session.execute(
                    select(Product.sku, Product.name)
                    .where(Product.status == "published", Product.name.ilike("%laptop%"))
                    .limit(1)
                )
            ).first()
            if row is None:
                row = (
                    await session.execute(
                        select(Product.sku, Product.name)
                        .where(Product.status == "published")
                        .limit(1)
                    )
                ).first()
            return row.sku, row.name

    shown_sku, shown_name = db_run(laptop_row())
    history = [
        {"role": "user", "content": "muéstrame una laptop"},
        {
            "role": "assistant",
            "content": f"Te recomiendo {shown_name} ({shown_sku}).",
        },
    ]

    detail = client(app).post(
        "/api/chat",
        headers={"Origin": ORIGIN},
        json={"message": f"háblame más de la {shown_name}", "history": history},
    )
    assert detail.status_code == 200
    body = detail.json()
    # El producto mostrado sigue accesible: no se aplica la exclusión.
    assert body["reply"].strip()
    assert body["reply"] != rag.NO_ALTERNATIVES_REPLY


@requiere_ollama
def test_sin_alternativas_responde_con_el_mensaje_dedicado(app):
    from sqlalchemy import select

    from app.db import session_scope
    from app.models import Product

    async def published_skus() -> list[str]:
        # El catálogo real de la BD de tests puede haber crecido con otros tests.
        async with session_scope() as session:
            rows = (
                await session.execute(
                    select(Product.sku).where(Product.status == "published")
                )
            ).all()
            return [row[0] for row in rows]

    skus = db_run(published_skus())
    assert len(skus) >= 8
    everything = ", ".join(skus)

    http = client(app)
    response = http.post(
        "/api/chat",
        headers={"Origin": ORIGIN},
        json={
            "message": "¿otros?",
            "history": [
                {"role": "user", "content": "muéstrame todo el catálogo"},
                {"role": "assistant", "content": f"Claro, tengo: {everything}."},
            ],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["reply"] == rag.NO_ALTERNATIVES_REPLY
    assert body["products"] == []
