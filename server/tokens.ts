import { createHash, randomBytes } from 'node:crypto';

export function newToken() {
  const value = randomBytes(32).toString('base64url');
  return { value, hash: hashToken(value) };
}

export function hashToken(value: string) {
  return createHash('sha256').update(value).digest('hex');
}

export function readTokenHash(value: unknown) {
  return typeof value === 'string' && /^[A-Za-z0-9_-]{43}$/.test(value)
    ? hashToken(value)
    : undefined;
}
