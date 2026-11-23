import type { Knex } from 'knex';

export const config = { transaction: false };

export async function up(db: Knex) {
  await db.schema.alterTable('admin_users', (table) => {
    table.string('password_hash', 255).notNullable().alter();
  });
}

export async function down(db: Knex) {
  await db.schema.alterTable('admin_users', (table) => {
    table.string('password_hash', 161).notNullable().alter();
  });
}
