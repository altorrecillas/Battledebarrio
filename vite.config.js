import { createHash } from 'node:crypto';
import { closeSync, existsSync, openSync, readFileSync, readSync, readdirSync } from 'node:fs';
import { join, posix, resolve } from 'node:path';
import { defineConfig } from 'vite';

// Versión del juego: se cambia solo en package.json («0.39.0» se enseña como «0.39»). index.html la pone en la esquina.
process.env.VITE_VERSION = JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf8')).version.replace(/\.0$/, '');

// Varios agentes ejecutan su propio servidor de desarrollo a la vez (puertos distintos):
// cada uno usa su propia caché de dependencias para no pisarse.
const portArg = (() => {
  const i = process.argv.indexOf('--port');
  return i !== -1 ? process.argv[i + 1] : 'default';
})();

/**
 * Lista de los archivos del juego (public/assets) con el tamaño y la huella de su contenido, metida en el propio programa: así es siempre la de
 * la versión que se está jugando. Con ella src/core/descarga.js no vuelve a bajar lo que no ha cambiado y sabe cuántos megas faltan.
 * Texto: «hora mapas… comun»; luego, por carpetas («ruta/»), «nombre tamaño huella mapas». Tamaño y mapas (un bit por mapa, y otro para lo que
 * vale en todos) en base 36.
 */
function huellas() {
  let raiz;
  const json = (ruta) => JSON.parse(readFileSync(join(raiz, ruta), 'utf8'));
  const cabecera = (glb) => {
    const f = openSync(join(raiz, glb), 'r'), n = Buffer.alloc(20);
    readSync(f, n, 0, 20, 0);
    const b = Buffer.alloc(n.readUInt32LE(12));
    readSync(f, b, 0, b.length, 20);
    closeSync(f);
    return JSON.parse(b.toString());
  };
  const materiales = (glb) => (cabecera(glb).materials || []).map((m) => m.name.split('.')[0]);
  /** Lo que hace falta en cualquier mapa: los soldados y las armas. Las carpetas guardan también piezas de otras versiones que no se piden. */
  const COMUN = { has: (ruta) => /^assets\/(characters\/(soldado|soldier_hr_anims|movimiento|tex\/(uniforme|cabezas|cuerpo|equipo)_?\w*)\.|weapons\/(?!arms_b\.))/.test(ruta) };
  /** Lo que pide un mapa al cargar: lo que nombra su .json, los modelos del kit, las texturas de sus materiales y su cielo. Orientativo: es para la barra. */
  const deMapa = (id) => {
    const M = 'assets/env/maps/', T = 'assets/env/textures/', C = 'assets/env/hdri/', I = 'assets/env/impostors/';
    const s = new Set([`${M}${id}.json`, `${M}${id}.glb`, `${T}materials.json`, `${T}detail/grunge.jpg`]);
    const nombra = (v, dir) => { if (v && typeof v === 'object') for (const [k, x] of Object.entries(v)) if (k === 'file') s.add(dir + x); else nombra(x, dir); };
    const mapa = json(`${M}${id}.json`), defs = json(`${T}materials.json`);
    for (const k of ['bake', 'vistas', 'nav', 'minimap']) nombra(mapa[k], M);
    const plantas = existsSync(join(raiz, `${I}impostores.json`)) ? json(`${I}impostores.json`) : { plantas: {} };
    for (const p of new Set([...(mapa.props || []).map((x) => x.id), ...Object.keys(mapa.arboles || {})])) {
      s.add(`assets/env/props/${p}.glb`);
      if (existsSync(join(raiz, `assets/env/props/${p}.glb`))) for (const { uri } of cabecera(`assets/env/props/${p}.glb`).images || []) if (uri && !uri.startsWith('data:')) s.add(posix.normalize(`assets/env/props/${uri}`)); // láminas que comparten varias piezas (las rocas, texturas del suelo: «../»)
      const roto = `assets/env/props/rotos/${p}.glb`; // sus trozos
      if (existsSync(join(raiz, roto))) s.add(roto).add('assets/env/props/rotos/rotos.json');
      const atlas = plantas.paginas?.[plantas.plantas[p]?.pagina];
      if (atlas) for (const f of ['impostores.json', atlas.color, atlas.normal, atlas.aux]) s.add(I + f);
    }
    const suyos = materiales(`${M}${id}.glb`);
    if (suyos.includes('alb_sierra_cerca')) suyos.push('alb_monte_suelo', 'alb_monte_mata'); // farTerrain.js
    for (const m of suyos) {
      for (const k of defs[m]?.maps || []) s.add(posix.normalize(`${T}${m}/${defs[m].files?.[k] || `${k}.webp`}`)); // hay materiales que usan las de otro («../»)
      if (defs[m]?.detail) s.add(`${T}detail/${defs[m].detail}.jpg`);
    }
    const cielo = existsSync(join(raiz, `${C}${id}_sky.json`)) ? id : 'calle_del_sol';
    s.add(`${C}${cielo}_sky.json`).add(`${C}${cielo}_sky_2k.hdr`);
    nombra(json(`${C}${cielo}_sky.json`), C);
    return s;
  };
  return {
    name: 'huellas',
    config({ root = '.', publicDir = 'public' }, { command }) {
      raiz = resolve(root, publicDir || '');
      if (command !== 'build' || !publicDir || !existsSync(join(raiz, 'assets'))) return undefined;
      const t = performance.now();
      const mapas = readdirSync(join(raiz, 'assets/env/maps')).filter((f) => f.endsWith('.json')).map((f) => f.slice(0, -5)).filter((id) => existsSync(join(raiz, `assets/env/maps/${id}.glb`))).sort();
      for (const id of mapas) for (const f of [`${id}.jpg`, `${id}_fondo.webp`]) if (!existsSync(join(raiz, `assets/ui/maps/${f}`))) console.warn(`[huellas] falta la foto assets/ui/maps/${f}, la del menú y la pantalla de carga`);
      const piden = [...mapas.map(deMapa), COMUN], lineas = [[Date.now(), ...mapas, 'comun'].join(' ')];
      let n = 0, bytes = 0;
      const anda = (dir) => {
        const todo = readdirSync(join(raiz, dir), { withFileTypes: true }).filter((e) => !/[\s]|^\./.test(e.name));
        const archivos = todo.filter((e) => e.isFile() || e.isSymbolicLink());
        if (archivos.length) lineas.push(dir);
        for (const { name } of archivos) {
          const b = readFileSync(join(raiz, dir, name)), ruta = dir + name;
          const bits = piden.reduce((s, m, i) => s + (m.has(ruta) ? 2 ** i : 0), 0);
          lineas.push(`${name} ${b.length.toString(36)} ${createHash('sha256').update(b).digest().subarray(0, 12).toString('base64url')} ${bits.toString(36)}`);
          n++;
          bytes += b.length;
        }
        for (const e of todo) if (e.isDirectory()) anda(`${dir}${e.name}/`);
      };
      anda('assets/');
      const texto = lineas.join('\n');
      console.info(`[huellas] ${n} archivos, ${(bytes / 1e6).toFixed(0)} MB; la lista ocupa ${(texto.length / 1024).toFixed(0)} KB (${Math.round(performance.now() - t)} ms)`);
      return { define: { __BDB_HUELLAS__: JSON.stringify(texto) } };
    },
  };
}

export default defineConfig({
  plugins: [huellas()],
  cacheDir: `node_modules/.vite-cache-${portArg}`,
  server: {
    host: '127.0.0.1',
    fs: { strict: false },
    watch: { ignored: ['**/tools/**/_cache/**', '**/docs/renders/**', '**/.venv/**', '**/node_modules/**'] },
  },
  build: {
    target: 'es2022',
    chunkSizeWarningLimit: 4000,
  },
});
