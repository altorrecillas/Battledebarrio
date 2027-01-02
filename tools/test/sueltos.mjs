// Lo que se cae y se rompe del escenario, sin navegador:  node tools/test/sueltos.mjs [mapa…] [--azar=2] [-v]
//
// Monta el mapa con el cargador del juego (props.js) y comprueba: que con todo en su sitio la malla de colisión responde como si nadie pudiera
// moverse; que ningún objeto salta solo al tocarlo; que un tiro y una granada hacen lo suyo y no atraviesan paredes; que los trozos acaban en el
// suelo; que nadie se queda trabado; que lo volcado no sirve para trepar; y que al recoger todo queda, número a número, como al principio.
import fs from 'node:fs';
import path from 'node:path';

const RAIZ = path.resolve(import.meta.dirname, '../..'), PUB = path.join(RAIZ, 'public');
const mapas = process.argv.slice(2).filter((a) => !a.startsWith('-')), habla = process.argv.includes('-v');
let azar = Number(process.argv.find((a) => a.startsWith('--azar='))?.slice(7) || 1);
Math.random = () => { azar = (azar * 48271) % 2147483647; return azar / 2147483647; }; // los cascos salen al azar: que cada pasada sea la misma
globalThis.location ??= new URL('http://localhost/'); globalThis.self ??= globalThis; globalThis.window ??= globalThis;
globalThis.createImageBitmap ??= async () => ({ width: 4, height: 4, close() {} });
const lienzo = () => ({ width: 0, height: 0, style: {}, getContext: () => new Proxy({}, { get: (o, k) => (k in o ? o[k] : () => ({ width: 0, data: new Uint8ClampedArray(4), addColorStop() {} })), set: (o, k, v) => { o[k] = v; return true; } }) });
globalThis.document ??= { createElement: lienzo, createElementNS: lienzo };
const { createServer } = await import('vite');
const cache = fs.mkdtempSync(path.join((await import('node:os')).tmpdir(), 'sueltos-'));
const vite = await createServer({ root: RAIZ, configFile: false, logLevel: 'error', cacheDir: cache, server: { middlewareMode: true, hmr: false, watch: null, ws: false, fs: { strict: false } }, optimizeDeps: { noDiscovery: true }, appType: 'custom' });
const THREE = await import('three/webgpu'), { uniform } = await import('three/tsl');
const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js'), { MeshoptDecoder } = await import('three/addons/libs/meshopt_decoder.module.js');
const src = (f) => vite.ssrLoadModule(`/src/${f}`);
const [{ clasifica }, { loadKitProps }, { buildGameplay }, { CollisionWorld }, { ObjetosSueltos }, { ShadowProxies }, { Descarte }, { Combat }] = await Promise.all(['world/World.js', 'world/props.js', 'world/gameplay.js', 'physics/CollisionWorld.js', 'world/Sueltos.js', 'render/ShadowProxies.js', 'world/Descarte.js', 'combat/Combat.js'].map(src));
const NO_SHOOT = new Set(['flat', 'foliage', 'fabric', 'signs', 'interior', 'decals', 'scrim', 'netting', 'mp_lona']);
const lee = (u) => fs.readFileSync(path.join(PUB, 'assets', u.replace(/^.*?assets\//, '')));
const cargador = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
cargador.register((p) => { p.loadTexture = p.loadTextureImage = async () => new THREE.Texture(); return { name: 'SIN' }; });
const gltf = (u) => { const b = lee(u); return cargador.parseAsync(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), ''); };
const info = console.info; console.info = habla ? info : () => {};

export const DT = 1 / 60;
// dónde estalla la granada, por dónde se corre y dónde se cerca a alguien. En un mapa que no esté aquí, donde más sillas y mesas haya juntas
const TERRAZA = {
  albanchez: { suelo: [-59.95, 15.25, 74.9], rutas: [[[-56.6, 15.25, 73.9], [-63.2, 15.25, 75.35]], [[-63.2, 15.25, 75.35], [-56.6, 15.25, 73.9]], [[-59.5, 15.25, 72.4], [-60.2, 15.25, 77.2]]] },
  calle_del_sol: { suelo: [-14.8, 0, 2.3], rutas: [[[-17.8, 0, 0.6], [-11.8, 0, 4]], [[-11.8, 0, 4], [-17.8, 0, 0.6]], [[-18.5, 0, 2.3], [-11, 0, 2.3]]] },
  mp_calas: { suelo: [57.5, 1.83, 166], rutas: [[[60.9, 1.51, 166], [54.1, 1.86, 166]], [[59.19, 1.66, 168.95], [55.81, 1.89, 163.05]], [[55.78, 1.85, 168.93], [59.22, 1.68, 163.07]]] }, // la arena, junto a las mesas del chiringuito
  mp_jaen: { suelo: [1, 25.74, -28], rutas: [[[4.4, 25.74, -28], [-2.4, 25.74, -28]], [[4.29, 25.74, -27.13], [-2.29, 25.74, -28.87]], [[1, 25.74, -24.6], [1, 25.74, -31.4]]] },
};
function terraza(S, C) {
  const f = S.fisica, q = S.lugares.map((p, i) => i).filter((i) => S.fichas[i].son === 'aluminio');
  const cerca = (i) => q.filter((j) => Math.hypot(f.P0[i * 3] - f.P0[j * 3], f.P0[i * 3 + 2] - f.P0[j * 3 + 2]) < 3.5 && Math.abs(f.P0[i * 3 + 1] - f.P0[j * 3 + 1]) < 0.6);
  let l = []; for (const i of q) { const k = cerca(i); if (k.length > l.length) l = k; }
  if (!l.length) return null;
  const x = l.reduce((a, i) => a + f.P0[i * 3], 0) / l.length, z = l.reduce((a, i) => a + f.P0[i * 3 + 2], 0) / l.length, alto = Math.max(...l.map((i) => f.P0[i * 3 + 1])) + 1;
  const y = (px, pz) => C.rayoMapa(new THREE.Vector3(px, alto, pz), new THREE.Vector3(0, -1, 0), 4, true)?.point.y ?? alto - 1.4, p = (a, r) => [x + Math.cos(a) * r, y(x + Math.cos(a) * r, z + Math.sin(a) * r) + 0.02, z + Math.sin(a) * r];
  return { suelo: [x, y(x, z), z], rutas: [0, 1.05, 2.1].map((a) => [p(a, 3.4), p(a + Math.PI, 3.4)]) };
}
class Bus { constructor() { this.m = new Map(); this.dicho = []; } on(e, f) { (this.m.get(e) ?? this.m.set(e, []).get(e)).push(f); } off(e, f) { const l = this.m.get(e); l?.splice(l.indexOf(f), 1); } emit(e, d) { this.dicho.push([e, d]); for (const f of this.m.get(e) || []) f(d); } }

/** El mapa montado como en World.js, sin lo que solo es dibujo. `con`: con objetos sueltos. */
export async function monta(id, con = true) {
  const data = JSON.parse(lee(`assets/env/maps/${id}.json`)), defs = JSON.parse(lee('assets/env/textures/materials.json'));
  const bus = new Bus(), camera = new THREE.PerspectiveCamera(80, 16 / 9, 0.05, 500), collision = new CollisionWorld();
  const engine = { assets: { gltf, json: async (u) => JSON.parse(lee(u)), texture: async () => new THREE.Texture() }, collision, camera, bus, settings: { quality: 'high' } };
  const root = new THREE.Group(), nivel = (await gltf(`assets/env/maps/${id}.glb`)).scene, mallas = [];
  nivel.traverse((o) => { if (o.isMesh) { clasifica(o, defs); o.matrixAutoUpdate = false; o.updateMatrix(); mallas.push(o); } });
  root.add(nivel); nivel.updateMatrixWorld(true);
  for (const m of mallas) { if (m.userData.backdrop) continue; if (m.userData.ground) collision.addMesh(m, { surface: m.userData.surface }); else if (!NO_SHOOT.has(m.userData.kin)) collision.addMesh(m, { surface: m.userData.surface, solid: false }); }
  const siluetas = new ShadowProxies(), sueltos = con ? new ObjetosSueltos(engine, data.props) : null;
  const kit = await loadKitProps(engine, root, data.props, { envDiffuse: uniform(1), siluetas, sueltos });
  buildGameplay(engine, root, data);
  siluetas.construye();
  const descarte = new Descarte(engine);
  descarte.ponPiezas(kit.tandas);
  const t0 = performance.now();
  collision.finalize();
  engine.world = { depositos: [] };
  const t1 = performance.now();
  sueltos?.prepara(kit);
  const combat = new Combat({ engine, collision, bus });
  const M = { id, data, bus, engine, camera, collision, siluetas, sueltos, kit, descarte, combat, f: sueltos?.fisica, ms: { malla: t1 - t0, prepara: performance.now() - t1 } };
  M.paso = (dt = DT) => { sueltos.update(dt); kit.update(dt, camera); };
  M.mira = (x, y, z) => { camera.position.set(x + 6, y + 4, z + 6); camera.lookAt(x, y, z); camera.updateMatrixWorld(true); };
  M.corre = (s) => { let n = 0, peor = 0, suma = 0; for (; n < s * 60; n++) { const t = performance.now(); M.paso(); const d = performance.now() - t; suma += d; peor = Math.max(peor, d); if (n > 10 && !M.f.nd && !M.f.nq && !sueltos.cascos.n && !sueltos.cola.length) break; } return { s: n / 60, ms: suma / n, peor }; };
  return M;
}

/** Todo lo que no es de paso: para saber si dos momentos son el mismo. */
function foto(M) {
  const h = (a) => { let x = 2166136261; const b = new Uint32Array(a.buffer, a.byteOffset, a.byteLength >> 2); for (let i = 0; i < b.length; i++) x = Math.imul(x ^ b[i], 16777619); return x >>> 0; };
  const o = { malla: M.collision._mios.map((m) => h(m.ix)), sombra: [...M.siluetas.mueven.values()].flat().map((p) => p.position).filter((p, i, l) => l.indexOf(p) === i).map((p) => h(p.array)) };
  o.quietas = M.kit.tandas.map((t) => [h(t.esferas), h(t.prop), t.estado ? h(Int32Array.from(t.estado)) : 0]);
  o.dibujo = M.kit.group.children.filter((c) => c.isInstancedMesh && c.name.includes('_LOD')).map((c) => [c.name, c.count, h(c.instanceMatrix.array.slice(0, c.count * 16))]);
  o.sitio = [h(M.f.P), h(M.f.Q), h(Uint32Array.from(M.f.E)), M.f.nd, M.f.nm, M.f.nq];
  o.vivos = [M.kit.trozos.vivas, M.kit.moviles.de.size, M.sueltos.rotos.size, M.sueltos.cascos.n];
  return JSON.stringify(o);
}

let mal = 0;
const ok = (v, t) => { if (!v) mal++; console.log(`${v ? 'bien ' : 'MAL  '} ${t}`); };
let semilla = 7; const az = () => { semilla = (semilla * 16807) % 2147483647; return semilla / 2147483647; };

async function prueba(id) {
  console.log(`--- ${id}`);
  const M = await monta(id), N = await monta(id, false), { f, sueltos: S, collision: C, kit } = M, D = new THREE.Vector3(), O = new THREE.Vector3();
  const L = S.lugares, nombre = (i) => `${i}:${L[i].id}`;
  console.log(`      ${L.length} objetos, ${f.clavado.reduce((a, b) => a + b, 0)} solo se rompen; prepararlos, ${M.ms.prepara.toFixed(0)} ms; malla ${N.ms.malla.toFixed(0)} → ${M.ms.malla.toFixed(0)} ms`);
  M.mira(...L[0].pos); M.paso(0.3); M.paso(0.3);
  const F0 = foto(M);

  // ---------------- con todo en su sitio, como si nadie pudiera moverse
  const rayos = Array.from({ length: 30000 }, () => { const p = L[Math.floor(az() * L.length)].pos, r = [p[0] + (az() - 0.5) * 6, p[1] + az() * 2.5, p[2] + (az() - 0.5) * 6], q = [p[0] + (az() - 0.5) * 0.5, p[1] + az() * 0.7, p[2] + (az() - 0.5) * 0.5]; return [...r, q[0] - r[0], q[1] - r[1], q[2] - r[2]]; });
  const lanza = (c, solid) => rayos.map((r) => { const h = c.raycast(O.set(r[0], r[1], r[2]), D.set(r[3], r[4], r[5]).normalize(), 30, { solid }); return h ? h.distance : -1; });
  const distintos = (a, b) => a.reduce((n, x, i) => n + (Math.abs(x - b[i]) > 1e-6), 0);
  ok(!distintos(lanza(C, true), lanza(N.collision, true)) && !distintos(lanza(C, false), lanza(N.collision, false)), 'en reposo, balas y cuerpos encuentran lo mismo que sin objetos sueltos (60.000 rayos)');
  let t = performance.now(); for (let k = 0; k < 20000; k++) S.update(DT); t = (performance.now() - t) / 20000;
  ok(t < 0.002 && f.nd === 0, `en reposo, ${(t * 1e6).toFixed(0)} ns por fotograma`);

  // ---------------- al tocarlos sin empujar, cada uno se queda donde está
  let saltan = [], peor = 0;
  for (let i = 0; i < f.n; i++) {
    if (f.clavado[i] || f.hincado[i] || !f.fo[i]) continue;
    f.despierta(i);
    const x = f.P[i * 3], y = f.P[i * 3 + 1], z = f.P[i * 3 + 2];
    let vmax = 0;
    for (let k = 0; k < 180 && f.nd; k++) { M.sueltos.update(DT); vmax = Math.max(vmax, Math.hypot(f.V[i * 3], f.V[i * 3 + 1], f.V[i * 3 + 2])); }
    const d = Math.hypot(f.P[i * 3] - x, f.P[i * 3 + 1] - y, f.P[i * 3 + 2] - z);
    peor = Math.max(peor, d);
    const cae = C.rayoMapa(O.set(x, y, z), D.set(0, -1, 0), 3, true)?.normal.y > 0.985; // en cuesta, resbala o rueda un palmo
    if (d > (cae ? 0.12 : 0.35) || vmax > 1.2) saltan.push(`${nombre(i)} ${(d * 100).toFixed(0)} cm, ${vmax.toFixed(1)} m/s en ${L[i].pos.map((v) => v.toFixed(1))}`);
    if (i % 20 === 0) S.recoge();
  }
  S.recoge();
  ok(!saltan.length, `ninguno salta solo al tocarlo (el que más, ${(peor * 100).toFixed(1)} cm)${saltan.length ? `: ${saltan.length}\n        ${saltan.join('\n        ')}` : ''}`);
  M.paso(0.3);
  ok(foto(M) === F0, 'y al recogerlos, todo como al principio');

  // ---------------- un tiro a cada maceta y a cada caja
  const def = { id: 'toro_ar', damage: 28, range: 200 }, tirador = { alive: true, team: 0 };
  let rotas = 0, macetas = 0, enElAire = [], lejos = [], tardan = 0, msPeor = 0; const desde = [];
  for (let i = 0; i < f.n; i++) {
    if (S.fichas[i].que !== 'rompe') continue;
    const c = O.set(f.P[i * 3], f.P[i * 3 + 1], f.P[i * 3 + 2]).clone(), v = [];
    for (let a = 0; a < 16 && !v.length; a++) for (const alto of [0.3, 1, -0.6]) { // desde donde se la vea
      const o = new THREE.Vector3(c.x + Math.cos(a * 0.393) * 2, c.y + alto, c.z + Math.sin(a * 0.393) * 2), d = c.clone().sub(o).normalize(), h = C.raycast(o, d, 4);
      if (h?.suelto === i || (f.fino[i] && !h)) { v.push(o, d); break; }
    }
    if (!v.length) continue;
    macetas++;
    M.mira(c.x, c.y, c.z);
    for (let k = 0; k < S.fichas[i].tiros; k++) M.combat.fire(tirador, def, v[0], v[1].clone());
    for (let k = 0; k < S.fichas[i].tiros; k++) if (!S.rotos.has(i)) { M.paso(); const q = f.E[i] === 1 || f.E[i] === 2 ? 1 : 0; if (q && !S.rotos.has(i)) { S._encola({ i, d: 0 }); } }
    M.paso();
    if (!S.rotos.has(i)) continue;
    rotas++;
    if (rotas % 12) { S.recoge(); continue; } // de una de cada doce, hasta que se pose
    const r = S.rotos.get(i), z0 = M.corre(9);
    msPeor = Math.max(msPeor, z0.peor); tardan = Math.max(tardan, z0.s); desde.push(z0.ms);
    for (let k = 0; k < r.n; k++) {
      const o = k * 16, x = r.d[o], y = r.d[o + 1], z = r.d[o + 2], h = C.rayoMapa(O.set(x, y + 0.1, z), D.set(0, -1, 0), 40), radio = 0.36 * r.escala;
      if (!h || y - h.point.y > radio || y - h.point.y < -0.05) enElAire.push(`${nombre(i)} trozo ${k} a ${h ? (y - h.point.y).toFixed(2) : '?'} m${habla ? ` de ${c.toArray().map((v) => v.toFixed(1))} a ${[x, y, z].map((v) => v.toFixed(1))}` : ''}`);
      if (Math.hypot(x - c.x, z - c.z) > 4 + 0.5 * Math.max(0, c.y - y)) lejos.push(`${nombre(i)} trozo ${k} a ${Math.hypot(x - c.x, z - c.z).toFixed(1)} m`);
    }
    S.recoge();
  }
  ok(rotas === macetas && (macetas > (id.startsWith('mp_') ? 20 : 50) || !TERRAZA[id]), `${rotas} de ${macetas} se rompen con sus tiros`);
  ok(!enElAire.length, `los trozos acaban apoyados${enElAire.length ? `: ${enElAire.length}\n        ${enElAire.slice(0, 30).join('\n        ')}` : ''}`);
  ok(lejos.length < 3, `y a menos de 4 m (más, si caen de alto)${lejos.length ? `: ${lejos.slice(0, 8).join(' · ')}` : ''}; lo que más tarda, ${tardan.toFixed(1)} s; ${(desde.reduce((a, b) => a + b, 0) / (desde.length || 1)).toFixed(3)} ms por fotograma, el peor ${msPeor.toFixed(2)}`);

  // ---------------- granada en la terraza
  const { suelo, rutas } = TERRAZA[id] ?? terraza(S, C) ?? { suelo: [...L[0].pos], rutas: [] }, G = new THREE.Vector3(suelo[0], suelo[1] + 0.05, suelo[2]);
  M.mira(G.x, G.y, G.z);
  for (let v = 0; v < 3; v++) {
    S.recoge(); M.paso(0.3); M.bus.dicho.length = 0;
    t = performance.now(); M.combat.explode(G, { radius: 7.5 }); const te = performance.now() - t;
    const z = M.corre(15);
    if (v) console.log(`      granada en la terraza: ${f.nm} movidos, ${S.rotos.size} rotos; estallar ${te.toFixed(2)} ms; ${z.ms.toFixed(3)} ms por fotograma, el peor ${z.peor.toFixed(2)}; quieto a ${z.s.toFixed(1)} s`);
    if (v === 2) ok(f.nm > 6 && z.ms < 1 && z.s < 14.9, 'la granada tira la terraza y se calma');
  }
  const nuevo = []; for (let q = 0; q < f.nm; q++) { const i = f.mov[q]; if (f.E[i] !== 2 || f.fino[i]) continue; const h = C.raycast(O.set(f.P[i * 3], f.cj[i * 6 + 4] + 0.6, f.P[i * 3 + 2]), D.set(0, -1, 0), 2); if (h?.suelto === i || h?.object === null) nuevo.push(i); }
  const quietasMal = f.mov.slice(0, f.nm).filter((i) => f.E[i] === 2 && !(kit.matriz(i).elements.every((x, k) => { const m = new Float32Array(16); f.matriz(i, m, 0); return Math.abs(x - m[k]) < 1e-5; })));
  ok(!quietasMal.length && kit.moviles.de.size === 0, 'lo caído se dibuja otra vez entre lo quieto, en su sitio nuevo');
  console.log(`      balas desde arriba: dan en ${nuevo.length} de los que las paraban y se han movido`);
  // pared por medio: ninguna granada rompe lo que no ve
  let ciegas = 0, pasan = 0;
  for (let k = 0; k < 150; k++) {
    const i = Math.floor(az() * f.n), a = az() * 6.28, r = 1 + az() * 5, c = O.set(f.P0[i * 3] + Math.cos(a) * r, f.P0[i * 3 + 1] + 0.3, f.P0[i * 3 + 2] + Math.sin(a) * r).clone();
    S.recoge();
    if (!S._tapado(c, i) || S.fichas[i].que !== 'rompe') continue;
    ciegas++;
    M.combat.explode(c, { radius: 7.5 });
    for (let q = 0; q < 4; q++) M.paso();
    if (S.rotos.has(i)) pasan++;
  }
  ok(ciegas > 5 && !pasan, `ninguna rompe a través de una pared (${ciegas} casos)`);
  S.recoge();

  // ---------------- personas
  const anda = (de, a, vel, c, S2) => { const p = new THREE.Vector3(...de), v = new THREE.Vector3(), w = new THREE.Vector3(); let suelo = true, t = 0, parado = 0, max = de[1]; for (; t < 14; t += DT) { w.set(a[0] - p.x, 0, a[2] - p.z); const l = w.length(); if (l < 0.35) break; w.multiplyScalar(vel / l); const k = 1 - Math.exp(-12 * DT), x = p.x, z = p.z; v.x += (w.x - v.x) * k; v.z += (w.z - v.z) * k; v.y -= 18 * DT; const r = c.moveCharacter(p, v, DT, { radius: 0.34, height: 1.78, wasOnGround: suelo }); suelo = r.onGround; if (Math.hypot(p.x - x, p.z - z) / DT < 0.5) parado += DT; max = Math.max(max, p.y); S2?.update(DT); } return { t, parado, max }; };
  for (const [a, b] of rutas) { const h = anda(a, b, 6.2, N.collision), n = anda(a, b, 6.2, C, S); ok(n.t < 13, `por la terraza corriendo: antes ${h.t < 13 ? `${h.t.toFixed(1)} s` : 'no pasaba'}; ahora ${n.t.toFixed(1)} s (parado ${n.parado.toFixed(1)}), ${f.nm} apartados`); }
  // rodeado de cosas volcadas en un portal inventado: se sale siempre y no se sube a nada
  for (const que of ['barrel_wine_01', 'barrel_oil_01', 'butane_bottle_01', 'pallet_wood_01', 'terrace_table_01', 'mp_mesa_terraza', 'palm_pot_01', 'tv_old_01']) {
    const cual = L.map((p, i) => i).filter((i) => L[i].id === que && !f.clavado[i]);
    if (!cual.length) continue;
    S.recoge();
    cual.slice(0, 8).forEach((i, k, l) => { const a = (k / l.length) * 6.28, h = f.cj[i * 6 + 4] - f.cj[i * 6 + 1]; f.pon(i, [suelo[0] + Math.cos(a) * 1.05, suelo[1] + h / 2 + 0.02, suelo[2] + Math.sin(a) * 1.05, 0.7071, 0, 0, 0.7071]); f.despierta(i); });
    for (let k = 0; k < 240 && f.nd; k++) S.update(DT);
    const s = [0, 1.6, 3.1, 4.7].map((a) => anda(suelo, [suelo[0] + Math.cos(a) * 3, suelo[1], suelo[2] + Math.sin(a) * 3], 4.6, C, S));
    ok(s.every((x) => x.t < 9 && x.max < suelo[1] + 0.4), `cercado por ${Math.min(8, cual.length)} ${que}: sale en ${s.map((x) => x.t.toFixed(1)).join(', ')} s sin subirse a nada (${Math.max(...s.map((x) => x.max - suelo[1])).toFixed(2)} m)`);
  }
  // ---------------- lo clavado en la arena: nadie lo tira al pasar, y una bala o una granada sí
  const firmes = L.map((p, i) => i).filter((i) => f.hincado[i] && !f.clavado[i]);
  if (firmes.length) {
    S.recoge(); M.paso(0.3);
    let movidas = 0, trabados = 0, enPie = 0; const p0 = f.P.slice();
    for (const i of firmes) for (const [dx, lado] of [[2, 0], [-2, 0.15], [1.4, 0.3], [-1.4, -0.45]]) { // de frente contra el palo y rozándolo
      const [x, y, z] = L[i].pos, suelo = (px, pz) => C.rayoMapa(O.set(px, y + 1.2, pz), D.set(0, -1, 0), 4, true)?.point.y ?? y;
      const de = [x + lado, suelo(x + lado, z + dx), z + dx], a = [x + lado, 0, z - dx], n = anda(de, a, 6.2, C, S);
      if (lado && n.t > 13 && anda(de, a, 6.2, N.collision).t < 13) trabados++;
    }
    for (const i of firmes) if (f.E[i] !== 0 || Math.hypot(f.P[i * 3] - p0[i * 3], f.P[i * 3 + 1] - p0[i * 3 + 1], f.P[i * 3 + 2] - p0[i * 3 + 2]) > 1e-9) movidas++;
    ok(!movidas && !trabados, `${firmes.length} clavados en la arena: corriendo contra el palo no se mueve ninguno (${movidas}) y quien lo roza pasa (${trabados} trabados)`);
    for (const i of firmes) { S.recoge(); S._da(i, O.set(f.P[i * 3], f.P[i * 3 + 1], f.P[i * 3 + 2]).clone(), D.set(1, 0, 0).clone(), 2.9); M.corre(20); if (f.R[i * 9 + 4] > 0.85 || f.E[i] !== 2) enPie++; }
    for (const i of firmes) { S.recoge(); M.paso(0.3); M.combat.explode(O.set(L[i].pos[0] + 1.5, L[i].pos[1] + 0.2, L[i].pos[2]).clone(), { radius: 7.5 }); M.corre(20); if (f.R[i * 9 + 4] > 0.85 || f.E[i] !== 2) enPie++; }
    ok(!enPie, `y con una bala de pistola o una granada caen, y se quedan quietos (${enPie} que no)`);
  }
  // ---------------- lo que contaría un servidor
  S.recoge(); M.combat.explode(G, { radius: 7.5 }); M.corre(15);
  const e = JSON.parse(JSON.stringify(S.estado()));
  S.ponEstado(e); M.paso(0.3);
  ok(JSON.stringify(S.estado().movidos.map((m) => m.map((v) => +v.toFixed(3))).sort()) === JSON.stringify(e.movidos.map((m) => m.map((v) => +v.toFixed(3))).sort()) && S.estado().rotos.length === e.rotos.length, `estado(): ${e.rotos.length} rotos y ${e.movidos.length} movidos en ${JSON.stringify(e).length} letras, y ponEstado() lo deja igual`);
  M.bus.emit('match:start', {}); M.mira(...L[0].pos); M.paso(0.3); M.paso(0.3);
  ok(foto(M) === F0, 'empieza otra partida: número a número, como al principio');
  M.siluetas.dispose(); S.dispose(); kit.dispose(); C.clear();
}

if (process.argv[1] === import.meta.filename) {
  for (const id of mapas.length ? mapas : ['albanchez', 'calle_del_sol']) await prueba(id);
  console.log(mal ? `${mal} MAL` : 'todo bien');
  await vite.close();
  fs.rmSync(cache, { recursive: true, force: true });
  process.exit(mal ? 1 : 0);
}
