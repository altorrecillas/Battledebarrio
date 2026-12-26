// Comprueba que la lista de archivos metida en una compilación (vite.config.js, src/core/descarga.js) es la de sus archivos de verdad. Si algo
// los cambia después de compilar, el juego funciona, pero vuelve a bajarlos en cada visita.
//   node tools/test/huellas.mjs [dist]
import { createHash } from 'node:crypto'; import fs from 'node:fs'; import path from 'node:path';
const dist = path.resolve(process.argv[2] || 'dist'), A = path.join(dist, 'assets');
const texto = fs.readdirSync(A).filter((f) => f.endsWith('.js')).map((f) => /\d{13}(?: [a-z0-9_]+)+(?:\\n|\n)assets\/[^`"']*/.exec(fs.readFileSync(path.join(A, f), 'utf8'))?.[0]).find(Boolean);
if (!texto) { console.log('esta compilación no lleva la lista'); process.exit(1); }
const lineas = texto.replaceAll('\\n', '\n').split('\n').slice(1);
let dir = '', n = 0; const mal = [];
for (const l of lineas) {
  if (l.endsWith('/')) { dir = l; continue; }
  const [nombre, z, h] = l.split(' '), f = path.join(dist, dir + nombre);
  n++;
  if (!fs.existsSync(f)) { mal.push(`falta ${dir}${nombre}`); continue; }
  const b = fs.readFileSync(f);
  if (b.length !== parseInt(z, 36) || createHash('sha256').update(b).digest().subarray(0, 12).toString('base64url') !== h) mal.push(`no es el de la lista: ${dir}${nombre}`);
}
console.log(`${n} archivos en la lista, ${mal.length} mal`);
for (const m of mal.slice(0, 20)) console.log('  ' + m);
process.exit(mal.length ? 1 : 0);
