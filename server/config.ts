import { existsSync } from 'node:fs';
import { z } from 'zod';

const port = z.coerce.number().int().min(1).max(65535);
const environment = z.object({
  MYSQL_HOST: z.string().default('127.0.0.1'),
  MYSQL_PORT: port.default(3307),
  MYSQL_TEST_PORT: port.default(3308),
  MYSQL_USER: z.string().min(1).default('nodo'),
  MYSQL_PASSWORD: z.string().min(1),
  MYSQL_DATABASE: z.string().min(1).default('nodo'),
  API_PORT: port.default(3001),
  WEB_PORT: port.default(5173),
  PUBLIC_ORIGIN: z.url({ protocol: /^https?$/ }).optional(),
});

export interface DatabaseConfig {
  host: string;
  port: number;
  user: string;
  password: string;
  database: string;
}

export function readConfig() {
  if (existsSync('.env')) process.loadEnvFile('.env');

  const parsed = environment.safeParse(process.env);
  if (!parsed.success) {
    const fields = parsed.error.issues.map((issue) => issue.path.join('.'));
    throw new Error('Revisa estas variables de entorno: ' + fields.join(', '));
  }

  const env = parsed.data;
  const localOrigins = [env.WEB_PORT, env.API_PORT].flatMap((value) => [
    'http://127.0.0.1:' + value,
    'http://localhost:' + value,
  ]);
  const publicOrigin = env.PUBLIC_ORIGIN && new URL(env.PUBLIC_ORIGIN).origin;

  return {
    apiPort: env.API_PORT,
    testPort: env.MYSQL_TEST_PORT,
    allowedOrigins: new Set(publicOrigin ? [publicOrigin] : localOrigins),
    secureCookies: publicOrigin?.startsWith('https:') ?? false,
    database: {
      host: env.MYSQL_HOST,
      port: env.MYSQL_PORT,
      user: env.MYSQL_USER,
      password: env.MYSQL_PASSWORD,
      database: env.MYSQL_DATABASE,
    } satisfies DatabaseConfig,
  };
}
