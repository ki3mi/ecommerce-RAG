"""Catálogo de demostración: categorías, productos y ventas simuladas."""
import asyncio

from sqlalchemy import select

from .db import session_scope
from .models import Category, DemoProductSale, Product
from .services.indexing import reindex_all

CATEGORIES = [
    {"name": "Computación", "slug": "computacion"},
    {"name": "Audio", "slug": "audio"},
    {"name": "Periféricos", "slug": "perifericos"},
    {"name": "Accesorios", "slug": "accesorios"},
]

PRODUCTS = [
    {
        "slug": "atlas-14", "sku": "SKU-105", "name": "Laptop Atlas 14", "brand": "Nodo",
        "category": "computacion", "price_cents": 229_990, "stock": 12, "featured": True, "demo_units_sold": 74,
        "description": "Una laptop compacta para programar, estudiar y trabajar desde cualquier escritorio. La pantalla de 14 pulgadas y el chasis de aluminio mantienen el equipo ligero.",
        "specs": {
            "Procesador": "AMD Ryzen 5 7530U", "Memoria": "16 GB DDR4", "Almacenamiento": "SSD NVMe de 512 GB",
            "Pantalla": "14″ IPS · 1920 × 1200", "Conectividad": "Wi-Fi 6 · Bluetooth 5.2", "Peso": "1,35 kg",
        },
    },
    {
        "slug": "prisma-27", "sku": "SKU-106", "name": "Monitor Prisma 27", "brand": "Nodo",
        "category": "computacion", "price_cents": 94_990, "stock": 8, "featured": False, "demo_units_sold": 32,
        "description": "Pantalla QHD con panel IPS de 27 pulgadas y bordes delgados. Una superficie amplia para organizar ventanas de trabajo y edición.",
        "specs": {
            "Pantalla": "27″ IPS · 2560 × 1440", "Frecuencia de actualización": "100 Hz",
            "Entradas": "HDMI · DisplayPort", "Montaje": "VESA 100 × 100 mm",
        },
    },
    {
        "slug": "pulse-anc", "sku": "SKU-201", "name": "Audífonos Pulse ANC", "brand": "Forma",
        "category": "audio", "price_cents": 28_990, "stock": 14, "featured": True, "demo_units_sold": 118,
        "description": "Audífonos inalámbricos de diadema con cancelación activa de ruido y almohadillas suaves. Escucha música o atiende llamadas con el micrófono integrado.",
        "specs": {
            "Conectividad": "Bluetooth 5.3", "Cancelación": "Activa (ANC)", "Autonomía": "Hasta 32 horas",
            "Carga": "USB-C", "Color": "Marfil",
        },
    },
    {
        "slug": "onda-mini", "sku": "SKU-202", "name": "Parlante Onda Mini", "brand": "Forma",
        "category": "audio", "price_cents": 16_990, "stock": 0, "featured": False, "demo_units_sold": 27,
        "description": "Parlante portátil de cuerpo cilíndrico con acabado textil. Su tamaño compacto facilita llevarlo junto con el resto de tu equipo.",
        "specs": {
            "Conectividad": "Bluetooth 5.3", "Potencia": "12 W", "Autonomía": "Hasta 10 horas",
            "Carga": "USB-C", "Color": "Grafito",
        },
    },
    {
        "slug": "tactil-t68", "sku": "SKU-301", "name": "Teclado mecánico T68", "brand": "Táctil",
        "category": "perifericos", "price_cents": 24_990, "stock": 4, "featured": True, "demo_units_sold": 96,
        "description": "Teclado mecánico compacto de 68 teclas con interruptores táctiles y un toque lavanda. Conserva las teclas de dirección y deja más espacio para el mouse.",
        "specs": {
            "Formato": "65 % · 68 teclas", "Distribución": "Español latinoamericano",
            "Interruptores": "Mecánicos táctiles", "Conexión": "Cable USB-C desmontable",
        },
    },
    {
        "slug": "orbita", "sku": "SKU-302", "name": "Mouse inalámbrico Órbita", "brand": "Táctil",
        "category": "perifericos", "price_cents": 10_990, "stock": 18, "featured": False, "demo_units_sold": 55,
        "description": "Mouse inalámbrico con agarre contorneado y rueda metálica. Puedes conectarlo por Bluetooth o con el receptor USB incluido.",
        "specs": {
            "Conectividad": "Bluetooth · receptor USB de 2,4 GHz", "Sensibilidad": "Hasta 3200 DPI",
            "Botones": "6", "Color": "Grafito",
        },
    },
    {
        "slug": "arc-7", "sku": "SKU-401", "name": "Hub Arc USB-C 7 en 1", "brand": "Nodo",
        "category": "accesorios", "price_cents": 13_990, "stock": 3, "featured": True, "demo_units_sold": 49,
        "description": "Amplía las conexiones de tu laptop con un hub de aluminio y cable trenzado. Reúne vídeo, datos, lectura de tarjetas y carga en un solo dispositivo.",
        "specs": {
            "Conexión al equipo": "USB-C", "Vídeo": "HDMI 4K a 30 Hz",
            "Datos": "3 × USB-A · SD · microSD", "Alimentación": "USB-C Power Delivery hasta 100 W",
        },
    },
    {
        "slug": "frame", "sku": "SKU-402", "name": "Soporte de aluminio Frame", "brand": "Nodo",
        "category": "accesorios", "price_cents": 8_990, "stock": 9, "featured": False, "demo_units_sold": 21,
        "description": "Soporte ajustable para elevar la pantalla de tu laptop. La base abierta deja espacio para la ventilación y los apoyos de silicona ayudan a fijar el equipo.",
        "specs": {
            "Material": "Aluminio anodizado", "Compatibilidad": "Laptops de 11″ a 16″",
            "Ajuste": "6 posiciones", "Color": "Plata",
        },
    },
]


async def seed_catalog() -> None:
    async with session_scope() as session:
        for category in CATEGORIES:
            existing = (
                await session.execute(select(Category).where(Category.slug == category["slug"]))
            ).scalar_one_or_none()
            if existing is None:
                session.add(Category(**category))
        await session.flush()

        category_rows = (
            await session.execute(select(Category.id, Category.slug))
        ).all()
        category_id = {row.slug: row.id for row in category_rows}

        for product in PRODUCTS:
            exists = (
                await session.execute(select(Product.id).where(Product.sku == product["sku"]))
            ).scalar_one_or_none()
            if exists is None:
                specs, category = product["specs"], product["category"]
                session.add(
                    Product(
                        slug=product["slug"],
                        sku=product["sku"],
                        name=product["name"],
                        brand=product["brand"],
                        category_id=category_id[category],
                        description=product["description"],
                        specifications=[{"name": name, "value": value} for name, value in specs.items()],
                        image_url="/images/" + product["slug"] + ".jpg",
                        price_cents=product["price_cents"],
                        stock=product["stock"],
                        featured=product["featured"],
                        status="published",
                    )
                )
                await session.flush()

            product_row = (
                await session.execute(select(Product).where(Product.sku == product["sku"]))
            ).scalar_one()
            sale = (
                await session.execute(
                    select(DemoProductSale).where(DemoProductSale.product_id == product_row.id)
                )
            ).scalar_one_or_none()
            if sale is None:
                session.add(DemoProductSale(product_id=product_row.id, units_sold=product["demo_units_sold"]))


async def main() -> None:
    await seed_catalog()
    try:
        async with session_scope() as session:
            indexed, unchanged = await reindex_all(session)
    except Exception as error:
        message = getattr(error, "message", type(error).__name__)
        print(f"Catálogo cargado, pero no se pudo generar el índice vectorial ({message}).")
        print("Cuando Ollama esté disponible ejecuta `npm run db:index`.")
        return
    print(
        f"Catálogo de demostración disponible. "
        f"Índice: {indexed} productos embedidos, {unchanged} sin cambios."
    )


if __name__ == "__main__":
    asyncio.run(main())
