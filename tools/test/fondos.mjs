// Las fotos de fondo de los mapas (menú y pantalla de carga, src/ui/fotos.js): 2560 × 1440, hechas en el juego con la calidad más alta.
//
//   node tools/test/fondos.mjs <mapa> [<mapa> …] [--salida public/assets/ui/maps] [--prueba]
//
// Para un mapa nuevo se añade su cámara a CAMARAS. Cómo elegirla:
//   · a la izquierda van los textos y abajo la barra: lo que identifica el sitio (torre, noria, mar…), de la mitad a la derecha y por encima del tercio de abajo
//   · a la altura de los ojos o poco más, campo vertical de 50 a 56°, y cielo arriba; sin nada pegado a la cámara a la izquierda que no sea oscuro
//   · aguanta un recorte por los lados (pantallas de 16:10) y por arriba y abajo (21:9)
// --prueba: a 1280 × 720 y en PNG, para tantear cámaras deprisa. Con varias en un mapa (CAMARAS.x = [{…}, {…}]) hace todas; la buena es la primera.
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import puppeteer from 'puppeteer-core';

const TOPE = 450e3; // bytes: se ve nada más elegir el mapa, tiene que llegar enseguida
// ojo: la cámara, en metros · yaw y pitch en radianes (yaw 0 mira al norte, −z) · fov en vertical, en grados
const CAMARAS = {
  albanchez: { ojo: [-66.8, 17.1, 67.6], yaw: -2.296, pitch: 0.1517, fov: 50 }, // la plaza, con la torre de la iglesia
  mp_plaza: { ojo: [8.4, 26, -74.4], yaw: -0.4056, pitch: -0.0652, fov: 56 }, // la Esfera y la noria
  mp_calas: { ojo: [88, 5.5, 102], yaw: 0.4465, pitch: -0.0633, fov: 52 }, // la cala, el mar y el acantilado
  mp_jaen: { ojo: [-6, 29.2, 12], yaw: -0.7086, pitch: 0.0698, fov: 54 }, // la torre de la plaza de juegos, con el bar al fondo
  calle_del_sol: { ojo: [4.6, 1.75, -8.6], yaw: 2.4622, pitch: 0.1059, fov: 56 }, // la fuente y el bar
};

const args = process.argv.slice(2), prueba = args.includes('--prueba'), i = args.indexOf('--salida');
const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const salida = path.resolve(i >= 0 ? args[i + 1] : path.join(repo, 'public/assets/ui/maps'));
const mapas = args.filter((a, k) => !a.startsWith('--') && (i < 0 || k !== i + 1));
const malos = mapas.filter((m) => !CAMARAS[m]);
if (!mapas.length || malos.length) { console.error(malos.length ? `Sin cámara en CAMARAS: ${malos.join(', ')}` : 'Falta el mapa'); process.exit(2); }

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'bdb-fondos-'));
fs.mkdirSync(salida, { recursive: true });
let rc = 0;
for (const m of mapas) {
  const vistas = [CAMARAS[m]].flat().map((c, k) => ({ n: `${m}_${k + 1}`, wait: 3500, ...c })); // la espera: nubes, hojas y sombras ya asentadas
  const r = spawnSync(process.execPath, [path.join(repo, 'tools/test/engine.mjs'), '--w', prueba ? 1280 : 2560, '--h', prueba ? 720 : 1440, '--out', prueba ? salida : tmp,
    '--url', `/?dev=1&nobots=1&webgl&quality=ultra&dynres=0&limite=0&map=${m}`, '--views', JSON.stringify(prueba ? vistas : vistas.slice(0, 1)), 'shots'].map(String), { stdio: 'inherit' });
  if (r.status) { rc = 1; continue; }
  if (!prueba) await webp(path.join(tmp, `${m}_1.png`), path.join(salida, `${m}_fondo.webp`));
}
fs.rmSync(tmp, { recursive: true, force: true });
process.exit(rc);

/** Con la mayor calidad que quepa en TOPE. Lo comprime el propio Chromium: no hace falta nada más instalado. */
async function webp(de, a) {
  const nav = await puppeteer.launch({ executablePath: '/usr/bin/chromium', headless: 'new', args: ['--disable-gpu'], protocolTimeout: 120000 });
  const p = await nav.newPage();
  const [q, b64] = await p.evaluate(async (png, tope) => {
    const img = new Image();
    img.src = png;
    await img.decode();
    const c = new OffscreenCanvas(img.width, img.height);
    c.getContext('2d').drawImage(img, 0, 0);
    let q = 0.94, b;
    do { q -= 0.02; b = await c.convertToBlob({ type: 'image/webp', quality: q }); } while (b.size > tope && q > 0.4);
    const u = new Uint8Array(await b.arrayBuffer());
    let s = '';
    for (let k = 0; k < u.length; k += 32768) s += String.fromCharCode(...u.subarray(k, k + 32768));
    return [q, btoa(s)];
  }, `data:image/png;base64,${fs.readFileSync(de).toString('base64')}`, TOPE);
  await nav.close();
  fs.writeFileSync(a, Buffer.from(b64, 'base64'));
  console.log(`${a}: ${Math.round(fs.statSync(a).size / 1000)} KB (calidad ${Math.round(q * 100)})`);
}
