import { extname } from 'node:path';
import { fileURLToPath } from 'node:url';
import knex, { type Knex } from 'knex';
import type { DatabaseConfig } from './config.js';

export function openDatabase(config: DatabaseConfig): Knex {
  return knex({
    client: 'mysql2',
    connection: { ...config, timezone: 'Z', charset: 'utf8mb4' },
    pool: { min: 0, max: 10 },
    acquireConnectionTimeout: 5_000,
  });
}

export async function migrateDatabase(db: Knex) {
  return db.migrate.latest({
    directory: fileURLToPath(new URL('./migrations/', import.meta.url)),
    loadExtensions: [extname(fileURLToPath(import.meta.url))],
  });
}
