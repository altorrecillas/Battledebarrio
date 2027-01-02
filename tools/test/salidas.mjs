// ¿Se llega a la calle desde todas las salidas de un mapa? Sin navegador ni gráfica: con la malla de navegación publicada.
//   node tools/test/salidas.mjs [mapa…] [--mapas public/assets/env/maps] [--cerca mapa x z]
// Dos salidas están comunicadas si hay camino andando de una a otra; la calle es el grupo más grande. --cerca propone sitios alrededor de un punto:
// en la calle, con hueco alrededor y lejos de las demás salidas de «todos contra todos».
import fs from 'node:fs'; import path from 'node:path'; import zlib from 'node:zlib'; import { fileURLToPath } from 'node:url';
import { NavMeshQuery } from '@recast-navigation/core';
import { importa } from '../../src/ai/nav/construye.js';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..'), args = process.argv.slice(2);
const im = args.indexOf('--mapas'), DIR = path.resolve(im < 0 ? path.join(RAIZ, 'public/assets/env/maps') : args[im + 1]);
const ic = args.indexOf('--cerca'), cerca = ic < 0 ? null : args.slice(ic + 1, ic + 4);
const pedidos = args.filter((a, i) => !a.startsWith('--') && i !== im + 1 && (ic < 0 || i < ic || i > ic + 3) || (im < 0 && i === 0 && !a.startsWith('--')));
const mapas = cerca ? [cerca[0]] : pedidos.length ? pedidos : fs.readdirSync(DIR).filter((f) => f.endsWith('_nav.bin')).map((f) => f.slice(0, -8));
const CERCA = { x: 0.6, y: 0.8, z: 0.6 }; // m: lo que puede separarse una salida de la malla
let mal = 0;

for (const id of mapas) {
  const datos = JSON.parse(fs.readFileSync(path.join(DIR, `${id}.json`), 'utf8'));
  const query = new NavMeshQuery(await importa(new Uint8Array(zlib.inflateSync(fs.readFileSync(path.join(DIR, `${id}_nav.bin`))))), { maxNodes: 8192 }); // como el juego: con los 2048 de serie, los caminos largos de la Plaza se quedan a medias
  const v = ([x, y, z]) => ({ x, y, z });
  const pega = (p) => { const r = query.findClosestPoint(p, { halfExtents: CERCA }); return r.success && r.polyRef ? r.point : null; };
  const llega = (a, b) => {
    const r = query.computePath(a, b, { halfExtents: CERCA, maxPathPolys: 4096, maxStraightPathPoints: 4096 }), f = r.path?.at(-1);
    return !!f && Math.hypot(f.x - b.x, f.z - b.z) < 0.5 && Math.abs(f.y - b.y) < 1;
  };
  const salidas = Object.entries(datos.spawns).flatMap(([k, l]) => l.map((s, i) => ({ nombre: `${k} n.º ${i + 1}`, p: v(s.p), en: pega(v(s.p)) })));
  const grupos = [];
  for (const s of salidas) {
    if (!s.en) continue;
    const g = grupos.find((g) => llega(s.en, g[0].en) && llega(g[0].en, s.en));
    if (g) g.push(s); else grupos.push([s]);
  }
  grupos.sort((a, b) => b.length - a.length);
  const calle = grupos[0] || [], fuera = salidas.filter((s) => !calle.includes(s));
  console.log(`${id}: ${calle.length} de ${salidas.length} salidas comunicadas`);
  for (const s of fuera) { mal++; console.log(`  MAL ${s.nombre} (${s.p.x}, ${s.p.y}, ${s.p.z}): ${s.en ? 'no se llega a la calle' : 'fuera del suelo por el que se anda'}`); }
  if (!cerca) continue;
  const [cx, cz] = cerca.slice(1).map(Number), otras = calle.filter((s) => s.nombre.startsWith('FFA')), L = [];
  for (let x = cx - 20; x <= cx + 20; x += 0.5) for (let z = cz - 20; z <= cz + 20; z += 0.5) {
    const y = salidas.reduce((a, s) => (Math.hypot(s.p.x - x, s.p.z - z) < Math.hypot(a.p.x - x, a.p.z - z) ? s : a)).p.y, p = pega({ x, y, z });
    if (!p || Math.hypot(p.x - x, p.z - z) > 0.05 || !llega(p, calle[0].en)) continue;
    let hueco = 9; // hasta la pared más próxima, mirando en doce direcciones
    for (let k = 0; k < 12; k++) { const c = Math.cos(k * Math.PI / 6), s = Math.sin(k * Math.PI / 6); let d = 0; while (d < 4) { const q = pega({ x: x + c * (d + 0.25), y: p.y, z: z + s * (d + 0.25) }); if (!q || Math.hypot(q.x - x - c * (d + 0.25), q.z - z - s * (d + 0.25)) > 0.05) break; d += 0.25; } hueco = Math.min(hueco, d); }
    L.push({ x, z, y: +p.y.toFixed(2), hueco, aparte: +Math.min(...otras.map((s) => Math.hypot(s.p.x - x, s.p.z - z))).toFixed(1), del: +Math.hypot(x - cx, z - cz).toFixed(1) });
  }
  console.table(L.filter((q) => q.hueco >= 1 && q.aparte >= 9).sort((a, b) => a.del - b.del).slice(0, 25));
}
process.exit(mal ? 1 : 0);
