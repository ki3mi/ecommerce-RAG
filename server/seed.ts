import type { Knex } from 'knex';

const categories = [
  { name: 'Computación', slug: 'computacion' },
  { name: 'Audio', slug: 'audio' },
  { name: 'Periféricos', slug: 'perifericos' },
  { name: 'Accesorios', slug: 'accesorios' },
];

const products = [
  {
    slug: 'atlas-14', sku: 'SKU-105', name: 'Laptop Atlas 14', brand: 'Nodo',
    category: 'computacion', price_cents: 229_990, stock: 12, featured: true, demoUnitsSold: 74,
    description: 'Una laptop compacta para programar, estudiar y trabajar desde cualquier escritorio. La pantalla de 14 pulgadas y el chasis de aluminio mantienen el equipo ligero.',
    specs: {
      Procesador: 'AMD Ryzen 5 7530U', Memoria: '16 GB DDR4', Almacenamiento: 'SSD NVMe de 512 GB',
      Pantalla: '14″ IPS · 1920 × 1200', Conectividad: 'Wi-Fi 6 · Bluetooth 5.2', Peso: '1,35 kg',
    },
  },
  {
    slug: 'prisma-27', sku: 'SKU-106', name: 'Monitor Prisma 27', brand: 'Nodo',
    category: 'computacion', price_cents: 94_990, stock: 8, featured: false, demoUnitsSold: 32,
    description: 'Pantalla QHD con panel IPS de 27 pulgadas y bordes delgados. Una superficie amplia para organizar ventanas de trabajo y edición.',
    specs: {
      Pantalla: '27″ IPS · 2560 × 1440', 'Frecuencia de actualización': '100 Hz',
      Entradas: 'HDMI · DisplayPort', Montaje: 'VESA 100 × 100 mm',
    },
  },
  {
    slug: 'pulse-anc', sku: 'SKU-201', name: 'Audífonos Pulse ANC', brand: 'Forma',
    category: 'audio', price_cents: 28_990, stock: 14, featured: true, demoUnitsSold: 118,
    description: 'Audífonos inalámbricos de diadema con cancelación activa de ruido y almohadillas suaves. Escucha música o atiende llamadas con el micrófono integrado.',
    specs: {
      Conectividad: 'Bluetooth 5.3', Cancelación: 'Activa (ANC)', Autonomía: 'Hasta 32 horas',
      Carga: 'USB-C', Color: 'Marfil',
    },
  },
  {
    slug: 'onda-mini', sku: 'SKU-202', name: 'Parlante Onda Mini', brand: 'Forma',
    category: 'audio', price_cents: 16_990, stock: 0, featured: false, demoUnitsSold: 27,
    description: 'Parlante portátil de cuerpo cilíndrico con acabado textil. Su tamaño compacto facilita llevarlo junto con el resto de tu equipo.',
    specs: {
      Conectividad: 'Bluetooth 5.3', Potencia: '12 W', Autonomía: 'Hasta 10 horas',
      Carga: 'USB-C', Color: 'Grafito',
    },
  },
  {
    slug: 'tactil-t68', sku: 'SKU-301', name: 'Teclado mecánico T68', brand: 'Táctil',
    category: 'perifericos', price_cents: 24_990, stock: 4, featured: true, demoUnitsSold: 96,
    description: 'Teclado mecánico compacto de 68 teclas con interruptores táctiles y un toque lavanda. Conserva las teclas de dirección y deja más espacio para el mouse.',
    specs: {
      Formato: '65 % · 68 teclas', Distribución: 'Español latinoamericano',
      Interruptores: 'Mecánicos táctiles', Conexión: 'Cable USB-C desmontable',
    },
  },
  {
    slug: 'orbita', sku: 'SKU-302', name: 'Mouse inalámbrico Órbita', brand: 'Táctil',
    category: 'perifericos', price_cents: 10_990, stock: 18, featured: false, demoUnitsSold: 55,
    description: 'Mouse inalámbrico con agarre contorneado y rueda metálica. Puedes conectarlo por Bluetooth o con el receptor USB incluido.',
    specs: {
      Conectividad: 'Bluetooth · receptor USB de 2,4 GHz', Sensibilidad: 'Hasta 3200 DPI',
      Botones: '6', Color: 'Grafito',
    },
  },
  {
    slug: 'arc-7', sku: 'SKU-401', name: 'Hub Arc USB-C 7 en 1', brand: 'Nodo',
    category: 'accesorios', price_cents: 13_990, stock: 3, featured: true, demoUnitsSold: 49,
    description: 'Amplía las conexiones de tu laptop con un hub de aluminio y cable trenzado. Reúne vídeo, datos, lectura de tarjetas y carga en un solo dispositivo.',
    specs: {
      'Conexión al equipo': 'USB-C', Vídeo: 'HDMI 4K a 30 Hz',
      Datos: '3 × USB-A · SD · microSD', Alimentación: 'USB-C Power Delivery hasta 100 W',
    },
  },
  {
    slug: 'frame', sku: 'SKU-402', name: 'Soporte de aluminio Frame', brand: 'Nodo',
    category: 'accesorios', price_cents: 8_990, stock: 9, featured: false, demoUnitsSold: 21,
    description: 'Soporte ajustable para elevar la pantalla de tu laptop. La base abierta deja espacio para la ventilación y los apoyos de silicona ayudan a fijar el equipo.',
    specs: {
      Material: 'Aluminio anodizado', Compatibilidad: 'Laptops de 11″ a 16″',
      Ajuste: '6 posiciones', Color: 'Plata',
    },
  },
];

export async function seedCatalog(db: Knex) {
  await db.transaction(async (transaction) => {
    await transaction('categories').insert(categories).onConflict('slug').ignore();
    const categoryRows = await transaction('categories').select('id', 'slug')
      .whereIn('slug', categories.map(({ slug }) => slug));
    const categoryId = new Map(categoryRows.map(({ slug, id }) => [slug, id]));

    const rows = products.map(({ category, specs, demoUnitsSold: _demoUnitsSold, ...product }) => ({
      ...product,
      category_id: categoryId.get(category),
      image_url: '/images/' + product.slug + '.jpg',
      specifications: JSON.stringify(Object.entries(specs).map(([name, value]) => ({ name, value }))),
      status: 'published',
    }));
    if (rows.some((row) => row.category_id === undefined)) {
      throw new Error('Un nombre de categoría de la demo ya está asociado a otro enlace.');
    }
    await transaction('products').insert(rows).onConflict('sku').ignore();

    const unitsBySlug = new Map(products.map(({ slug, demoUnitsSold }) => [slug, demoUnitsSold]));
    const seededProducts = await transaction<{ id: number; slug: string }>('products')
      .select('id', 'slug').whereIn('slug', [...unitsBySlug.keys()]);
    if (seededProducts.length > 0) {
      await transaction('demo_product_sales').insert(seededProducts.map(({ id, slug }) => ({
        product_id: id,
        units_sold: unitsBySlug.get(slug),
      }))).onConflict('product_id').ignore();
    }
  });
}
