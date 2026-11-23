import { adminEmail, adminPassword, passwordHash } from '../server/auth.js';
import { readConfig } from '../server/config.js';
import { openDatabase } from '../server/database.js';

const config = readConfig();
const email = adminEmail.safeParse(process.env.ADMIN_EMAIL);
const password = adminPassword.safeParse(process.env.ADMIN_PASSWORD);

if (!email.success || !password.success) {
  console.error('Define ADMIN_EMAIL y una ADMIN_PASSWORD de 12 a 128 caracteres en .env.');
  process.exit(1);
}

const db = openDatabase(config.database);
try {
  const existing = await db('admin_users').where('email', email.data).first();
  if (existing) {
    console.log('La cuenta administrativa ya existe para ' + email.data + '.');
  } else {
    const hash = await passwordHash(password.data);
    await db('admin_users').insert({ email: email.data, password_hash: hash, role: 'admin' });
    console.log('Cuenta administrativa creada para ' + email.data + '.');
  }
} catch (error) {
  const code = (error as { code?: string }).code;
  console.error('No se pudo crear la cuenta administrativa' + (code ? ' (' + code + ').' : '.'));
  process.exitCode = 1;
} finally {
  await db.destroy();
}
