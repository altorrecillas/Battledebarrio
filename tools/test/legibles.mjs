// ¿Se distingue un soldado del fondo? (docs/maps/miami_platja/PLAN.md §7, prueba 17) Y los dos bandos, ¿se distinguen entre sí?
//
//   node tools/test/legibles.mjs [--mapa mp_plaza] [--n 250] [--semilla 1] [--lejos 40] [--calidad high] [--webgpu] [--extra "&…"]
//        [--mins 1.3] [--pct 95] [--out carpeta]
//
// Pone la cámara a la altura de los ojos en sitios al azar de la malla de navegación y un soldado de pie a `lejos` metros (±12 %), a la vista, y
// compara en la imagen final (1080p) la luminancia media del soldado con la de un cerco de fondo a su alrededor: (mayor + 0,005) / (menor + 0,005),
// donde 0,005 es lo que ya refleja de la habitación una pantalla apagada. Con el mismo sitio y la misma pose mide a los dos bandos y da la
// diferencia de color entre ellos (ΔE76 de CIELAB). Sale con código 1 si menos del `pct` % llega a `mins`.
// En --out deja legibles.json y una lámina con los peores.
import puppeteer from 'puppeteer-core';
import fs from 'node:fs';
import path from 'node:path';
import { servir } from './servidor.mjs';

const a = process.argv.slice(2), o = {};
for (let i = 0; i < a.length; i++) if (a[i] === '--webgpu') o.webgpu = true; else if (a[i].startsWith('--')) o[a[i].slice(2)] = a[++i];
const ajustes = o.ajustes ? JSON.parse(o.ajustes) : []; // [{"contraluz":0.5,"minimo":0.05,"A":[1,1,1],"B":[1,1,1]}, …]: compara varios en los mismos sitios
const mapa = o.mapa || 'mp_plaza', N = +(o.n || 250), out = path.resolve(o.out || '/tmp/bdb-legibles'), t0 = Date.now();
fs.mkdirSync(out, { recursive: true });
const srv = await servir(null, `/?dev=1&dynres=0&limite=0&map=${mapa}&quality=${o.calidad || 'high'}${o.webgpu ? '' : '&webgl'}${o.extra || ''}`);
const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium', headless: 'new', protocolTimeout: 600000, defaultViewport: { width: 1920, height: 1080, deviceScaleFactor: 1 },
  args: ['--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--window-size=1920,1080', ...(o.webgpu ? ['--enable-unsafe-webgpu'] : [])],
});
const page = await browser.newPage();
page.on('pageerror', (e) => console.log('[error]', e.message.slice(0, 300)));
await page.goto(srv.url, { waitUntil: 'domcontentloaded' });
await page.waitForFunction('window.__BDB_READY === true', { timeout: 240000, polling: 200 });
const r = await page.evaluate(async (N, semilla, lejos, ajustes) => {
  const e = window.__BDB_ENGINE, S = window.__BDB.session, B = S.bots, nav = B.nav, p = window.__BDB_WEAPONS.player, V = p.position.constructor;
  const { figura } = await import('/src/render/LightGrid.js'), { Follaje } = await import('/src/ui/hud/Follaje.js');
  const planta = new Follaje(e.world), telas = e.world.telas, ve = (a, b) => col.lineOfSight(a, b) && (!telas || telas.lineOfSight(a, b)) && planta.espesor(a, b, 0.05) < 0.05;
  let s = semilla * 7919; const az = () => { s = (s * 16807) % 2147483647; return (s & 0xfffffff) / 0x10000000; };
  const bots = ['A', 'B'].map((k) => B.bots.find((b) => b.team === k));
  for (const b of B.bots) { b.brain.perceive = b.brain.think = b.brain.act = b.updateMotion = () => {}; b.takeDamage = () => {}; b.onGround = true; b.crouched = false; }
  e.stop(); e.vmScene.visible = false; document.querySelectorAll('.bdb-ui,.bdb-hud').forEach((q) => { q.style.visibility = 'hidden'; });
  const ojo = new V(), mira = new V();
  p.update = () => { p.position.copy(ojo); p.position.y -= 1.65; p.health = 100; e.camera.position.copy(ojo); e.camera.lookAt(mira); e.camera.updateMatrixWorld(true); e.setWorldFov(80); };
  const ae = e.pipeline.autoExposure; ae.speedUp = ae.speedDown = 40;
  let t = performance.now(); const ch = new MessageChannel(); let sigue; ch.port1.onmessage = () => sigue();
  const suelta = () => new Promise((q) => { sigue = q; ch.port2.postMessage(0); });
  const pinta = async (n) => { for (let i = 0; i < n; i++) { t += 33; e._loop(t); await suelta(); } };
  const L = 220, c2 = new OffscreenCanvas(L, L), g = c2.getContext('2d', { willReadFrequently: true });
  const foto = async () => { t += 33; e._loop(t); const c = e.renderer.domElement; g.drawImage(c, (c.width - L) / 2, (c.height - L) / 2, L, L, 0, 0, L, L); await suelta(); return g.getImageData(0, 0, L, L).data; };
  const lin = Float32Array.from({ length: 256 }, (_, v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; });
  const Y = (d, i) => 0.2126 * lin[d[i]] + 0.7152 * lin[d[i + 1]] + 0.0722 * lin[d[i + 2]];
  const lab = (q) => { const [R, G, Bl] = q, x = (0.4124 * R + 0.3576 * G + 0.1805 * Bl) / 0.9505, y = 0.2126 * R + 0.7152 * G + 0.0722 * Bl, z = (0.0193 * R + 0.1192 * G + 0.9505 * Bl) / 1.089, f = (v) => (v > 0.008856 ? Math.cbrt(v) : 7.787 * v + 16 / 116); return [116 * f(y) - 16, 500 * (f(x) - f(y)), 200 * (f(y) - f(z))]; };
  const lejosDe = new V(0, -500, 0), pon = (b, q, yaw) => { b.position.copy(q); b.yaw = b.aimYaw = yaw; b.aimPitch = 0; b.velocity.set(0, 0, 0); };
  for (const b of B.bots) pon(b, lejosDe, 0);
  const col = e.collision, casos = [], q = new V(), w = new V(), pecho = new V(), pies = new V(), cara = new V();
  const cerco = (M) => { const R = 7, C = []; for (let y = 0; y < L; y++) for (let x = 0; x < L; x++) { if (M[y * L + x]) continue; let cerca = 0, junto = 0; for (let dy = -R; dy <= R && !junto; dy++) for (let dx = -R; dx <= R; dx++) { const X = x + dx, Z = y + dy; if (X >= 0 && Z >= 0 && X < L && Z < L && M[Z * L + X]) { if (Math.abs(dx) < 2 && Math.abs(dy) < 2) { junto = 1; break; } cerca = 1; } } if (cerca && !junto) C.push(y * L + x); } return C; };
  const aplica = (q) => { for (const [k, v] of Object.entries(q)) if (k === 'A' || k === 'B') figura.traje?.[k].value.setRGB(...v); else figura[k].value = v * (k === 'minimo' ? 2 ** 0.68 : 1); };
  let vueltas = 0; const ini = performance.now();
  while (casos.length < N && vueltas++ < 60000 && performance.now() - ini < 225000) {
    if (!nav.randomPoint(q)) continue;
    const an = az() * 6.283, d = lejos * (0.88 + 0.24 * az());
    w.set(q.x + Math.cos(an) * d, q.y, q.z + Math.sin(an) * d);
    const z = nav.closest(w, new V(), { x: 2, y: 6, z: 2 }); if (!z) continue;
    ojo.copy(q); ojo.y += 1.65; pecho.copy(z); pecho.y += 1.3; pies.copy(z); pies.y += 0.45;
    cara.copy(z); cara.y += 1.7; if (!ve(ojo, pecho) || !ve(ojo, pies) || !ve(ojo, cara)) continue;
    mira.copy(z); mira.y += 1.0; const yaw = az() * 6.283, luz = [], caso = { ojo: ojo.toArray().map((v) => +v.toFixed(2)), a: z.toArray().map((v) => +v.toFixed(2)), d: +ojo.distanceTo(z).toFixed(1), k: [], altura: [], lab: [], zona: S.world?.rooms?.find?.((h) => h.box.containsPoint(mira))?.id ?? e.world.rooms.find((h) => h.box.containsPoint(mira))?.id ?? '' };
    for (const b of bots) pon(b, lejosDe, yaw);
    caso.zona ||= '';
    const tomas = [];
    for (let k = 0; k < Math.max(1, ajustes.length); k++) {
      if (ajustes[k]) aplica(ajustes[k]);
      pon(bots[1], lejosDe, yaw); pon(bots[0], z, yaw); await pinta(k || casos.length ? 16 : 60); // el suavizado temporal tarda en olvidar el fondo
      const vA = await foto(); if (!k) caso.ae = +e.pipeline.u.autoExposure.value.toFixed(3);
      pon(bots[0], lejosDe, yaw); pon(bots[1], z, yaw); await pinta(16);
      tomas.push([vA, await foto()]);
    }
    const m0 = figura.minimo.value;
    // silueta: el soldado solo, con el mapa apagado y una luz grande
    e.world.root.visible = false; figura.minimo.value = 2; await pinta(4); const mB = await foto(); pon(bots[1], lejosDe, yaw); await pinta(4); const f = await foto(); pon(bots[0], z, yaw); await pinta(4); const mA = await foto(); figura.minimo.value = m0; e.world.root.visible = true;
    const mascara = (m) => { const M = new Uint8Array(L * L); let n = 0, y0 = L, y1 = 0; for (let i = 0; i < L * L; i++) { const j = i * 4; if (Math.abs(m[j] - f[j]) + Math.abs(m[j + 1] - f[j + 1]) + Math.abs(m[j + 2] - f[j + 2]) > 60) { M[i] = 1; n++; const y = (i / L) | 0; y0 = Math.min(y0, y); y1 = Math.max(y1, y); } } return { M, n, alto: y1 - y0 + 1, cerco: cerco(M) }; };
    const ms = [mascara(mA), mascara(mB)]; if (ms[0].n < 60 || ms[1].n < 60) continue;
    caso.altura = ms.map((v) => v.alto); caso.v = [];
    for (const t of tomas) {
      const r = { k: [], luz: [], lab: [], dF: [] };
      t.forEach((v, b) => {
        const { M, n, cerco: C } = ms[b]; let R = 0, Gn = 0, Bl = 0, ys = 0, yb = 0; const bg = [0, 0, 0];
        for (let i = 0; i < L * L; i++) if (M[i]) { const j = i * 4; R += lin[v[j]]; Gn += lin[v[j + 1]]; Bl += lin[v[j + 2]]; ys += Y(v, j); }
        for (const i of C) { yb += Y(v, i * 4); for (let q = 0; q < 3; q++) bg[q] += lin[v[i * 4 + q]] / C.length; }
        ys /= n; yb /= C.length; r.k.push(+((Math.max(ys, yb) + 0.005) / (Math.min(ys, yb) + 0.005)).toFixed(3)); r.lab.push(lab([R / n, Gn / n, Bl / n])); r.dF.push(+Math.hypot(...lab(bg).map((v, i) => v - r.lab[b][i])).toFixed(1)); r.luz.push([+ys.toFixed(4), +yb.toFixed(4)]);
      });
      r.dE = +Math.hypot(...r.lab[0].map((v, i) => v - r.lab[1][i])).toFixed(1); delete r.lab; caso.v.push(r);
    }
    Object.assign(caso, caso.v[0]);
    const guarda = (im) => { g.putImageData(new ImageData(im, L, L), 0, 0); const h = new OffscreenCanvas(110, 110); h.getContext('2d').drawImage(c2, 55, 55, 110, 110, 0, 0, 110, 110); return h; };
    if (tomas.length > 1 ? casos.length < 40 : Math.min(...caso.k) < 1.45 || casos.length % 25 === 0) caso.im = (tomas.length > 1 ? tomas.flat() : tomas[0]).map(guarda);
    casos.push(caso);
  }
  const con = casos.filter((c) => c.im), peores = ajustes.length > 1 ? con : con.sort((x, y) => Math.min(...x.k) - Math.min(...y.k)).slice(0, 40), F = Math.max(1, ajustes.length), W = 340 * F, col8 = F > 1 ? 1 + (F < 4) : 8;
  const lam = new OffscreenCanvas(col8 * W, Math.ceil(peores.length / col8) * 190), G = lam.getContext('2d');
  G.fillStyle = '#333'; G.fillRect(0, 0, lam.width, lam.height); G.imageSmoothingEnabled = false; G.font = '14px sans-serif'; G.fillStyle = '#fff';
  peores.forEach((c, i) => { const x = (i % col8) * W, y = ((i / col8) | 0) * 190; c.im.forEach((h, k) => G.drawImage(h, 0, 0, 110, 110, x + k * 168 + (k >> 1) * 4, y, 165, 165)); G.fillText(`${c.v.map((r) => r.k.join(' / ')).join('   ·   ')} · ${c.zona} · ${c.a.join(',')}`, x + 3, y + 182); });
  const bl = await lam.convertToBlob({ type: 'image/png' }), bytes = new Uint8Array(await bl.arrayBuffer()); let str = ''; for (let i = 0; i < bytes.length; i += 32768) str += String.fromCharCode(...bytes.subarray(i, i + 32768));
  for (const c of casos) delete c.im;
  return { casos, lamina: btoa(str), motor: e.backendName, seg: (performance.now() - ini) / 1000 };
}, N, +(o.semilla || 1), +(o.lejos || 40), ajustes);
await browser.close(); await srv.cerrar();
fs.writeFileSync(path.join(out, 'legibles.json'), JSON.stringify(r.casos)); fs.writeFileSync(path.join(out, 'peores.png'), Buffer.from(r.lamina, 'base64'));
const mins = +(o.mins || 1.3), pct = +(o.pct || 95), q = (l, x) => { const s = [...l].sort((u, v) => u - v); return s[Math.min(s.length - 1, Math.floor(x * s.length))]; }, N1 = r.casos.length;
console.log(`${mapa} · ${r.motor} · ${o.calidad || 'high'} · ${N1} sitios a ${o.lejos || 40} m, dos bandos (${r.seg.toFixed(0)} s, ${((Date.now() - t0) / 1000).toFixed(0)} en total)`);
let bien = 0;
for (let i = 0; i < Math.max(1, ajustes.length); i++) {
  const V = r.casos.map((c) => c.v[i]), C = V.flatMap((v) => v.k), dE = V.map((v) => v.dE), pasa = (100 * C.filter((v) => v >= mins).length) / C.length, de = (b) => ((100 * V.filter((v) => v.k[b] >= mins).length) / N1).toFixed(1);
  if (!i) bien = pasa;
  if (ajustes[i]) console.log(JSON.stringify(ajustes[i]));
  console.log(`  contraste con el fondo: p5 ${q(C, 0.05)} · p25 ${q(C, 0.25)} · mediana ${q(C, 0.5)} · ≥ ${mins} en el ${pasa.toFixed(1)} % (bando A ${de(0)}, B ${de(1)}) · con su color: ΔE con el fondo p5 ${q(V.flatMap((v) => v.dF), 0.05)} p25 ${q(V.flatMap((v) => v.dF), 0.25)}, no se ve (<${mins} y ΔE<8) ${((100 * V.flatMap((v) => v.k.map((k, b) => k < mins && v.dF[b] < 8)).filter(Boolean).length) / C.length).toFixed(1)} % · luz del soldado A ${q(V.map((v) => v.luz[0][0]), 0.5)} B ${q(V.map((v) => v.luz[1][0]), 0.5)} · entre bandos, ΔE: p5 ${q(dE, 0.05)} p25 ${q(dE, 0.25)} mediana ${q(dE, 0.5)}`);
}
const z = {}; for (const c of r.casos) { const k = c.zona || '(sin zona)'; (z[k] ??= [0, 0]); z[k][0] += 2; z[k][1] += c.k.filter((v) => v < mins).length; }
console.log('  no llegan, por zonas:', Object.entries(z).filter((v) => v[1][1]).sort((x, y) => y[1][1] - x[1][1]).map(([k, v]) => `${k} ${v[1]}/${v[0]}`).join(' · '));
process.exit(bien >= pct ? 0 : 1);
