import type { Knex } from 'knex';

export const config = { transaction: false };

export async function up(db: Knex) {
  if (!(await db.schema.hasTable('demo_product_sales'))) {
    await db.schema.createTable('demo_product_sales', (table) => {
      table.integer('product_id').unsigned().primary().references('products.id').onDelete('CASCADE');
      table.integer('units_sold').unsigned().notNullable();
    });
  }
}

export async function down(db: Knex) {
  await db.schema.dropTableIfExists('demo_product_sales');
}
