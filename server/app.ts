import { existsSync } from 'node:fs';
import { extname, resolve } from 'node:path';
import cookieParser from 'cookie-parser';
import express, { Router } from 'express';
import helmet from 'helmet';
import type { Knex } from 'knex';
import { adminRoutes } from './admin.js';
import { cartRoutes } from './cart.js';
import { catalogRoutes } from './catalog.js';
import { chatRoutes } from './chat.js';
import { handleError, sendError } from './http.js';

interface AppOptions {
  db: Knex;
  allowedOrigins: Set<string>;
  secureCookies: boolean;
  webDirectory?: string;
}

export function createApp({ db, allowedOrigins, secureCookies, webDirectory }: AppOptions) {
  const app = express();
  app.disable('x-powered-by');
  app.use(helmet({
    contentSecurityPolicy: {
      directives: {
        imgSrc: ["'self'", 'https:', 'data:'],
        upgradeInsecureRequests: secureCookies ? [] : null,
      },
    },
    strictTransportSecurity: secureCookies ? undefined : false,
  }));

  const api = Router();
  api.use((request, response, next) => {
    response.set('Cache-Control', 'no-store');
    const origin = request.get('Origin');
    const isRead = request.method === 'GET' || request.method === 'HEAD';
    if (!isRead && (!origin || !allowedOrigins.has(origin))) {
      sendError(response, 403, 'ORIGIN_REJECTED', 'El origen de esta solicitud no está autorizado.');
      return;
    }
    next();
  });
  api.use(express.json({ limit: '32kb' }));
  api.use(cookieParser());

  api.get('/health', async (_request, response) => {
    await db.raw('SELECT 1');
    response.json({ status: 'ok' });
  });
  api.use(catalogRoutes(db));
  api.use('/cart', cartRoutes(db, secureCookies));
  api.use('/chat', chatRoutes(db));
  api.use('/admin', adminRoutes(db, secureCookies));
  api.use((_request, response) => {
    sendError(response, 404, 'NOT_FOUND', 'La ruta solicitada no existe.');
  });
  app.use('/api', api);

  if (webDirectory && existsSync(resolve(webDirectory, 'index.html'))) {
    app.use(express.static(webDirectory, { index: false }));
    app.get('/{*path}', (request, response, next) => {
      if (extname(request.path)) {
        next();
        return;
      }
      response.set('Cache-Control', 'no-cache').sendFile(resolve(webDirectory, 'index.html'));
    });
  }

  app.use(handleError);
  return app;
}
