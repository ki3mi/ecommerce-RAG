"""Pruebas de la API: catálogo, carrito, panel, chats y límite de acceso."""
import asyncio

from fastapi.testclient import TestClient
from sqlalchemy import text

ORIGIN = "http://127.0.0.1:5173"


def client(app) -> TestClient:
    return TestClient(app)


def db_run(coro):
    return asyncio.run(coro)


async def scalar(query: str, **params):
    from app.db import session_scope

    async with session_scope() as session:
        return (await session.execute(text(query), params)).scalar_one()


async def execute(query: str, **params) -> None:
    from app.db import session_scope

    async with session_scope() as session:
        await session.execute(text(query), params)


def test_el_catalogo_usa_sku_marca_categoria_precio_y_disponibilidad_actuales(app):
    http = client(app)
    assert http.get("/api/health").status_code == 200
    all_products = http.get("/api/products")
    assert all_products.status_code == 200
    assert all_products.json()["total"] == 8

    exact = http.get(
        "/api/products",
        params={
            "sku": "SKU-105",
            "category": "computacion",
            "available": "true",
            "maxPriceCents": 250_000,
        },
    )
    assert exact.status_code == 200
    atlas = exact.json()["items"][0]
    assert atlas["slug"] == "atlas-14"
    assert atlas["currency"] == "PEN"
    assert atlas["priceCents"] == 229_990
    assert any(
        spec["name"] == "Memoria" and "16 GB" in spec["value"]
        for spec in atlas["specifications"]
    )

    search = http.get("/api/products", params={"q": "forma", "available": "false"})
    assert search.status_code == 200
    assert [item["sku"] for item in search.json()["items"]] == ["SKU-202"]
    assert (
        http.get("/api/products", params={"minPriceCents": 50, "maxPriceCents": 10}).status_code
        == 400
    )


def test_las_mutaciones_exigen_origen_valido_y_el_panel_sesion_administrativa(app, database):
    http = client(app)
    assert http.get("/api/admin/dashboard").status_code == 401
    assert (
        http.post(
            "/api/admin/session",
            json={"email": database["email"], "password": database["password"]},
        ).status_code
        == 403
    )
    assert (
        http.post(
            "/api/admin/session",
            headers={"Origin": "https://otro.example"},
            json={"email": database["email"], "password": database["password"]},
        ).status_code
        == 403
    )
    assert (
        http.post(
            "/api/admin/session",
            headers={"Origin": ORIGIN},
            json={"email": database["email"], "password": "incorrecta"},
        ).status_code
        == 401
    )


def test_el_carrito_mantiene_cantidades_y_alimenta_el_dashboard(app, database):
    http = client(app)
    product = http.get("/api/products/atlas-14").json()
    sold_out = http.get("/api/products/onda-mini").json()

    guest = client(app)
    created = guest.post(
        "/api/cart/items",
        headers={"Origin": ORIGIN},
        json={"productId": product["id"], "quantity": 2},
    )
    assert created.status_code == 200
    assert created.json()["subtotalCents"] == product["priceCents"] * 2
    assert "HttpOnly" in created.headers["set-cookie"]
    other_guest = client(app)
    assert other_guest.get("/api/cart").json()["itemCount"] == 0
    assert (
        guest.post(
            "/api/cart/items", headers={"Origin": ORIGIN}, json={"productId": sold_out["id"]}
        ).status_code
        == 409
    )

    for _ in range(2):
        added = guest.post(
            "/api/cart/items", headers={"Origin": ORIGIN}, json={"productId": product["id"]}
        )
        assert added.status_code == 200
    assert guest.get("/api/cart").json()["itemCount"] == 4

    admin = client(app)
    login = admin.post(
        "/api/admin/session",
        headers={"Origin": ORIGIN},
        json={"email": database["email"], "password": database["password"]},
    )
    assert login.status_code == 200
    initial = admin.get("/api/admin/dashboard").json()
    assert initial["publishedProducts"] == 8
    assert initial["availableUnits"] == 68
    assert initial["outOfStock"] == 1
    assert initial["activeCarts"] == 1
    assert [item["stock"] for item in initial["lowStock"]] == [3, 4]

    new_price = product["priceCents"] + 990
    changed = {
        "name": product["name"],
        "brand": product["brand"],
        "sku": product["sku"],
        "description": product["description"],
        "categoryId": product["category"]["id"],
        "imageUrl": product["imageUrl"],
        "specifications": product["specifications"],
        "featured": product["featured"],
        "priceCents": new_price,
        "stock": 2,
    }
    updated = admin.put(
        f"/api/admin/products/{product['id']}", headers={"Origin": ORIGIN}, json=changed
    )
    assert updated.status_code == 200
    repriced = guest.get("/api/cart").json()
    assert repriced["lines"][0]["priceCents"] == new_price
    assert repriced["lines"][0]["state"] == "limited"
    assert repriced["subtotalCents"] == 0
    fixed = guest.put(
        f"/api/cart/items/{product['id']}",
        headers={"Origin": ORIGIN},
        json={"quantity": 2},
    )
    assert fixed.status_code == 200
    assert fixed.json()["subtotalCents"] == new_price * 2

    admin.put(
        f"/api/admin/products/{product['id']}",
        headers={"Origin": ORIGIN},
        json={**changed, "stock": 0},
    )
    unavailable = guest.get("/api/cart").json()
    assert unavailable["lines"][0]["state"] == "unavailable"
    assert unavailable["subtotalCents"] == 0
    public_product = http.get("/api/products/atlas-14").json()
    assert public_product["priceCents"] == new_price
    assert public_product["available"] is False
    assert (
        guest.delete(
            f"/api/cart/items/{product['id']}", headers={"Origin": ORIGIN}
        ).status_code
        == 200
    )
    dashboard = admin.get("/api/admin/dashboard").json()
    assert dashboard["outOfStock"] == 2
    assert dashboard["activeCarts"] == 0


def test_el_administrador_puede_crear_categorias_y_productos_y_cerrar_sesion(app, database):
    admin = client(app)
    login = admin.post(
        "/api/admin/session",
        headers={"Origin": ORIGIN},
        json={"email": database["email"], "password": database["password"]},
    )
    assert login.status_code == 200

    category = admin.post(
        "/api/admin/categories", headers={"Origin": ORIGIN}, json={"name": "Pruebas"}
    )
    assert category.status_code == 201
    renamed = admin.put(
        f"/api/admin/categories/{category.json()['id']}",
        headers={"Origin": ORIGIN},
        json={"name": "Pruebas del catálogo"},
    )
    assert renamed.status_code == 200

    input_product = {
        "name": "Producto de prueba",
        "sku": "SKU-TEST",
        "brand": "Nodo",
        "categoryId": category.json()["id"],
        "priceCents": 8_000,
        "stock": 5,
        "description": "Descripción de prueba",
        "imageUrl": "/images/arc-7.jpg",
        "featured": True,
        "specifications": [{"name": "Material", "value": "Aluminio"}],
    }
    created = admin.post(
        "/api/admin/products", headers={"Origin": ORIGIN}, json=input_product
    )
    assert created.status_code == 201
    assert (
        admin.post("/api/admin/products", headers={"Origin": ORIGIN}, json=input_product).status_code
        == 409
    )
    assert (
        admin.delete(
            f"/api/admin/categories/{category.json()['id']}", headers={"Origin": ORIGIN}
        ).status_code
        == 409
    )
    assert http_get_public(app, created.json()["slug"]) == 200
    archived = admin.patch(
        f"/api/admin/products/{created.json()['id']}/status",
        headers={"Origin": ORIGIN},
        json={"status": "archived"},
    )
    assert archived.status_code == 200
    assert http_get_public(app, created.json()["slug"]) == 404
    restored = admin.patch(
        f"/api/admin/products/{created.json()['id']}/status",
        headers={"Origin": ORIGIN},
        json={"status": "published"},
    )
    assert restored.status_code == 200
    assert restored.json()["id"] == created.json()["id"]

    temporary = admin.post(
        "/api/admin/categories", headers={"Origin": ORIGIN}, json={"name": "Categoría temporal"}
    )
    assert temporary.status_code == 201
    assert (
        admin.delete(
            f"/api/admin/categories/{temporary.json()['id']}", headers={"Origin": ORIGIN}
        ).status_code
        == 204
    )
    assert admin.delete("/api/admin/session", headers={"Origin": ORIGIN}).status_code == 204
    assert admin.get("/api/admin/dashboard").status_code == 401


def test_los_intentos_fallidos_de_inicio_de_sesion_activan_el_limite(app, database):
    limited = client(create_second_app())
    for _ in range(8):
        failed = limited.post(
            "/api/admin/session",
            headers={"Origin": ORIGIN},
            json={"email": database["email"], "password": "incorrecta"},
        )
        assert failed.status_code == 401
    blocked = limited.post(
        "/api/admin/session",
        headers={"Origin": ORIGIN},
        json={"email": database["email"], "password": database["password"]},
    )
    assert blocked.status_code == 429


def test_el_ranking_y_el_resumen_consultan_las_ventas_simuladas(app, database):
    http = client(app)
    admin_chat = "/api/admin/chat/demo"
    public_chat = "/api/chat/demo"
    assert http.get(admin_chat, params={"view": "sales-summary"}).status_code == 401
    assert http.get(public_chat, params={"view": "product-stats"}).status_code == 400

    ranking = http.get(public_chat, params={"view": "top-sellers"}).json()
    assert [item["sku"] for item in ranking["products"]] == ["SKU-201", "SKU-301", "SKU-105"]

    admin = client(app)
    login = admin.post(
        "/api/admin/session",
        headers={"Origin": ORIGIN},
        json={"email": database["email"], "password": database["password"]},
    )
    assert login.status_code == 200
    summary = admin.get(admin_chat, params={"view": "sales-summary"}).json()
    assert summary["leader"]["sku"] == "SKU-201"
    assert summary["productCount"] == 3
    assert summary["totalUnitsSold"] == 288

    hub = db_run(
        scalar("SELECT id FROM products WHERE sku = 'SKU-401'")
    )
    assert hub
    try:
        db_run(execute("UPDATE demo_product_sales SET units_sold = 260 WHERE product_id = :pid", pid=hub))
        db_run(execute("UPDATE products SET stock = 1 WHERE id = :pid", pid=hub))
        updated = http.get(public_chat, params={"view": "top-sellers"}).json()
        assert updated["products"][0]["sku"] == "SKU-401"
        assert updated["products"][0]["stock"] == 1

        detailed = admin.get(admin_chat, params={"view": "top-sellers"}).json()
        assert [item["unitsSold"] for item in detailed["products"]] == [260, 118, 96]
        low_stock = admin.get(admin_chat, params={"view": "low-stock"}).json()
        assert low_stock["products"][0]["stock"] == 0
        assert any(item["id"] == hub and item["stock"] == 1 for item in low_stock["products"])
    finally:
        db_run(execute("UPDATE demo_product_sales SET units_sold = 49 WHERE product_id = :pid", pid=hub))
        db_run(execute("UPDATE products SET stock = 3 WHERE id = :pid", pid=hub))


def test_las_recomendaciones_priorizan_existencias_y_no_repiten(app, database):
    http = client(app)
    public_chat = "/api/chat/demo"
    shop = http.get(public_chat, params={"view": "recommendation"}).json()
    assert shop["product"]["stock"] > 0
    following = http.get(
        public_chat,
        params={"view": "recommendation", "previousProductId": shop["product"]["id"]},
    ).json()
    assert following["product"]["stock"] > 0
    assert following["product"]["id"] != shop["product"]["id"]
    assert (
        http.get(public_chat, params={"view": "recommendation", "previousProductId": "0"}).status_code
        == 400
    )

    admin = client(app)
    login = admin.post(
        "/api/admin/session",
        headers={"Origin": ORIGIN},
        json={"email": database["email"], "password": database["password"]},
    )
    assert login.status_code == 200
    stats = admin.get(
        "/api/admin/chat/demo", params={"view": "product-stats"}
    ).json()
    another = admin.get(
        "/api/admin/chat/demo",
        params={"view": "product-stats", "previousProductId": stats["product"]["id"]},
    ).json()
    assert another["product"]["id"] != stats["product"]["id"]
    sale = db_run(
        scalar(
            "SELECT COALESCE((SELECT units_sold FROM demo_product_sales "
            "WHERE product_id = :pid), 0)",
            pid=another["product"]["id"],
        )
    )
    assert another["product"]["unitsSold"] == sale


def test_los_chats_responden_con_datos_vacios_o_el_unico_producto_publicado(app, database):
    http = client(app)
    admin = client(app)
    login = admin.post(
        "/api/admin/session",
        headers={"Origin": ORIGIN},
        json={"email": database["email"], "password": database["password"]},
    )
    assert login.status_code == 200
    public_chat = "/api/chat/demo"
    admin_chat = "/api/admin/chat/demo"
    speaker = db_run(scalar("SELECT id FROM products WHERE sku = 'SKU-202'"))
    assert speaker

    try:
        db_run(execute("UPDATE products SET status = 'archived' WHERE status = 'published'"))
        assert http.get(public_chat, params={"view": "top-sellers"}).json() == {
            "kind": "shop-top-sellers",
            "products": [],
        }
        assert http.get(public_chat, params={"view": "recommendation"}).json() == {
            "kind": "recommendation",
            "product": None,
        }
        assert admin.get(admin_chat, params={"view": "sales-summary"}).json() == {
            "kind": "sales-summary",
            "leader": None,
            "productCount": 0,
            "totalUnitsSold": 0,
        }
        assert admin.get(admin_chat, params={"view": "low-stock"}).json() == {
            "kind": "low-stock",
            "products": [],
        }
        assert admin.get(admin_chat, params={"view": "product-stats"}).json() == {
            "kind": "product-stats",
            "product": None,
        }

        db_run(execute("UPDATE products SET status = 'published' WHERE id = :pid", pid=speaker))
        only = http.get(
            public_chat, params={"view": "recommendation", "previousProductId": speaker}
        ).json()
        assert only["product"]["id"] == speaker
        assert only["product"]["stock"] == 0
        only_stats = admin.get(
            admin_chat, params={"view": "product-stats", "previousProductId": speaker}
        ).json()
        assert only_stats["product"]["id"] == speaker
    finally:
        db_run(
            execute(
                "UPDATE products SET status = 'published' WHERE status = 'archived'"
            )
        )


def http_get_public(app, slug: str) -> int:
    return client(app).get(f"/api/products/{slug}").status_code


def create_second_app():
    from app.main import create_app

    return create_app(serve_frontend=False)
