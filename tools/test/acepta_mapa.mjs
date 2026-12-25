// Pruebas de aceptación de un mapa que se pueden medir solas (docs/maps/miami_platja/PLAN.md §7).
//
//   node tools/test/acepta_mapa.mjs <mapa> [--parte estatica|partida] [--solo 1,2,3] [--corte] [--vistas f.json] [--salida f.json]
//                                   [--tope 170] [--paso 0.5] [--minutos 1] [--calidad high] [--cifras '{"mb":60}'] [--tiempos]
//
//   --parte estatica  sin bots: 1 descarga · 2 triángulos y mallas · 3 texturas y uniformes por sombreador · 5 memoria · 7 recorrido
//                     del suelo con la física del jugador · 8 suelo al alcance de los bots · 9 salidas · 10 caminos entre bases ·
//                     14 líneas de tiro largas · 15 texeles por metro · 16 lightmap
//   --parte partida   con bots: 4 tiempo de fotograma en vistas fijas (1080p) · 6 errores de consola. Pide la gráfica en exclusiva.
//   --corte           trozo de mapa: 9, 10 y 14 se miden pero no suspenden
//   --vistas          [{ n, ojo: [x, y, z], yaw, pitch, fov }]; sin ellas se eligen diez sitios muy abiertos
//   --tope            segundos como mucho para el recorrido del suelo; si no llega a todo, lo dice
//   BDB_MAPAS / BDB_BORRADOR: mapa en borrador (ver servidor.mjs)
//
// Cada línea sale como  BIEN / FALLA / DATO / SIN PROBAR. Código 1 si algo falla.
import puppeteer from 'puppeteer-core';
import fs from 'node:fs';
import path from 'node:path';
import { servir } from './servidor.mjs';

const args = process.argv.slice(2);
const op = (k, d) => { const i = args.indexOf('--' + k); return i < 0 ? d : args[i + 1]?.startsWith('--') || args[i + 1] === undefined ? true : args[i + 1]; };
const mapa = args[0];
if (!/^[a-z0-9_]+$/.test(mapa || '')) { console.error('uso: node tools/test/acepta_mapa.mjs <mapa> [--parte estatica|partida] …'); process.exit(2); }
const parte = op('parte', 'todo'), corte = !!op('corte', false), calidad = op('calidad', 'high');
const solo = op('solo') ? new Set(String(op('solo')).split(',').map(Number)) : null;
const toca = (n) => !solo || solo.has(n);
const TOPE = Number(op('tope', 170)), PASO = Number(op('paso', 0.5)), MINUTOS = Number(op('minutos', 1));
const C = {
  mb: 60, triangulos: 900000, mallas: 150, texturas: 16, texturasNuevas: 14, bufers: 12, mediana: 16.6, p95: 20, alcanzable: 0.98,
  salidas: [12, 12, 16], separacion: 1.5, camino: 205, caminoMin: 150, lineas: 2, lineaMax: 150, texeles: 512, lightmap: 10,
  ...JSON.parse(op('cifras', '{}')),
};
const res = [];
const pon = (n, nombre, ok, texto, datos) => {
  const e = ok === null ? 'DATO' : ok === undefined ? 'SIN PROBAR' : ok ? 'BIEN' : 'FALLA';
  res.push({ n, nombre, estado: e, texto, datos });
  console.log(`${String(n).padStart(2)} ${e.padEnd(10)} ${nombre}: ${texto}`);
};
const med = (a, q = 0.5) => (a.length ? [...a].sort((x, y) => x - y)[Math.min(a.length - 1, Math.floor(a.length * q))] : NaN);

async function abre(extra, sinTope) {
  const srv = await servir(null, `/?dev=1&quality=${calidad}&dynres=0&map=${mapa}${extra}`);
  const nav = await puppeteer.launch({
    executablePath: '/usr/bin/chromium', headless: 'new', protocolTimeout: 900000, defaultViewport: { width: 1920, height: 1080 },
    args: ['--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--autoplay-policy=no-user-gesture-required', '--disable-background-timer-throttling',
      '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows', '--window-size=1920,1080', ...(sinTope ? ['--disable-gpu-vsync', '--disable-frame-rate-limit'] : [])],
  });
  const page = await nav.newPage();
  const errores = [], pedidos = new Map();
  page.on('console', (m) => { if (process.argv.includes('--tiempos') && m.text().startsWith('[acepta]')) console.log(m.text()); if (m.type() === 'error') errores.push(m.text().slice(0, 300)); });
  page.on('pageerror', (e) => errores.push('pageerror ' + e.message.slice(0, 300)));
  page.on('response', (r) => {
    const u = new URL(r.url()).pathname;
    if (u.includes('/assets/') && r.ok()) pedidos.set(u, Number(r.headers()['content-length'] || 0));
  });
  await page.evaluateOnNewDocument(() => {
    const Real = window.WebSocket;
    window.WebSocket = function (u, p) { return String(p || '').includes('vite') ? { addEventListener() {}, removeEventListener() {}, send() {}, close() {}, readyState: 0 } : new Real(u, p); };
  });
  await page.goto(srv.url, { waitUntil: 'domcontentloaded', timeout: 180000 });
  await page.waitForFunction('window.__BDB_READY === true', { timeout: 280000, polling: 200 });
  const id = await page.evaluate(() => window.__BDB_WORLD.id ?? window.__BDB_WORLD.root?.name?.split(':')[1]);
  if (id && id !== mapa) { await nav.close(); await srv.cerrar(); throw new Error(`se ha cargado «${id}» y no «${mapa}»: faltan sus archivos (¿BDB_BORRADOR?)`); }
  return { page, errores, pedidos, cierra: async () => { await nav.close(); await srv.cerrar(); } };
}

// ------------------------------------------------------------------------------------------------------------------- sin bots
/** Todo lo que se mide dentro de la página. */
const enPagina = async ({ TOPE, PASO, pruebas }) => {
  const toca = (n) => !pruebas || pruebas.includes(n);
  const E = window.__BDB_ENGINE, W = window.__BDB_WORLD, L = window.__BDB_MATLIB, col = E.collision, pl = window.__BDB_WEAPONS.player;
  const V = pl.position.constructor; // Vector3
  const salida = {};
  E.stop?.(); // la física de la prueba necesita la CPU
  const t00 = performance.now(), marca = (q) => console.info(`[acepta] ${q}: ${((performance.now() - t00) / 1000).toFixed(1)} s`);
  const G = 24, SALTO = Math.sqrt(2 * G * 1.1), VEL = 4.6, DT = 1 / 30;

  // ---- 2 y 5
  const root = W.root || E.scene.children.find((o) => o.name?.startsWith('world:'));
  let mallas = 0, dibujados = 0; const unicas = new Map();
  root.traverse((o) => {
    if (!o.isMesh || !o.geometry?.attributes?.position) return;
    const g = o.geometry, t = (g.index ? g.index.count : g.attributes.position.count) / 3;
    mallas++;
    dibujados += t * (o.isInstancedMesh ? o.count : 1);
    unicas.set(g.uuid, t);
  });
  let nivel = 0, nNivel = 0; const deNivel = [];
  root.traverse((o) => { if (o.name === 'level') o.traverse((m) => { if (m.isMesh) { deNivel.push(m); nNivel++; nivel += (m.geometry.index ? m.geometry.index.count : m.geometry.attributes.position.count) / 3; } }); });
  // las del archivo: el juego trocea las grandes para no dibujar lo que no se ve
  const arch = await fetch(`${W.minimap.image.replace(/[^/]*$/, '')}${W.id}.glb`).then((x) => x.arrayBuffer()).then((b) => JSON.parse(new TextDecoder().decode(new Uint8Array(b, 20, new DataView(b).getUint32(12, true)))));
  const enArchivo = arch.nodes.filter((n) => n.mesh !== undefined).length;
  salida.geo = { mallas, enArchivo, nivel: Math.round(nivel), nNivel, unicos: Math.round([...unicas.values()].reduce((a, b) => a + b, 0)), dibujados: Math.round(dibujados), stats: E.stats() };

  // ---- 3
  const prog = [...(E.renderer._pipelines?.programs?.fragment ?? [])].map(([code, st]) => {
    const s = code.match(/uniform\s+(?:\w+p\s+)?[iu]?sampler\w+/g) || code.match(/var\s+\w+\s*:\s*texture\w*/g) || [];
    // cada ranura de sonda es un cubo y se quitan todas donde solo caben 16 texturas (main.js): queda uno, el cielo
    const cubos = s.filter((x) => /cube/i.test(x)).length;
    return { n: st.name || '?', t: s.length, sin: s.length - Math.max(0, cubos - 1), b: (code.match(/uniform\s+\w+\s*\{/g) || code.match(/var<uniform>/g) || []).length };
  });
  salida.prog = prog.sort((a, b) => b.sin - a.sin);

  // ---- 7: el suelo entero, con la cápsula y la física del jugador, desde las salidas
  const S = W.spawnPoints, inicios = [...S.A, ...S.B, ...S.FFA].map((s) => s.position);
  const nodos = [], cubo = new Map(), sigue = [];
  const clave = (i, k) => i * 65536 + k;
  const busca = (i, k, y) => cubo.get(clave(i + 20000, k + 20000))?.find((n) => Math.abs(nodos[n].y - y) < 0.45);
  const nuevo = (p) => {
    const i = Math.round(p.x / PASO), k = Math.round(p.z / PASO), q = busca(i, k, p.y);
    if (q !== undefined) return q;
    const n = nodos.length, c = clave(i + 20000, k + 20000);
    nodos.push({ i, k, x: p.x, y: p.y, z: p.z, sale: [], entra: [], anda: [] });
    if (!cubo.has(c)) cubo.set(c, []);
    cubo.get(c).push(n); sigue.push(n);
    return n;
  };
  const p = new V(), v = new V();
  const minY = W.bounds.min.y - 6;
  /** Anda (o salta) de un nodo hacia (tx, tz). Devuelve la posición de llegada, 'fuera' si cae al vacío o null si no pasa. */
  const mueve = (a, tx, tz, salta) => {
    p.set(a.x, a.y, a.z);
    const dx = tx - a.x, dz = tz - a.z, d = Math.hypot(dx, dz) || 1e-6, ux = dx / d, uz = dz / d;
    v.set(0, salta ? SALTO : -2, 0);
    let suelo = !salta, llega = false;
    const n = salta ? 30 : Math.ceil(d / (VEL * DT)) + 3;
    for (let s = 0; s < n; s++) {
      const falta = (tx - p.x) * ux + (tz - p.z) * uz, vel = Math.min(VEL, Math.max(0, falta) / DT);
      if (falta < 0.03) llega = true;
      v.x = ux * vel; v.z = uz * vel;
      if (suelo && v.y <= 0) v.y = -2; else v.y -= G * DT;
      suelo = col.moveCharacter(p, v, DT, { wasOnGround: suelo, substeps: 2 }).onGround;
      if (llega && suelo) break;
    }
    for (let s = 0; s < 150 && !suelo; s++) {
      v.x = v.z = 0; v.y = Math.max(-40, v.y - G * DT);
      suelo = col.moveCharacter(p, v, DT, { wasOnGround: false }).onGround;
      if (p.y < minY) return 'fuera';
    }
    if (Math.hypot(p.x - tx, p.z - tz) > PASO * 0.45) return null;
    return p;
  };
  const caidas = [], altas = []; let completo = true;
  if ([7, 8, 14, 15, 16].some(toca)) {
    const t0 = performance.now();
    for (const q of inicios) { p.copy(q); v.set(0, -2, 0); let s = false; for (let i = 0; i < 60 && !s; i++) s = col.moveCharacter(p, v, DT, { wasOnGround: s }).onGround; nuevo(p); }
    salida.inicios = nodos.length;
    for (let h = 0; h < sigue.length; h++) {
      if ((h & 63) === 0 && performance.now() - t0 > TOPE * 1000) { completo = false; break; }
      const n = sigue[h], a = nodos[n];
      for (const [di, dk] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
        const tx = (a.i + di) * PASO, tz = (a.k + dk) * PASO;
        const ya = busca(a.i + di, a.k + dk, a.y);
        // si desde ahí ya se vino andando y está casi a la misma cota, la vuelta también vale
        if (ya !== undefined && Math.abs(nodos[ya].y - a.y) < 0.3 && a.entra.includes(ya)) { a.sale.push(ya); nodos[ya].entra.push(n); a.anda.push(ya); continue; }
        let r = mueve(a, tx, tz, false);
        const andando = r !== null;
        if (r === null && ya === undefined) r = mueve(a, tx, tz, true);
        if (r === null) continue;
        if (r === 'fuera') { caidas.push([+tx.toFixed(1), +a.y.toFixed(1), +tz.toFixed(1)]); continue; }
        if (a.y - r.y > 3.5) altas.push([+tx.toFixed(1), +a.y.toFixed(1), +tz.toFixed(1), +(a.y - r.y).toFixed(1)]);
        const m = nuevo(r);
        if (m !== n) { a.sale.push(m); nodos[m].entra.push(n); if (andando && Math.abs(r.y - a.y) < 0.45) a.anda.push(m); }
      }
    }
    // desde dónde se puede volver a las salidas: lo demás son trampas
    const vuelve = new Uint8Array(nodos.length), pila = [];
    for (let i = 0; i < salida.inicios; i++) { vuelve[i] = 1; pila.push(i); }
    while (pila.length) for (const m of nodos[pila.pop()].entra) if (!vuelve[m]) { vuelve[m] = 1; pila.push(m); }
    // lo que se pisa andando, sin saltar ni dejarse caer: es lo que se les pide a los bots
    for (let i = 0; i < salida.inicios; i++) { nodos[i].pie = true; pila.push(i); }
    while (pila.length) for (const m of nodos[pila.pop()].anda) if (!nodos[m].pie) { nodos[m].pie = true; pila.push(m); }
    const trampas = []; const visto = new Uint8Array(nodos.length);
    if (completo) nodos.forEach((a, i) => {
      if (vuelve[i] || visto[i]) return;
      const g = [i]; visto[i] = 1;
      for (let q = 0; q < g.length; q++) for (const m of [...nodos[g[q]].sale, ...nodos[g[q]].entra]) if (!vuelve[m] && !visto[m]) { visto[m] = 1; g.push(m); }
      trampas.push({ en: [a.x, a.y, a.z].map((x) => +x.toFixed(1)), m2: +(g.length * PASO * PASO).toFixed(1) });
    });
    const fuera = W.dentro ? nodos.filter((a) => !W.dentro(a)).length : 0;
    salida.suelo = { m2: Math.round(nodos.length * PASO * PASO), nodos: nodos.length, completo, s: +((performance.now() - t0) / 1000).toFixed(1), caidas: caidas.slice(0, 20), nCaidas: caidas.length, altas: altas.slice(0, 12), nAltas: altas.length, trampas: trampas.sort((a, b) => b.m2 - a.m2).slice(0, 20), nTrampas: trampas.length, fuera };
  }

  marca('suelo');
  // ---- 8 y 10: la malla de navegación (ya podada a lo que se comunica con las salidas)
  if (toca(8) || toca(10)) {
    try {
      const { NavSystem } = await import('/src/ai/nav/NavSystem.js');
      const nav = new NavSystem({ world: W, collision: col });
      await nav.build();
      marca('navegación construida');
      const o = new V(), q = new V();
      if (toca(8) && nodos.length) {
        let si = 0; const no = [];
        for (const a of nodos.filter((a) => a.pie)) {
          q.set(a.x, a.y, a.z);
          const c = nav.closest(q, o, { x: 0.6, y: 1.0, z: 0.6 });
          if (c && Math.hypot(o.x - a.x, o.z - a.z) < 0.6 && Math.abs(o.y - a.y) < 1) si++;
          else no.push(a);
        }
        // dónde se juntan los que faltan: casillas de 4 m
        const cas = new Map();
        for (const a of no) { const k = `${Math.round(a.x / 4) * 4}, ${a.y.toFixed(0)}, ${Math.round(a.z / 4) * 4}`; cas.set(k, (cas.get(k) || 0) + PASO * PASO); }
        salida.nav = { parte: si / (si + no.length), m2: Math.round((si + no.length) * PASO * PASO), faltan: [...cas].sort((a, b) => b[1] - a[1]).slice(0, 10).map(([k, m]) => `(${k}) ${m.toFixed(0)} m²`), origen: nav.stats?.origen };
      }
      if (toca(10)) {
        const ds = []; let sin = 0;
        for (const a of S.A) for (const b of S.B) {
          const c = nav.path(a.position, b.position);
          if (!c || c.length < 2 || c.at(-1).distanceTo(b.position) > 3) { sin++; continue; } // si no llega, recast devuelve el trozo que puede
          let d = 0; for (let i = 1; i < c.length; i++) d += Math.hypot(c[i].x - c[i - 1].x, c[i].y - c[i - 1].y, c[i].z - c[i - 1].z);
          ds.push(d);
        }
        salida.caminos = { ds: ds.sort((x, y) => x - y), sin };
      }
      nav.dispose?.();
    } catch (e) { salida.navError = String(e.message || e); }
  }

  marca('navegación');
  // ---- 9
  if (toca(9)) {
    const ojo = (s, h) => new V(s.position.x, s.position.y + h, s.position.z), lista = Object.entries(S);
    let cerca = Infinity, vistos = 0; const pares = [];
    for (const [, l] of lista) for (let i = 0; i < l.length; i++) for (let k = 0; k < i; k++) cerca = Math.min(cerca, l[i].position.distanceTo(l[k].position));
    for (const [i, a] of S.A.entries()) for (const [k, b] of S.B.entries()) if ([[1.6, 1.6], [1.6, 1.0], [1.0, 1.6]].some(([x, y]) => col.lineOfSight(ojo(a, x), ojo(b, y)))) { vistos++; pares.push(`A${i}–B${k}`); }
    salida.salidas = { n: [S.A.length, S.B.length, S.FFA.length], cerca: +cerca.toFixed(2), vistos, pares: pares.slice(0, 12) };
  }

  // ---- 14: de ojo a ojo entre puntos del suelo cada 3 m
  if (toca(14) && nodos.length) {
    const cas = new Map();
    for (const a of nodos) { const k = `${Math.round(a.x / 3)},${Math.round(a.z / 3)},${Math.round(a.y / 3)}`; if (!cas.has(k)) cas.set(k, a); }
    const P = [...cas.values()], A = new V(), B = new V(), largas = []; let max = 0, rayos = 0;
    const t0 = performance.now(); let corta = false;
    for (let i = 0; i < P.length && !corta; i++) {
      if (performance.now() - t0 > 60000) corta = true;
      for (let k = 0; k < i; k++) {
        const d = Math.hypot(P[i].x - P[k].x, P[i].z - P[k].z);
        if (d <= 80) continue;
        rayos++;
        A.set(P[i].x, P[i].y + 1.6, P[i].z); B.set(P[k].x, P[k].y + 1.6, P[k].z);
        if (!col.lineOfSight(A, B)) continue;
        largas.push([P[i].x, P[i].z, P[k].x, P[k].z, d]); max = Math.max(max, d);
      }
    }
    // pares casi en la misma recta (7° y 6 m de desvío) son una sola línea de tiro
    const grupos = [];
    for (const l of largas.sort((a, b) => b[4] - a[4])) {
      let th = Math.atan2(l[3] - l[1], l[2] - l[0]); if (th < 0) th += Math.PI;
      const mx = (l[0] + l[2]) / 2, mz = (l[1] + l[3]) / 2;
      const g = grupos.find((g) => { let dt = Math.abs(g.th - th); dt = Math.min(dt, Math.PI - dt); return dt < 0.122 && Math.abs((mx - g.mx) * -Math.sin(g.th) + (mz - g.mz) * Math.cos(g.th)) < 6; });
      if (g) g.n++; else grupos.push({ th, mx, mz, n: 1, d: l[4], de: [l[0], l[1]], a: [l[2], l[3]] });
    }
    const buenas = grupos.filter((g) => g.n >= 3);
    salida.lineas = { puntos: P.length, rayos, pares: largas.length, n: buenas.length, max: +max.toFixed(0), corta, lista: buenas.sort((a, b) => b.d - a.d).slice(0, 8).map((g) => ({ m: +g.d.toFixed(0), de: g.de.map((x) => +x.toFixed(0)), a: g.a.map((x) => +x.toFixed(0)), pares: g.n })) };
  }

  marca('líneas de tiro');
  // ---- 15 y 16: densidad de textura y de lightmap en lo que se tiene al lado
  if (toca(15) || toca(16)) {
    const cerca = new Set();
    for (const a of nodos) for (let i = -2; i <= 2; i++) for (let k = -2; k <= 2; k++) for (let y = 0; y < 4; y++) cerca.add(`${Math.floor(a.x) + i},${Math.floor(a.y) + y},${Math.floor(a.z) + k}`);
    // el lado del archivo, no el de la textura cargada: TextureCompressor quita los niveles grandes que no aportan detalle
    const lados = {};
    if (toca(15)) await Promise.all([...new Set(deNivel.map((m) => m.userData.mat))].map(async (m) => {
      const f = L?.defs[m]?.files?.albedo; if (!f) return;
      const url = [...performance.getEntriesByType('resource')].map((e) => e.name).find((u) => u.includes(`/${m}/${f}`)) || `${W.minimap.image.replace(/maps\/[^/]*$/, '')}textures/${m}/${f}`;
      const im = await fetch(url).then((x) => x.blob()).then((b) => createImageBitmap(b)).catch(() => null);
      if (im) { lados[m] = im.width; im.close(); }
    }));
    const tab = {}, lum = {};
    const a = new V(), b = new V(), c = new V(), e1 = new V(), e2 = new V();
    const mide = (mesh, matriz, uvN, lado, escala, filtra, pon) => {
      const g = mesh.geometry, pos = g.attributes.position, uv = g.attributes[uvN], ix = g.index;
      if (!uv || !lado) return;
      const n = ix ? ix.count : pos.count, salto = Math.max(1, Math.floor(n / 3 / 60000)) * 3;
      for (let t = 0; t < n; t += salto) {
        const [i, j, k] = [0, 1, 2].map((q) => (ix ? ix.getX(t + q) : t + q));
        a.fromBufferAttribute(pos, i).applyMatrix4(matriz); b.fromBufferAttribute(pos, j).applyMatrix4(matriz); c.fromBufferAttribute(pos, k).applyMatrix4(matriz);
        if (filtra && !cerca.has(`${Math.floor((a.x + b.x + c.x) / 3)},${Math.floor((a.y + b.y + c.y) / 3)},${Math.floor((a.z + b.z + c.z) / 3)}`)) continue;
        const area = e1.subVectors(b, a).cross(e2.subVectors(c, a)).length();
        if (area < 1e-6) continue;
        const du1 = uv.getX(j) - uv.getX(i), dv1 = uv.getY(j) - uv.getY(i), du2 = uv.getX(k) - uv.getX(i), dv2 = uv.getY(k) - uv.getY(i);
        pon(Math.sqrt(Math.abs(du1 * dv2 - dv1 * du2) / area) * lado * escala, area / 2 * salto / 3, a);
      }
    };
    const apunta = (T, n) => (T[n] ??= []);
    for (const m of deNivel) {
      const mat = m.userData.mat, def = L?.defs[mat];
      if (m.userData.backdrop) continue;
      if (toca(15) && def?.maps?.includes('albedo')) { const l = apunta(tab, mat); mide(m, m.matrixWorld, 'uv', lados[mat] || def.res, 1 / (def.tile || 1), true, (d, s, q) => l.push([d, s, `${Math.round(q.x / 3) * 3}, ${Math.round(q.y)}, ${Math.round(q.z / 3) * 3}`])); }
      if (toca(16) && m.userData.mode === 'lm') { const lm = m.material.userData.lightMap?.image?.width; const l = apunta(lum, mat); mide(m, m.matrixWorld, 'uv1', lm, 1, true, (d, s, q) => l.push([d, s, `${Math.round(q.x / 3) * 3}, ${Math.round(q.y)}, ${Math.round(q.z / 3) * 3}`])); }
    }
    if (toca(15)) root.traverse((o) => { // piezas del kit: la primera instancia vale para todas
      if (!o.isMesh || deNivel.includes(o) || !o.material?.map || /_lod[1-9]|lejos|impostor/i.test(o.name)) return;
      const M = o.matrixWorld.clone(); if (o.isInstancedMesh && o.count) { o.getMatrixAt(0, M); M.premultiply(o.matrixWorld); }
      const l = apunta(tab, 'kit ' + (o.name || o.parent?.name || o.material.name)); mide(o, M, 'uv', o.material.map.image?.width, 1, false, (d, s, q) => l.push([d, s, `${Math.round(q.x / 3) * 3}, ${Math.round(q.y)}, ${Math.round(q.z / 3) * 3}`]));
    });
    const resume = (T, minimo) => Object.fromEntries(Object.entries(T).filter(([, l]) => l.length).map(([n, l]) => {
      l.sort((x, y) => x[0] - y[0]);
      const tot = l.reduce((s, x) => s + x[1], 0); let ac = 0, p5 = 0, p50 = 0, bajo = 0; const cas = {};
      for (const [d, s, q] of l) { ac += s; if (!p5 && ac >= tot * 0.05) p5 = d; if (!p50 && ac >= tot * 0.5) p50 = d; if (d < minimo * 0.98) { bajo += s; cas[q] = (cas[q] || 0) + s; } }
      return [n, { m2: +tot.toFixed(1), p5: Math.round(p5), p50: Math.round(p50), bajo: +(bajo / tot).toFixed(3), donde: Object.entries(cas).sort((x, y) => y[1] - x[1])[0]?.[0] }];
    }));
    salida.texeles = resume(tab, 512); salida.lightmap = resume(lum, 10);
  }
  marca('texeles');
  salida.abiertos = (() => { // diez sitios separados y la dirección en la que más se ve, para la prueba de rendimiento
    const P = nodos.filter((_, i) => i % 7 === 0), out = [], d = new V(), o = new V();
    const mira = (a) => { let m = [0, 0]; for (let k = 0; k < 24; k++) { const y = (k / 24) * Math.PI * 2; d.set(-Math.sin(y), 0, -Math.cos(y)); o.set(a.x, a.y + 1.65, a.z); const h = col.raycast(o, d, 200)?.distance ?? 200; if (h > m[0]) m = [h, y]; } return m; };
    const c = P.filter((_, i) => i % Math.max(1, Math.floor(P.length / 400)) === 0).map((a) => [a, ...mira(a)]).sort((x, y) => y[1] - x[1]);
    for (let sep = 25; out.length < 10 && sep > 1; sep *= 0.7) for (const [a, h, y] of c) if (out.length < 10 && out.every((q) => Math.hypot(q.ojo[0] - a.x, q.ojo[2] - a.z) > sep)) out.push({ n: `v${out.length}`, ojo: [+a.x.toFixed(2), +(a.y + 1.65).toFixed(2), +a.z.toFixed(2)], yaw: +y.toFixed(3), pitch: -0.04, fov: 80, lejos: Math.round(h) });
    return out;
  })();
  return salida;
};

let vistas = op('vistas') ? JSON.parse(fs.readFileSync(op('vistas'), 'utf8')) : null;
const previo = path.join(process.env.TMPDIR || '/tmp', `acepta_${mapa}_vistas.json`);
if (parte !== 'partida') {
  const { page, errores, pedidos, cierra } = await abre('&nobots=1');
  try {
    if (toca(1)) {
      // lo propio del mapa: maps/, su cielo, texturas de materiales, piezas e impostores; fuera, soldados, armas, sonido e interfaz
      const porTipo = {}; let mb = 0;
      for (const [u, b] of pedidos) { const m = /\/assets\/env\/(\w+)\//.exec(u); if (m) { porTipo[m[1]] = (porTipo[m[1]] || 0) + b / 1048576; mb += b / 1048576; } }
      const todo = [...pedidos.values()].reduce((a, b) => a + b, 0) / 1048576;
      pon(1, 'descarga del mapa', mb <= C.mb, `${mb.toFixed(1)} MB (tope ${C.mb}) · ${Object.entries(porTipo).sort((a, b) => b[1] - a[1]).map(([k, v]) => `${k} ${v.toFixed(1)}`).join(' · ')} · con lo común, ${todo.toFixed(0)} MB`, { mb, porTipo });
    }
    const d = await page.evaluate(enPagina, { TOPE, PASO, pruebas: solo && [...solo] });
    if (toca(2)) pon(2, 'triángulos y mallas', d.geo.nivel <= C.triangulos && d.geo.enArchivo <= C.mallas, `nivel ${d.geo.nivel.toLocaleString('es')} triángulos en ${d.geo.enArchivo} mallas, que el juego parte en ${d.geo.nNivel} (topes ${C.triangulos.toLocaleString('es')} y ${C.mallas}) · con piezas: ${d.geo.unicos.toLocaleString('es')} únicos en ${d.geo.mallas} mallas, ${d.geo.dibujados.toLocaleString('es')} contando todas las instancias`, d.geo);
    if (toca(3)) {
      const mal = d.prog.filter((p) => p.sin > (/^mp_/.test(p.n) ? C.texturasNuevas : C.texturas)), malB = d.prog.filter((p) => p.b > C.bufers);
      const nuevo = d.prog.find((p) => /^mp_/.test(p.n));
      pon(3, 'texturas y uniformes por sombreador', !mal.length && !malB.length, `peor ${d.prog[0].n} ${d.prog[0].sin} sin sondas (${d.prog[0].t} con ellas), tope ${C.texturas}${nuevo ? ` · peor de costa ${nuevo.n} ${nuevo.sin} (${nuevo.t}), tope ${C.texturasNuevas}` : ''} · uniformes ${Math.max(...d.prog.map((p) => p.b))} de ${C.bufers}${mal.length ? ' · se pasan: ' + mal.slice(0, 8).map((p) => `${p.n} ${p.sin}`).join(', ') : ''}`, { mal, malB });
    }
    if (toca(5)) pon(5, 'memoria de la gráfica', null, `${d.geo.stats.texturesMB} MB de texturas, ${d.geo.stats.textures} texturas, ${d.geo.stats.geometries} geometrías (las fugas al cambiar de mapa: tools/test/leaks.mjs --que mapas)`);
    if (toca(7)) {
      const s = d.suelo;
      pon(7, `recorrido del suelo cada ${PASO} m`, s.completo ? !s.nCaidas && !s.nTrampas : s.nCaidas ? false : undefined, `${s.m2.toLocaleString('es')} m² andados en ${s.s} s${s.completo ? '' : ' (NO llegó a todo: sube --tope)'} · ${s.nCaidas} caídas al vacío · ${s.nTrampas} sitios sin salida · ${s.nAltas} bordes de más de 3,5 m · ${s.fuera} puntos fuera del límite`
        + (s.nCaidas ? `\n     caídas en ${s.caidas.slice(0, 6).map((x) => `(${x})`).join(' ')}` : '') + (s.nTrampas ? `\n     sin salida: ${s.trampas.slice(0, 8).map((x) => `(${x.en}) ${x.m2} m²`).join(' · ')}` : ''), s);
    }
    if (toca(8)) d.nav ? pon(8, 'suelo al alcance de los bots', d.nav.parte >= C.alcanzable, `${(d.nav.parte * 100).toFixed(1)} % de los ${d.nav.m2.toLocaleString('es')} m² que se pisan andando (mínimo ${C.alcanzable * 100} %), malla ${d.nav.origen}${d.nav.parte < C.alcanzable ? '\n     faltan ' + d.nav.faltan.join(' · ') : ''}`, d.nav) : pon(8, 'suelo al alcance de los bots', undefined, d.navError || 'sin recorrido');
    if (toca(9)) {
      const s = d.salidas, ok = s.n.every((x, i) => x >= C.salidas[i]) && !s.vistos && s.cerca >= C.separacion;
      pon(9, 'salidas', corte ? null : ok, `${s.n.join(' / ')} · la más junta a ${s.cerca} m · ${s.vistos} pares enemigos a la vista${s.vistos ? ': ' + s.pares.join(' ') : ''}`, s);
    }
    if (toca(10)) {
      const c = d.caminos;
      if (!c?.ds.length) pon(10, 'camino entre bases', corte ? null : false, d.navError || 'no hay camino entre las bases');
      else pon(10, 'camino entre bases', corte ? null : !c.sin && med(c.ds) <= C.camino && c.ds[0] >= C.caminoMin, `mediana ${med(c.ds).toFixed(0)} m (tope ${C.camino}), mínimo ${c.ds[0].toFixed(0)} m (al menos ${C.caminoMin}), máximo ${c.ds.at(-1).toFixed(0)} m, ${c.sin} parejas sin camino`);
    }
    if (toca(14) && d.lineas) {
      const l = d.lineas;
      pon(14, 'líneas de tiro de más de 80 m', corte ? null : l.corta ? undefined : l.n <= C.lineas && l.max <= C.lineaMax, `${l.n} (tope ${C.lineas}), la más larga ${l.max} m (tope ${C.lineaMax}) · ${l.pares} pares de ${l.puntos} puntos${l.corta ? ' · a medias' : ''}${l.n ? '\n     ' + l.lista.map((g) => `${g.m} m de (${g.de}) a (${g.a})`).join(' · ') : ''}`, l);
    }
    const tabla = (T, tope, u) => {
      const f = Object.entries(T), tot = f.reduce((s, [, x]) => s + x.m2, 0), bajo = f.reduce((s, [, x]) => s + x.m2 * x.bajo, 0);
      const peor = f.filter(([, x]) => x.bajo > 0.02).sort((a, b) => b[1].m2 * b[1].bajo - a[1].m2 * a[1].bajo).slice(0, 10);
      return { parte: bajo / (tot || 1), txt: `${(100 - 100 * bajo / (tot || 1)).toFixed(1)} % de la superficie cercana llega a ${tope} ${u}${peor.length ? '\n     por debajo: ' + peor.map(([n, x]) => `${n} ${x.p50} (${(x.bajo * x.m2).toFixed(0)} m²${x.donde && !n.startsWith('kit ') ? `, sobre todo en ${x.donde}` : ''})`).join(' · ') : ''}` };
    };
    if (toca(15) && d.texeles) {
      const kit = {}, niv = {}; for (const [n, x] of Object.entries(d.texeles)) (n.startsWith('kit ') ? kit : niv)[n] = x;
      const t = tabla(niv, C.texeles, 'píxeles/m'), k = tabla(kit, C.texeles, 'píxeles/m');
      pon(15, 'detalle de textura del nivel', t.parte <= 0.02, t.txt, d.texeles);
      if (Object.keys(kit).length) pon(15, 'detalle de textura de las piezas (ya sin los niveles que TextureCompressor descarta por no aportar)', null, k.txt);
    }
    if (toca(16) && d.lightmap) {
      const t = tabla(d.lightmap, C.lightmap, 'texeles/m');
      Object.keys(d.lightmap).length ? pon(16, 'lightmap', t.parte <= 0.02, t.txt, d.lightmap) : pon(16, 'lightmap', undefined, 'el mapa no trae lightmap');
    }
    if (toca(6)) pon(6, 'errores al cargar', !errores.length, errores.length ? errores.slice(0, 5).join('\n     ') : 'ninguno');
    if (d.abiertos.length) { fs.writeFileSync(previo, JSON.stringify(d.abiertos)); res.vistas = d.abiertos; }
  } finally { await cierra(); }
}

// ------------------------------------------------------------------------------------------------------------------- con bots
if (parte !== 'estatica' && (toca(4) || toca(6))) {
  vistas ??= res.vistas || (fs.existsSync(previo) ? JSON.parse(fs.readFileSync(previo, 'utf8')) : null);
  const { page, errores, cierra } = await abre('', true);
  try {
    if (toca(4)) {
      if (!vistas) pon(4, 'tiempo de fotograma', undefined, 'faltan vistas: pasa antes la parte estática o usa --vistas');
      else {
        const filas = [];
        for (const v of vistas) {
          await page.evaluate((v) => {
            const e = window.__BDB_ENGINE, p = window.__BDB_WEAPONS.player;
            p.__update ??= p.update; e.baseFov = v.fov ?? 80;
            p.update = () => { p.health = 100; p.position.set(v.ojo[0], v.ojo[1] - 1.65, v.ojo[2]); e.camera.position.set(...v.ojo); e.camera.rotation.set(v.pitch ?? 0, v.yaw, 0, 'YXZ'); e.camera.updateMatrixWorld(true); e.setWorldFov(e.baseFov); };
          }, v);
          await new Promise((r) => setTimeout(r, 1500));
          const t = await page.evaluate(() => new Promise((res) => {
            const t = []; let u = performance.now();
            const f = (n) => { t.push(n - u); u = n; if (t.length < 420) requestAnimationFrame(f); else res(t.slice(5)); };
            requestAnimationFrame(f);
          }));
          filas.push({ n: v.n, med: med(t), p95: med(t, 0.95) });
        }
        const peor = Math.max(...filas.map((f) => f.med)), p95 = Math.max(...filas.map((f) => f.p95));
        const bots = await page.evaluate(() => window.__BDB_AI?.bots?.length ?? 0);
        pon(4, 'tiempo de fotograma a 1080p', peor <= C.mediana && p95 <= C.p95, `peor mediana ${peor.toFixed(1)} ms (tope ${C.mediana}), peor percentil 95 ${p95.toFixed(1)} ms (tope ${C.p95}), ${bots} bots · ${filas.map((f) => `${f.n} ${f.med.toFixed(1)}/${f.p95.toFixed(1)}`).join(' ')}`, filas);
      }
    }
    if (toca(6)) {
      await page.evaluate(() => { const p = window.__BDB_WEAPONS.player; if (p.__update) { p.update = p.__update; delete p.__update; } });
      await new Promise((r) => setTimeout(r, MINUTOS * 60000));
      pon(6, `errores en ${MINUTOS} min de partida`, !errores.length, errores.length ? [...new Set(errores)].slice(0, 6).join('\n     ') : 'ninguno');
    }
  } finally { await cierra(); }
}
if (!solo && parte !== 'partida') console.log('Sin automatizar aquí: 11, 12 y 13 (tools/test/balance.mjs y mirar trayectos), 17 a 26.');
if (op('salida')) fs.writeFileSync(op('salida'), JSON.stringify({ mapa, fecha: new Date().toISOString(), cifras: C, pruebas: res, vistas: res.vistas }, null, 1));
const f = res.filter((r) => r.estado === 'FALLA').length;
console.log(`${mapa}: ${res.filter((r) => r.estado === 'BIEN').length} bien, ${f} fallan, ${res.filter((r) => r.estado === 'SIN PROBAR').length} sin probar`);
process.exit(f ? 1 : 0);
