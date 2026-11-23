import { randomBytes, scrypt, timingSafeEqual } from 'node:crypto';
import { promisify } from 'node:util';
import type { CookieOptions } from 'express';
import { Router } from 'express';
import { rateLimit } from 'express-rate-limit';
import type { Knex } from 'knex';
import { z } from 'zod';
import type { AdminUser } from '../shared/contracts.js';
import { ApiError, sendError, validate } from './http.js';
import { newToken, readTokenHash } from './tokens.js';

const derive = promisify(scrypt);
const sessionCookie = 'nodo_admin';
const sessionLifetime = 8 * 60 * 60 * 1000;
const unusedHash = '0'.repeat(32) + ':' + '0'.repeat(128);

export const adminEmail = z.string().trim().toLowerCase().pipe(z.email().max(254));
export const adminPassword = z.string().min(12).max(128);

export async function passwordHash(password: string) {
  const salt = randomBytes(16);
  const hash = await derive(password, salt, 64) as Buffer;
  return salt.toString('hex') + ':' + hash.toString('hex');
}

async function passwordMatches(password: string, stored: string) {
  const [salt, encoded] = stored.split(':');
  const expected = Buffer.from(encoded, 'hex');
  const actual = await derive(password, Buffer.from(salt, 'hex'), 64) as Buffer;
  return expected.length === actual.length && timingSafeEqual(expected, actual);
}

async function userForSession(db: Knex, hash?: string): Promise<AdminUser | undefined> {
  if (!hash) return undefined;
  return db<AdminUser>('admin_sessions as s')
    .join('admin_users as u', 'u.id', 's.user_id')
    .select('u.id', 'u.email', 'u.role')
    .where('s.token_hash', hash)
    .where('s.expires_at', '>', new Date())
    .first();
}

export function adminAuthentication(db: Knex, secure: boolean) {
  const router = Router();
  const cookie: CookieOptions = { httpOnly: true, sameSite: 'lax', secure, path: '/api/admin' };
  const limit = rateLimit({
    windowMs: 15 * 60_000,
    limit: 8,
    skipSuccessfulRequests: true,
    standardHeaders: 'draft-8',
    legacyHeaders: false,
    handler: (_request, response) => {
      sendError(response, 429, 'RATE_LIMITED', 'Demasiados intentos. Inténtalo de nuevo más tarde.');
    },
  });

  router.post('/session', limit, async (request, response) => {
    const input = validate(z.object({ email: adminEmail, password: z.string().min(1).max(128) }), request.body);
    const admin = await db<AdminUser & { password_hash: string }>('admin_users')
      .where('email', input.email).first();
    const verified = await passwordMatches(input.password, admin?.password_hash ?? unusedHash);
    if (!admin || !verified || admin.role !== 'admin') {
      throw new ApiError(401, 'INVALID_CREDENTIALS', 'El correo o la contraseña son incorrectos.');
    }

    const token = newToken();
    const previous = readTokenHash(request.cookies[sessionCookie]);
    await db.transaction(async (transaction) => {
      await transaction('admin_sessions').where('expires_at', '<=', new Date()).delete();
      if (previous) await transaction('admin_sessions').where('token_hash', previous).delete();
      await transaction('admin_sessions').insert({
        token_hash: token.hash,
        user_id: admin.id,
        expires_at: new Date(Date.now() + sessionLifetime),
      });
    });

    response.cookie(sessionCookie, token.value, { ...cookie, maxAge: sessionLifetime });
    response.json({ id: admin.id, email: admin.email, role: admin.role } satisfies AdminUser);
  });

  router.use(async (request, response, next) => {
    const hash = readTokenHash(request.cookies[sessionCookie]);
    const admin = await userForSession(db, hash);
    if (!admin) throw new ApiError(401, 'AUTH_REQUIRED', 'Inicia sesión para acceder al panel.');
    if (admin.role !== 'admin') throw new ApiError(403, 'FORBIDDEN', 'Esta acción requiere acceso de administrador.');
    response.locals.admin = admin;
    next();
  });

  router.get('/session', (_request, response) => {
    response.json(response.locals.admin);
  });

  router.delete('/session', async (request, response) => {
    await db('admin_sessions').where('token_hash', readTokenHash(request.cookies[sessionCookie])).delete();
    response.clearCookie(sessionCookie, cookie).status(204).end();
  });

  return router;
}
