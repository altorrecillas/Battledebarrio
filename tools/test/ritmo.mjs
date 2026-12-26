// Ritmo de imágenes automático, sin navegador: partidas de mentira (procesador, gráfica con su cola y pantalla) sobre el Gobernador de verdad.
//   node tools/test/ritmo.mjs [--detalle] [--src src]
import path from 'node:path'; import { fileURLToPath, pathToFileURL } from 'node:url';
const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i < 0 ? d : process.argv[i + 1]; }, detalle = process.argv.includes('--detalle');
const SRC = path.resolve(arg('src', path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'src')));
const trae = (f) => import(pathToFileURL(path.join(SRC, f)));
let ahora = 0;
Object.defineProperty(globalThis, 'performance', { configurable: true, writable: true, value: { now: () => ahora } });
globalThis.document ??= { hidden: false, addEventListener() {}, removeEventListener() {} };
const { Gobernador } = await trae('core/Gobernador.js'), { Cadencia, deSalida } = await trae('core/Cadencia.js'), { CARGA, pon } = await trae('core/Carga.js');
let bien = 0, mal = 0;
const es = (que, sale, espera) => { const ok = JSON.stringify(sale) === JSON.stringify(espera); if (ok) bien++; else { mal++; console.log(`  MAL  ${que}: sale ${JSON.stringify(sale)}, se esperaba ${JSON.stringify(espera)}`); } return ok; };
const parte = (t) => console.log(`\n== ${t}`), cierra = (() => { let b = 0, m = 0; return () => { console.log(`   ${bien - b} bien, ${mal - m} mal`); b = bien; m = mal; }; })(), info = console.info;

/**
 * Una partida. js y grafica: ms a carga completa y escala 1, número o función del segundo · cronometro: el navegador dice lo que trabaja la gráfica
 * floja: con un límite puesto la gráfica baja de velocidad y tarda más (lo que hacen las de verdad) · hz: número o función · limite, calidad, auto: ajustes
 */
async function juega({ hz = 144, seg = 180, js = 6, grafica = 7, fijo = 0.15, cronometro = true, floja = 1.4, ruido = 0.15, muere = 45, pausa = 0, tiron = 0, semilla = 1, limite = 'auto', calidad = 'high', auto = true, rondas = 1, direccion = '' } = {}) {
  let s = semilla;
  const azar = () => { s = (s + 0x6d2b79f5) | 0; let t = Math.imul(s ^ (s >>> 15), 1 | s); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }, en = (v, t) => (typeof v === 'function' ? v(t) : v);
  ahora = 1000; pon('completa');
  const oye = {}, botones = {}, G = { hecha: 0, ocupada: 0, cola: [] };
  const e = { params: new URLSearchParams(direccion), settings: { quality: calidad, autoQuality: auto, carga: 'auto', limite }, paused: false, dynScale: 1, world: {}, input: { action: (b) => !!botones[b] }, _applySize() {}, pipeline: Object.create({ render() {} }),
    bus: { on: (ev, f) => { (oye[ev] ??= []).push(f); return () => {}; }, emit: (ev, p) => { for (const f of oye[ev] || []) f(p); } } };
  let ultimaG = 1, aviso = null, t0 = 0;
  const lecturas = [], be = { isWebGPUBackend: true, hasTimestamp: cronometro, beginTimer: () => 1, endTimer: () => new Promise((ok) => { lecturas.push([ahora + 40, () => ok({ delta: ultimaG })]); }), beginRender() {} };
  e.renderer = { backend: be, _pipelines: { caches: new Map() }, setAnimationLoop: (f) => { aviso = f; } };
  const g = (e.gobernador = new Gobernador(e)), imagenes = [];
  e.engine = e; g.conecta(e.renderer);
  const J = () => en(js, (ahora - t0) / 1000) * { completa: 1, aliviada: 0.92, minima: 0.88 }[CARGA.nivel] * (1 + ruido * (azar() + azar() - 0.8));
  e.renderer.setAnimationLoop(() => {
    be.beginRender();
    imagenes.push({ t: ahora, limite: g.limite, seg: (ahora - t0) / 1000 });
    const inicio = ahora; ahora += J(); if (tiron && Math.floor(inicio / 1000 / tiron) !== Math.floor((inicio - 20) / 1000 / tiron)) ahora += 45;
    const parado = Math.max(0, ahora - G.hecha), k = parado > 3 ? floja : 1; // más de 3 ms sin nada que hacer: a medio gas
    ultimaG = en(grafica, (inicio - t0) / 1000) * (fijo + (1 - fijo) * e.dynScale ** 2) * (1 + ruido * (azar() - 0.4)) * k;
    G.hecha = Math.max(ahora, G.hecha) + ultimaG; G.cola.push(G.hecha);
  });
  g.ritmo.hz = typeof hz === 'function' ? hz(0) : hz;
  console.info = () => {};
  const ritmos = [], alli = [], T1 = 1000 / en(hz, 0);
  for (let i = 0; i < 5; i++) { ahora = (Math.floor(ahora / T1) + 1) * T1; aviso(ahora); } // un momento en el menú
  imagenes.length = 0;
  for (let r = 0; r < rondas; r++) {
    e.bus.emit('match:start'); t0 = ahora;
    let vivo = true, enPausa = false;
    while (ahora - t0 < seg * 1000) {
      const q = (ahora - t0) / 1000, T = 1000 / en(hz, q);
      while (G.cola.length > 2) { ahora = Math.max(ahora, G.cola.shift()); } // el navegador no deja más de dos fotogramas esperando
      while (G.cola.length && G.cola[0] <= ahora) G.cola.shift();
      const t = (Math.floor((ahora + 0.4) / T + 1e-6) + 1) * T; ahora = t;
      for (let i = 0; i < lecturas.length; i++) if (lecturas[i][0] <= ahora) lecturas.splice(i--, 1)[0][1]();
      const fase = muere ? q % muere : 0;
      if (muere && (fase > muere - 3.5) !== !vivo) { vivo = !vivo; e.bus.emit(vivo ? 'player:spawn' : 'player:death'); }
      if (pausa && (q % pausa > pausa - 4) !== enPausa) { enPausa = !enPausa; e.paused = enPausa; e.bus.emit('ui:pause', { paused: enPausa }); }
      botones.fire = vivo && q % 7 > 5.5;
      const antes = g.limite; aviso(t);
      if (g.limite !== antes) ritmos.push({ s: +q.toFixed(1), ronda: r, a: Math.round(g.limite || en(hz, q)) });
      if (imagenes.length % 8 === 0) await null;
      await null;
    }
    alli.push(Math.round(g.limite || en(hz, seg)));
    e.bus.emit('match:end');
  }
  console.info = info;
  const fin = imagenes.filter((i) => i.seg > seg - 40), d = fin.slice(1).map((v, i) => v.t - fin[i].t).filter((v) => v < 500), T = 1000 / en(hz, seg), k = d.map((v) => Math.round(v / T));
  const cambia = k.filter((v, i) => i && v !== k[i - 1]).length / k.length;
  return { e, g, ritmos, acaba: alli.at(-1), alli, ips: 1000 / (d.reduce((a, b) => a + b, 0) / d.length), cambia, escala: e.dynScale, carga: CARGA.nivel, cambios: g.partida.cambios, fondo: g.reg.fondo };
}
const cuenta = (x) => `${x.ips.toFixed(0)} imágenes/s, el ritmo cambia en el ${(100 * x.cambia).toFixed(0)} %, escala ${x.escala}, ${x.carga}; ${x.ritmos.map((r) => `${r.s}s→${r.a}`).join(' ') || 'sin cambios'}${x.fondo ? ` · fondo: ${x.fondo}` : ''}`;

parte('con qué se empieza');
for (const [hz, sale] of [[60, 60], [75, 75], [90, 90], [100, 100], [120, 60], [144, 72], [165, 82.5], [240, 60], [50, 50], [30, 30]]) es(`${hz} Hz`, hz / deSalida(hz), sale);
{ const k = new Cadencia(); es('sin saber el refresco, sin límite', [k.imagen(9, 5, { hz: 0 }), k.limite], [null, 0]); k.imagen(9, 5, { hz: 144 }); es('en cuanto se sabe', k.limite, 72); }
cierra();

parte('partidas de tres minutos');
const dentro = (v, q) => (Array.isArray(q) ? v >= q[0] && v <= q[1] : v === q);
const casos = [
  // [nombre, equipo, { acaba, cambios de ritmo, cambia: parte máxima de imágenes con otro ritmo al final, escala }]
  ['144 Hz, el equipo del jugador (6 y 7,5 ms)', { js: 6, grafica: 7.5 }, { acaba: 72, n: 0, cambia: 0.02, escala: 1 }],
  ['144 Hz, sobrado', { js: 3, grafica: 3 }, { acaba: 144, n: 1, cambia: 0.03 }],
  ['144 Hz, sobrado y sin cronómetro: prueba cuando le abaten', { js: 3, grafica: 3, cronometro: false }, { acaba: 144, n: 1, cambia: 0.03 }],
  ['144 Hz, sobra procesador y la gráfica no llega', { js: 3, grafica: 8 }, { acaba: 72, n: 0, cambia: 0.02, escala: 1 }],
  ['144 Hz, lo mismo sin cronómetro: prueba y vuelve', { js: 3, grafica: 8, cronometro: false }, { acaba: 72, n: [0, 6], cambia: 0.02, escala: 1 }],
  ['144 Hz, gráfica a medio gas: se atreve al abatirle', { js: 3, grafica: 4.4, floja: 1.7 }, { acaba: 144, n: [1, 3], cambia: 0.05 }],
  ['144 Hz, justo en el borde', { js: 4.2, grafica: 5.4 }, { acaba: [72, 144], n: [0, 5] }],
  ['144 Hz, la gráfica no llega a 72: primero la resolución', { js: 6, grafica: 17 }, { acaba: 72, n: 0, cambia: 0.03, escala: [0.7, 0.85] }],
  ['144 Hz, ni con la resolución: 48', { js: 6, grafica: 30, fijo: 0.3 }, { acaba: 48, n: 1, cambia: 0.05, escala: 0.7 }],
  ['144 Hz, calidad elegida a mano: no se toca', { js: 6, grafica: 17, auto: false }, { acaba: 48, n: 1, cambia: 0.03, escala: 1 }],
  ['144 Hz, el procesador no llega a 72', { js: 16, grafica: 7 }, { acaba: 48, n: 1, cambia: 0.05, escala: 1 }],
  ['144 Hz, muy lento', { js: 27, grafica: 9 }, { acaba: [29, 36], n: [1, 2], cambia: 0.35, escala: 1 }],
  ['120 Hz, 8 ms', { hz: 120, js: 6, grafica: 8 }, { acaba: 60, n: 0, cambia: 0.01, escala: 1 }],
  ['120 Hz, sobrado', { hz: 120, js: 4, grafica: 4 }, { acaba: 120, n: 1, cambia: 0.03 }],
  ['120 Hz, el procesador no llega a 60', { hz: 120, js: 20, grafica: 8 }, { acaba: 40, n: 1, cambia: 0.05 }],
  ['165 Hz, 8 ms', { hz: 165, js: 6, grafica: 8 }, { acaba: 83, n: 0, cambia: 0.03, escala: 1 }],
  ['165 Hz, 13 ms: 55 y sin rebajar nada', { hz: 165, js: 8, grafica: 13 }, { acaba: 55, n: 1, cambia: 0.02, escala: 1 }],
  ['240 Hz, 8 ms', { hz: 240, js: 6, grafica: 7 }, { acaba: [80, 120], n: [1, 3], cambia: 0.05, escala: 1 }],
  ['100 Hz, 12 ms', { hz: 100, js: 6, grafica: 12 }, { acaba: 50, n: 1, cambia: 0.02 }],
  ['75 Hz, 9 ms', { hz: 75, js: 6, grafica: 9 }, { acaba: 75, n: 0, cambia: 0.02 }],
  ['60 Hz, 8 ms', { hz: 60 }, { acaba: 60, n: 0, cambia: 0.01, escala: 1 }],
  ['60 Hz, a 50 por el procesador: se queda en 60', { hz: 60, js: 17.4, grafica: 7 }, { acaba: 60, n: 0 }],
  ['60 Hz, la gráfica no llega: resolución y no ritmo', { hz: 60, js: 7, grafica: 22 }, { acaba: 60, n: 0, cambia: 0.05, escala: [0.7, 0.85] }],
  ['60 Hz, ni de lejos aunque se rebaje todo', { hz: 60, js: 8, grafica: 44, fijo: 0.3 }, { acaba: 30, n: 1, cambia: 0.1, escala: 0.7 }],
  ['60 Hz, ni de lejos por el procesador', { hz: 60, js: 28, grafica: 8 }, { acaba: 30, n: 1, cambia: 0.1, escala: 1 }],
  ['60 Hz en Baja, a 45', { hz: 60, js: 8, grafica: 21, calidad: 'low' }, { acaba: 60, n: 0, escala: 1 }],
  ['tirones sueltos cada 4 s', { js: 6, tiron: 4 }, { acaba: 72, n: 0, escala: 1 }],
  ['tirones sueltos cada 4 s, 60 Hz', { hz: 60, tiron: 4 }, { acaba: 60, n: 0, escala: 1 }],
  ['pausas cada 20 s', { js: 6, pausa: 20 }, { acaba: 72, n: 0, escala: 1 }],
  ['cuesta arriba y abajo cada 40 s', { js: (t) => (t % 80 < 40 ? 3 : 7), grafica: (t) => (t % 80 < 40 ? 3 : 7), seg: 600 }, { n: [1, 9] }],
  ['60 Hz, un minuto y medio malísimo y luego bien: vuelve a 60 y a toda resolución', { hz: 60, js: 8, grafica: (t) => (t < 90 ? 50 : 6.5), fijo: 0.3, seg: 300 }, { acaba: 60, n: 2, escala: 1, cambia: 0.02 }],
  ['144 Hz, dos minutos malos y luego bien', { js: 6, grafica: (t) => (t < 120 ? 32 : 7), fijo: 0.3, seg: 300 }, { acaba: 72, n: 2, escala: 1, cambia: 0.03 }],
  ['144 Hz, dos minutos malos y luego sitio para 72 pero no para 144, sin que le abatan', { js: 3, grafica: (t) => (t < 120 ? 32 : 9), fijo: 0.3, seg: 300, muere: 0 }, { acaba: 72, n: 2, cambia: 0.03 }],
  ['144 Hz, dos minutos malos y luego 8 ms: acaba a 72 y con toda la nitidez', { js: 6, grafica: (t) => (t < 120 ? 32 : 8), fijo: 0.3, seg: 400 }, { acaba: 72, n: 2, cambia: 0.03, escala: 1 }],
  ['60 Hz, la gráfica a 9 ms después de un rato malo: también recupera toda la resolución', { hz: 60, js: 6, grafica: (t) => (t < 100 ? 26 : 9), fijo: 0.3, seg: 300 }, { acaba: 60, n: 0, escala: 1, cambia: 0.02 }],
  ['60 Hz, diez segundos malísimos: ni se entera', { hz: 60, js: 8, grafica: (t) => (t > 40 && t < 50 ? 50 : 8) }, { acaba: 60, n: 0 }],
  ['144 Hz, diez segundos malos', { js: 6, grafica: (t) => (t > 40 && t < 50 ? 20 : 7) }, { acaba: 72, n: 0 }],
  ['60 Hz, dos rondas ni de lejos: la segunda empieza ya a 30', { hz: 60, js: 28, grafica: 8, rondas: 2, seg: 120 }, { alli: [30, 30], n: 1 }],
  ['144 Hz, dos rondas sobrado: la segunda empieza ya a 144', { js: 3, grafica: 3, rondas: 2, seg: 60 }, { alli: [144, 144], n: 1 }],
  ['a 48 no se gana resolución, que el sitio es para volver a 72', { js: 15, grafica: (t) => (t < 60 ? 24 : 9), seg: 200, semillas: 3 }, { n: [1, 3] }],
  ['nunca le abaten', { js: 6, muere: 0 }, { acaba: 72, n: 0 }],
  ['límite de 48 elegido: manda', { limite: 48, js: 3, grafica: 3 }, { acaba: 48, n: 0 }], ['sin límite elegido: manda', { limite: 0, js: 6 }, { acaba: 144, n: 0 }],
  ['en las pruebas (?dev=1), sin límite', { direccion: 'dev=1' }, { acaba: 144, n: 0 }], ['y con ?limite=auto, automático', { direccion: 'dev=1&limite=auto' }, { acaba: 72, n: 0 }], ['?dynres=0: sin límite', { direccion: 'dynres=0' }, { acaba: 144, n: 0 }],
  ['lo llevan de 144 a 60 Hz', { hz: (t) => (t < 60 ? 144 : 60), js: 6 }, { ips: [57, 61] }], ['lo llevan de 60 a 144 Hz', { hz: (t) => (t < 60 ? 60 : 144), js: 6 }, { acaba: 72, cambia: 0.02, n: [1, 2] }],
];
for (const [nombre, eq, ex] of casos) {
  let peor = null;
  for (let semilla = 1; semilla <= 5; semilla++) {
    const x = await juega({ ...eq, semilla }), quejas = [];
    if (ex.acaba !== undefined && !dentro(x.acaba, ex.acaba)) quejas.push(`acaba a ${x.acaba}`);
    if (ex.n !== undefined && !dentro(x.ritmos.length, ex.n)) quejas.push(`${x.ritmos.length} cambios de ritmo`);
    if (ex.cambia !== undefined && x.cambia > ex.cambia) quejas.push(`el ritmo cambia en el ${(100 * x.cambia).toFixed(0)} %`);
    if (ex.escala !== undefined && !dentro(x.escala, ex.escala)) quejas.push(`escala ${x.escala}`);
    if (ex.alli && JSON.stringify(x.alli) !== JSON.stringify(ex.alli)) quejas.push(`acaban a ${x.alli}`);
    const lento = x.cambios.findIndex((c) => c.que === 'ritmo' && c.a < 54 && c.a < c.de), tarde = x.cambios.findIndex((c, i) => i > lento && c.que !== 'ritmo' && c.por !== 'sobra' && c.por !== 'no servía');
    if (lento >= 0 && tarde >= 0 && x.cambios[tarde].s - x.cambios[lento].s < 60) quejas.push('baja de 60 antes de haber rebajado todo lo demás');
    if (ex.ips && !dentro(x.ips, ex.ips)) quejas.push(`${x.ips.toFixed(1)} imágenes por segundo`);
    if (!es(`${nombre} (semilla ${semilla})`, quejas, []) || detalle) { if (!peor || quejas.length) peor = x; }
  }
  if (peor) console.log(`   ${nombre}: ${cuenta(peor)}`);
}
cierra();

parte('calidad nueva, propuesta al acabar y ajustes');
{ const x = await juega({ hz: 60, js: 28, grafica: 8, seg: 90 }), k = x.g.cadencia; es('a 30', Math.round(k.limite), 30); x.g.calidadNueva(); es('calidad nueva: vuelta a empezar', [k.limite, k.cada], [0, 1]); }
{ const x = await juega({ hz: 60, js: 8, grafica: 44, fijo: 0.3, seg: 75 }); es('se rinde la gráfica: al acabar la ronda se podrá proponer menos calidad', [x.acaba, x.fondo], [30, 'grafica']); }
{ const x = await juega({ js: 3, grafica: 3, seg: 30 }); es('queda apuntado para el informe', x.cambios, [{ s: x.cambios[0]?.s, que: 'ritmo', de: 72, a: 144, por: 'sobra' }]); es('línea viva a 144', x.g.ahora?.frena, 'pantalla'); }
{ const x = await juega({ seg: 30 }); es('línea viva a 72', [x.g.ahora?.fps, x.g.ahora?.frena], [72, 'ritmo']); x.e.settings.limite = 72; es('y con el límite puesto a mano', x.g.ahora?.frena, 'limite'); }
{ const cajon = new Map(), K = 'bdb.settings.v1'; let n = 0; globalThis.localStorage = { getItem: (k) => cajon.get(k) ?? null, setItem: (k, v) => cajon.set(k, v), removeItem: (k) => cajon.delete(k) };
  const visita = async (search, g) => { if (g !== undefined) { cajon.clear(); if (g) cajon.set(K, JSON.stringify(g)); } globalThis.location = { search }; const c = await import(`${pathToFileURL(path.join(SRC, 'config.js'))}?r=${++n}`); return [c, c.loadSettings()]; }, lee = () => JSON.parse(cajon.get(K)).limite;
  let [c, s] = await visita('', null); es('de fábrica', s.limite, 'auto'); s.fov = 90; c.saveSettings(s);
  [c, s] = await visita('', { quality: 'low', fov: 95 }); es('quien viene de una versión sin límite', s.limite, 'auto');
  for (const v of [0, 60, 72, 'auto']) { [c, s] = await visita('', { quality: 'high', limite: v }); es(`guardado ${v}: se respeta`, s.limite, v); }
  [c, s] = await visita('', { quality: 'high', limite: 'xx' }); es('guardado sin sentido', s.limite, 'auto');
  [c, s] = await visita('?limite=48', { quality: 'high', limite: 0 }); es('la dirección manda', s.limite, 48); s.fov = 91; c.saveSettings(s); es('y no se guarda', lee(), 0); s.limite = 'auto'; c.saveSettings(s); es('lo que se elija, sí', lee(), 'auto'); }
{ const { redacta } = await trae('core/Equipo.js'), d = { ventana: '', lienzo: '', motor: 'WebGPU', calidad: 'high', auto: true, carga: 'completa', cargaAuto: true, escala: 1, texturasMB: 1, dibujos: 1, triangulos: 1, caidas: 0, sistema: '', navegador: '', tipo: '', hz: 144 };
  es('informe', [redacta({ ...d, limite: 72, ritmo: true }), redacta({ ...d, limite: 0, ritmo: true }), redacta({ ...d, limite: 48 }), redacta({ ...d, limite: 0 })].map((t) => /escala 1,00 · (.*)/.exec(t)[1]), ['límite de 72 (automático)', 'sin límite de imágenes (automático)', 'límite de 48', 'sin límite de imágenes']); }
cierra();
console.log(`\n${mal ? 'FALLA' : 'TODO BIEN'}: ${bien} comprobaciones bien, ${mal} mal`);
process.exit(mal ? 1 : 0);
