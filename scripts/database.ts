import { readConfig } from '../server/config.js';
import { migrateDatabase, openDatabase } from '../server/database.js';
import { seedCatalog } from '../server/seed.js';

const action = process.argv[2];
const db = openDatabase(readConfig().database);

try {
  if (action === 'migrate') {
    const [, migrations] = await migrateDatabase(db);
    console.log(migrations.length
      ? 'Migraciones aplicadas: ' + migrations.join(', ')
      : 'La base de datos ya está al día.');
  } else if (action === 'seed') {
    await seedCatalog(db);
    console.log('Catálogo de demostración disponible.');
  } else {
    console.error('Usa npm run db:migrate o npm run db:seed.');
    process.exitCode = 1;
  }
} catch (error) {
  console.error(error instanceof Error ? error.message : 'Falló la preparación de MySQL.');
  process.exitCode = 1;
} finally {
  await db.destroy();
}
