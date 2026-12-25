// Calcula la malla de navegación de un mapa y la deja junto a él, para que el juego no tenga que hacerla al desplegar.
//
//   node tools/world/hornea_nav.mjs <id> [--mapas public/assets/env/maps] [--salida carpeta] [--comprueba]
//
// Monta en Node, sin gráfica, las mismas fuentes que World.js (suelos del GLB, colisores del JSON y objetos del kit), con el código
// del propio juego, y escribe <id>_nav.bin y el campo `nav` de <id>.json ({ file, firma }). Hay que pasarlo al final de cada
// compilación del mapa y cada vez que cambie un objeto del kit con colisión: si la firma no cuadra, el juego recalcula la malla en
// segundo plano (unos segundos) y lo dice en la consola.
//   --mapas      carpeta con <id>.glb y <id>.json (la de una compilación en borrador, por ejemplo)
//   --salida     dónde escribir; por defecto, la misma
//   --comprueba  no escribe: solo dice si la malla publicada corresponde (código 1 si no)
// Con BDB_BORRADOR=<carpeta> (la misma de tools/test/servidor.mjs), las piezas y las fichas de materiales salen de ella si están.
import fs from 'node:fs';
import path from 'node:path';
import zlib from 'node:zlib';
import { fileURLToPath } from 'node:url';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const args = process.argv.slice(2);
const op = (k, d) => { const i = args.indexOf('--' + k); return i < 0 ? d : args[i + 1]; };
const id = args.find((a, i) => !a.startsWith('--') && !['--mapas', '--salida'].includes(args[i - 1]));
if (!/^[a-z0-9_]+$/.test(id || '')) { console.error('uso: node tools/world/hornea_nav.mjs <id> [--mapas carpeta] [--salida carpeta] [--comprueba]'); process.exit(2); }
const MAPAS = path.resolve(op('mapas', path.join(RAIZ, 'public/assets/env/maps')));
const SALIDA = path.resolve(op('salida', MAPAS));

// lo justo para que carguen los módulos del juego fuera de un navegador
globalThis.location ??= new URL('http://localhost/');
globalThis.self ??= globalThis;
globalThis.createImageBitmap ??= async () => ({ width: 4, height: 4, close() {} });
const lienzo = () => ({ width: 0, height: 0, style: {}, getContext: () => new Proxy({}, { get: (o, k) => (k in o ? o[k] : () => ({ width: 0, data: new Uint8ClampedArray(4), addColorStop() {} })), set: (o, k, v) => { o[k] = v; return true; } }) });
globalThis.document ??= { createElement: lienzo, createElementNS: lienzo };

const { createServer } = await import('vite');
const vite = await createServer({ root: RAIZ, logLevel: 'error', cacheDir: path.join(fs.mkdtempSync(path.join((await import('node:os')).tmpdir(), 'bdb-nav-'))), server: { middlewareMode: true, hmr: false, watch: null }, optimizeDeps: { noDiscovery: true }, appType: 'custom' });
let codigo = 0;
try {
  const THREE = await import('three/webgpu');
  const { uniform } = await import('three/tsl');
  const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
  const { MeshoptDecoder } = await import('three/addons/libs/meshopt_decoder.module.js');
  const { clasifica } = await vite.ssrLoadModule('/src/world/World.js');
  const { loadKitProps } = await vite.ssrLoadModule('/src/world/props.js');
  const { buildGameplay } = await vite.ssrLoadModule('/src/world/gameplay.js');
  const { entradaNav } = await vite.ssrLoadModule('/src/ai/nav/NavSystem.js');
  const nav = await vite.ssrLoadModule('/src/ai/nav/construye.js');

  const BORRADOR = process.env.BDB_BORRADOR && path.resolve(process.env.BDB_BORRADOR);
  const funde = (a, b) => (a && b && typeof a === 'object' && typeof b === 'object' && !Array.isArray(a) && !Array.isArray(b)
    ? Object.keys(b).reduce((o, k) => ({ ...o, [k]: k in o ? funde(o[k], b[k]) : b[k] }), a) : Array.isArray(a) && Array.isArray(b) ? [...a, ...b] : b);
  /** Archivo de public/assets, o el del borrador si lo hay; los JSON, con sus añadidos «x.mas.equipo.json» encima. */
  const delArbol = (f) => {
    const pub = path.join(RAIZ, 'public/assets', f), bor = BORRADOR && path.join(BORRADOR, 'assets', f);
    const base = bor && fs.existsSync(bor) ? bor : pub, dir = bor && path.dirname(bor);
    if (!bor || !f.endsWith('.json') || !fs.existsSync(dir)) return fs.readFileSync(base);
    const mas = fs.readdirSync(dir).filter((n) => n.startsWith(path.basename(f, '.json') + '.mas.') && n.endsWith('.json')).sort();
    return mas.length ? Buffer.from(JSON.stringify(mas.reduce((o, n) => funde(o, JSON.parse(fs.readFileSync(path.join(dir, n)))), JSON.parse(fs.readFileSync(base))))) : fs.readFileSync(base);
  };
  const lee = (url) => {
    const f = url.replace(/^.*?assets\//, '');
    const m = /^env\/maps\/([\w.-]+)$/.exec(f);
    return m ? fs.readFileSync(path.join(MAPAS, m[1])) : delArbol(f);
  };
  const cargador = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  // las texturas no hacen falta: se cambian por una vacía
  cargador.register((parser) => { parser.loadTexture = parser.loadTextureImage = async () => new THREE.Texture(); return { name: 'SIN_TEXTURAS' }; });
  const gltf = (url) => { const b = lee(url); return cargador.parseAsync(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), ''); };
  const engine = {
    assets: { gltf, json: async (url) => JSON.parse(lee(url)), texture: async () => new THREE.Texture() },
    collision: { addMesh() {}, addGeometry() {} },
    camera: new THREE.PerspectiveCamera(),
  };

  const t0 = performance.now();
  const data = await engine.assets.json(`assets/env/maps/${id}.json`);
  const defs = await engine.assets.json('assets/env/textures/materials.json');
  const root = new THREE.Group();
  const nivel = (await gltf(`assets/env/maps/${id}.glb`)).scene;
  nivel.traverse((o) => { if (o.isMesh) { clasifica(o, defs); o.matrixAutoUpdate = false; o.updateMatrix(); } });
  root.add(nivel);
  nivel.updateMatrixWorld(true);
  const kit = await loadKitProps(engine, root, data.props || [], { envDiffuse: uniform(1) });
  const gp = buildGameplay(engine, root, data);
  gp.ponNav(kit.navMesh);
  const world = { navMeshSources: gp.navMeshSources, bounds: gp.bounds, spawnPoints: gp.spawnPoints };
  const e = entradaNav(world);
  const firma = nav.firma(e.positions, e.indices, e);
  const t1 = performance.now();
  const mal = data.nav ? nav.difiere(data.nav.firma, firma) : 'el mapa no la trae';
  if (args.includes('--comprueba')) {
    console.log(mal ? `${id}: la malla de navegación no vale (${mal})` : `${id}: la malla de navegación corresponde al mapa`);
    codigo = mal ? 1 : 0;
  } else {
    const { navMesh } = await nav.construye(e);
    const t2 = performance.now();
    const bytes = nav.exporta(navMesh);
    const z = zlib.deflateSync(bytes, { level: 9 });
    let teselas = 0, poligonos = 0, util = 0;
    for (let i = 0; i < navMesh.getMaxTiles(); i++) {
      const h = navMesh.getTile(i).header();
      if (!h) continue;
      teselas++; poligonos += h.polyCount();
      const base = navMesh.getPolyRefBase(navMesh.getTile(i));
      for (let k = 0; k < h.polyCount(); k++) if (navMesh.getPolyFlags(base | k).flags) util++;
    }
    const escribe = (f, d) => { fs.writeFileSync(f + '.tmp~', d); fs.renameSync(f + '.tmp~', f); };
    fs.mkdirSync(SALIDA, { recursive: true });
    escribe(path.join(SALIDA, `${id}_nav.bin`), z);
    // en el JSON del mapa solo se toca `nav`, al final
    const txt = lee(`assets/env/maps/${id}.json`).toString();
    const { nav: _, ...resto } = JSON.parse(txt);
    escribe(path.join(SALIDA, `${id}.json`), JSON.stringify({ ...resto, nav: { file: `${id}_nav.bin`, firma } }));
    console.log(`${id}: ${e.mallas} mallas, ${Math.round(e.indices.length / 3000)}k triángulos; ${teselas} teselas, ${poligonos} polígonos (${util} a los que se llega); ${(bytes.length / 1024).toFixed(0)} KB, ${(z.length / 1024).toFixed(0)} comprimidos`);
    console.log(`  geometría ${(t1 - t0).toFixed(0)} ms, cálculo ${(t2 - t1).toFixed(0)} ms${data.nav ? `; la anterior: ${mal || 'era la misma'}` : ''}`);
  }
} catch (err) {
  console.error(err);
  codigo = 1;
} finally {
  await vite.close();
}
process.exit(codigo);
