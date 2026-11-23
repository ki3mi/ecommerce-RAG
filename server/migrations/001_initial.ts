import type { Knex } from 'knex';

export const config = { transaction: false };

export async function up(db: Knex) {
  if (!(await db.schema.hasTable('categories'))) {
    await db.schema.createTable('categories', (table) => {
      table.increments('id');
      table.string('name', 80).notNullable().unique();
      table.string('slug', 100).notNullable().unique();
    });
  }

  if (!(await db.schema.hasTable('products'))) {
    await db.schema.createTable('products', (table) => {
      table.increments('id');
      table.integer('category_id').unsigned().notNullable().references('categories.id');
      table.string('slug', 160).notNullable().unique();
      table.string('sku', 48).notNullable().unique();
      table.string('name', 120).notNullable();
      table.string('brand', 80).notNullable();
      table.text('description').notNullable();
      table.json('specifications').notNullable();
      table.string('image_url', 1024).notNullable();
      table.integer('price_cents').unsigned().notNullable();
      table.integer('stock').unsigned().notNullable().defaultTo(0);
      table.boolean('featured').notNullable().defaultTo(false);
      table.enu('status', ['published', 'archived']).notNullable().defaultTo('published');
      table.timestamp('created_at').notNullable().defaultTo(db.fn.now());
      table.timestamp('updated_at').notNullable().defaultTo(db.fn.now());
      table.index(['status', 'category_id']);
      table.index(['status', 'price_cents']);
    });
  }

  if (!(await db.schema.hasTable('carts'))) {
    await db.schema.createTable('carts', (table) => {
      table.increments('id');
      table.specificType('token_hash', 'char(64)').notNullable().unique();
      table.timestamp('expires_at').notNullable().index();
      table.timestamp('updated_at').notNullable().defaultTo(db.fn.now());
    });
  }

  if (!(await db.schema.hasTable('cart_items'))) {
    await db.schema.createTable('cart_items', (table) => {
      table.integer('cart_id').unsigned().notNullable().references('carts.id').onDelete('CASCADE');
      table.integer('product_id').unsigned().notNullable().references('products.id');
      table.integer('quantity').unsigned().notNullable();
      table.primary(['cart_id', 'product_id']);
    });
  }

  if (!(await db.schema.hasTable('admin_users'))) {
    await db.schema.createTable('admin_users', (table) => {
      table.increments('id');
      table.string('email', 254).notNullable().unique();
      table.string('password_hash', 160).notNullable();
      table.enu('role', ['admin']).notNullable().defaultTo('admin');
    });
  }

  if (!(await db.schema.hasTable('admin_sessions'))) {
    await db.schema.createTable('admin_sessions', (table) => {
      table.specificType('token_hash', 'char(64)').primary();
      table.integer('user_id').unsigned().notNullable().references('admin_users.id').onDelete('CASCADE');
      table.timestamp('expires_at').notNullable().index();
    });
  }
}

export async function down(db: Knex) {
  await db.schema.dropTableIfExists('admin_sessions');
  await db.schema.dropTableIfExists('admin_users');
  await db.schema.dropTableIfExists('cart_items');
  await db.schema.dropTableIfExists('carts');
  await db.schema.dropTableIfExists('products');
  await db.schema.dropTableIfExists('categories');
}
