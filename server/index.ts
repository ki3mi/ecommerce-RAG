import { resolve } from 'node:path';
import { createApp } from './app.js';
import { readConfig } from './config.js';
import { openDatabase } from './database.js';

const config = readConfig();
const db = openDatabase(config.database);
const app = createApp({
  db,
  allowedOrigins: config.allowedOrigins,
  secureCookies: config.secureCookies,
  webDirectory: resolve('dist/web'),
});

const server = app.listen(config.apiPort, '127.0.0.1', () => {
  console.log('Nodo escucha en http://127.0.0.1:' + config.apiPort);
});

async function stop() {
  server.close(async () => {
    await db.destroy();
  });
}

process.once('SIGINT', stop);
process.once('SIGTERM', stop);
