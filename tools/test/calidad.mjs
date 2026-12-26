// Calidad automática, sin navegador: reconocer la gráfica, decidir, leer ajustes guardados y corregir en marcha. Tarda un par de segundos.
//   node tools/test/calidad.mjs [--detalle] [--src src]
import path from 'node:path'; import { fileURLToPath, pathToFileURL } from 'node:url';
import { NOMBRES, ADAPTADORES } from './nombres_graficas.mjs';
import { juega, cuenta } from './regulador.mjs';
const arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i < 0 ? d : process.argv[i + 1]; }, detalle = process.argv.includes('--detalle');
const SRC = path.resolve(arg('src', path.join(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'src')));
const trae = (f) => import(pathToFileURL(path.join(SRC, f)));
const { clasifica } = await trae('core/graficas.js');
const { Gobernador, Regulador, Ritmo, objetivoDe, Reparto, limitesPara, refrescoDe, quienFrena } = await trae('core/Gobernador.js');
const { CARGA, TABLA, NIVELES, AUTOMATICOS, pon, aplica } = await trae('core/Carga.js');
const E = await trae('core/Equipo.js');
let bien = 0, mal = 0;
const es = (que, sale, espera) => { const ok = JSON.stringify(sale) === JSON.stringify(espera); if (ok) bien++; else { mal++; console.log(`  MAL  ${que}: sale ${JSON.stringify(sale)}, se esperaba ${JSON.stringify(espera)}`); } return ok; };
const parte = (t) => console.log(`\n== ${t}`), cierra = (() => { let b = 0, m = 0; return () => { console.log(`   ${bien - b} bien, ${mal - m} mal`); b = bien; m = mal; }; })();

parte('nombre de la gráfica → clase');
for (const [so, n, clase, integrada] of NOMBRES) { const r = clasifica(n); es(`${so} «${n}»`, r.clase, clase); if (integrada !== undefined) es(`${so} «${n}», integrada`, r.integrada, integrada); }
for (const [info, clase] of ADAPTADORES) es(`WebGPU ${JSON.stringify(info)}`, clasifica('', info).clase, clase);
cierra();

(await import('./calidad_equipo.mjs')).default({ E, es, parte, cierra });

parte('ajustes: lo que se guarda y lo que manda la dirección');
{
  const cajon = new Map(), K = 'bdb.settings.v1'; let n = 0;
  globalThis.localStorage = { getItem: (k) => cajon.get(k) ?? null, setItem: (k, v) => cajon.set(k, v), removeItem: (k) => cajon.delete(k) };
  const visita = async (search, guardado) => { cajon.clear(); if (guardado) cajon.set(K, JSON.stringify(guardado)); globalThis.location = { search }; return import(`${pathToFileURL(path.join(SRC, 'config.js'))}?visita=${++n}`); };
  const lee = () => { const g = JSON.parse(cajon.get(K)); return [g.quality, g.autoQuality]; };
  let c = await visita(''), s = c.loadSettings();
  es('primera visita', [s.quality, s.autoQuality, s.carga, s.limite], ['high', true, 'auto', 'auto']);
  c = await visita('', { quality: 'high', fov: 95, volumes: { master: 0.3 } }); s = c.loadSettings(); es('Alta de antes: automática, y el resto se queda', [s.quality, s.autoQuality, s.fov, s.volumes.master, s.volumes.sfx], ['high', true, 95, 0.3, 1]);
  c = await visita('', { quality: 'low' }); s = c.loadSettings(); es('Baja de antes: elegida', [s.quality, s.autoQuality], ['low', false]);
  c = await visita('?quality=low', { quality: 'ultra' }); s = c.loadSettings(); es('?quality=low manda', [s.quality, s.autoQuality], ['low', false]); s.fov = 91; c.saveSettings(s); es('y no se guarda como elección', [...lee(), JSON.parse(cajon.get(K)).fov], ['ultra', false, 91]);
  s.quality = 'medium'; s.autoQuality = false; c.saveSettings(s); es('pero lo que se elija en esa visita sí', lee(), ['medium', false]);
  c = await visita('?quality=high'); s = c.loadSettings(); c.saveSettings(s); es('?quality= en la primera visita deja la automática', lee(), ['high', true]);
  const P = c.QUALITY_PRESETS, orden = ['low', 'medium', 'high', 'ultra'];
  es('tope de píxeles', orden.map((q) => P[q].maxPixels / 1e6), [1.2, 2.1, 3.7, 4.7]); es('texturas', orden.map((q) => P[q].texMax ?? 0), [1024, 2048, 0, 0]);
  es('campos muertos fuera', orden.flatMap((q) => ['lod', 'softShadows', 'shadowFar'].filter((k) => k in P[q])), []);
}
cierra();

parte('ritmo: refresco y límite de imágenes');
es('límites a 60', limitesPara(60), [60, 30]); es('límites a 120', limitesPara(120), [120, 60, 30]); es('límites a 144', limitesPara(144), [72, 48]);
es('límites a 240', limitesPara(240), [120, 60, 30]); es('límites a 165', limitesPara(165), [83, 55]); es('límites a 75', limitesPara(75), [38]); es('límites a 90', limitesPara(90), [45, 30]); es('límites a 100', limitesPara(100), [50, 33]); es('límites a 50', limitesPara(50), []); es('límites sin saber', limitesPara(0), [120, 72, 60, 30]);
for (const hz of [60, 75, 120, 144, 165, 240]) es(`refresco ${hz}`, refrescoDe(Array.from({ length: 40 }, (_, i) => 1000 / hz + (i % 3 - 1) * 0.06 + (i % 9 === 8 ? 1000 / hz : 0))), hz);
for (const [hz, lim, sale] of [[60, 30, 30], [144, 72, 72], [144, 30, 28.8], [120, 60, 60], [240, 120, 120], [60, 60, 60], [60, 0, 60], [144, 0, 144]]) {
  const r = new Ritmo(); let n = 0; const T = 1000 / hz; r.hz = hz;
  for (let i = 0; i < hz * 10; i++) if (r.toca(i * T + (i % 5 - 2) * 0.08, lim)) n++;
  es(`${hz} Hz con límite ${lim}`, Math.round(n) / 10, sale);
}
{ const r = new Ritmo(); for (let i = 0; i < 700; i++) r.toca(i * 1000 / 144, 30); es('en pausa se mide solo el refresco', r.hz, 144); }
{ const r = new Ritmo(); r.hz = 60; let n = 0; r.vuelveAMedir(); for (let i = 0; i < 600; i++) if (r.toca(i * 1000 / 144, 0)) n++; es('volver a medir: del refresco viejo al bueno y sin quedarse a 30', [r.hz, n > 520], [144, true]); }
for (const [ips, mal, bien] of [[60, 18.5, 12.5], [30, 35.4, 25], [50, 22.2, 15]]) { const o = objetivoDe(ips); es(`objetivo a ${ips}`, [+o.mal.toFixed(1), +o.bien.toFixed(1)], [mal, bien]); }
cierra();

parte('quién frena');
for (const [q, v, ms, gpu, sale] of [
  ['procesador al límite, gráfica al 37 %', { js: 17.4, grafica: 7 }, 16.7, true, 'procesador'],
  ['los dos altos, el JavaScript no cabe', { js: 17.4, grafica: 21.9 }, 16.7, true, 'procesador'],
  ['4K sin soldados (medido: 14,2 y 21,9)', { js: 14.2, grafica: 21.9 }, 16.7, true, 'grafica'],
  ['lo mismo en WebGL2: el cronómetro cuenta esperas', { js: 14.8, grafica: 21.9 }, 16.7, false, 'procesador'],
  ['caben los dos', { js: 9, grafica: 8 }, 16.7, true, 'ninguno'], ['sin cronómetro', { js: 9, grafica: null }, 16.7, true, 'ninguno'],
  ['a 30 caben', { js: 20, grafica: 24 }, 33.3, true, 'ninguno'],
]) es(q, quienFrena(v, ms, gpu), sale);
cierra();

parte('regulador: cinco minutos de partida simulada');
const NADA = { escala: 0, carga: 0 };
const O30 = objetivoDe(30), O50 = objetivoDe(50), a50 = (r) => { r.objetivo.escala = r.objetivo.carga = O50; };
const casos = [
  // [nombre, equipo, lo que se exige]
  ['frena el procesador, 60 Hz', { js: 19 }, { escala: 0, carga: [1, 2] }],
  ['frena el procesador, 120 Hz', { js: 19, hz: 120 }, { escala: 0, carga: [1, 2] }],
  ['frena el procesador, 144 Hz (el caso del jugador)', { js: 17.4, grafica: 7, hz: 144 }, { escala: 0, carga: [1, 2] }],
  ['frena el procesador y la carga no alivia nada', { js: 19, alivio: [1, 1, 1] }, { escala: 0, carga: 2, acabaEn: [0, 0] }],
  ['frena el procesador, freno ×2', { js: 34, grafica: 7 }, { escala: 0, carga: [1, 2] }],
  ['frena el procesador, WebGL2', { js: 19, grafica: 20, webgpu: false }, { escala: 0, carga: [1, 2] }],
  ['frena el procesador y, recién aliviado, el doble: no se da por inútil', { js: (t) => (t < 24 ? 19 : 38), grafica: 7, niveles: 2 }, { escala: 0, carga: 1, acabaEn: [0, 1] }],
  ['frena la gráfica, 60 Hz', { js: 9, grafica: 24 }, { escala: [1, 2], carga: 0, mejora: 0.2 }],
  ['frena la gráfica, 120 Hz', { js: 9, grafica: 24, hz: 120 }, { escala: [1, 2], carga: 0, mejora: 0.2 }],
  ['frena la gráfica, 144 Hz', { js: 9, grafica: 22, hz: 144 }, { escala: [1, 2], carga: 0, mejora: 0.2 }],
  ['frena la gráfica, sin cronómetro: baja, prueba a subir una vez y no insiste', { js: 7, grafica: 24, cronometro: false }, { escala: [1, 3], carga: 0, mejora: 0.2 }],
  ['frena la gráfica, 144 Hz, sin cronómetro', { js: 7, grafica: 24, hz: 144, cronometro: false }, { escala: 1, carga: 0, mejora: 0.2 }],
  ['frena la gráfica y no depende de la resolución', { js: 9, grafica: 26, fijo: 0.95 }, { escala: 2, carga: 0, acabaEn: [0, 0] }],
  ['gráfica muy corta: toca fondo', { js: 9, grafica: 48 }, { escala: 2, carga: 0, fondo: 'grafica' }],
  ['los dos a la vez', { js: 14.5, grafica: 26, hz: 144 }, { escala: [0, 2], carga: [0, 2] }],
  ['va sobrado, 60 Hz', {}, NADA], ['va sobrado, 144 Hz', { hz: 144 }, NADA],
  ['tirones sueltos cada 4 s', { tirones: 4 }, NADA], ['tirones sueltos cada 4 s, 144 Hz', { tirones: 4, hz: 144, js: 10 }, NADA],
  ['un parón de 90 ms cada 7 s', { js: 6, grafica: 11, tirones: 7, paron: 90 }, NADA], ['un parón de 90 ms cada 7 s, 144 Hz', { js: 4, hz: 144, tirones: 7, paron: 90 }, NADA], ['un parón de 90 ms cada 7 s, sin cronómetro', { js: 5, tirones: 7, paron: 90, cronometro: false }, NADA],
  ['pantalla de 50 Hz', { js: 5, grafica: 12, hz: 50, antes: a50 }, NADA], ['pantalla de 50 Hz con la gráfica casi llena', { js: 5, grafica: 15, hz: 50, antes: a50 }, NADA], ['pantalla de 50 Hz, sin cronómetro', { js: 5, hz: 50, cronometro: false, antes: a50 }, NADA],
  ['el navegador no pasa de 30 (ahorro de batería)', { js: 6, grafica: 12, hz: 30 }, NADA],
  ['diez segundos pesados y luego ligero, sin cronómetro', { js: 5, grafica: (t) => (t < 25 ? 25 : 6), cronometro: false }, { escala: [0, 3], carga: 0, acabaEn: [0, 0] }],
  ['va lento y no es ni uno ni otro', { otro: 26 }, NADA], ['ni uno ni otro, sin cronómetro: prueba una vez y lo deja', { otro: 26, js: 9, cronometro: false }, { escala: 2, carga: 0, acabaEn: [0, 0], fondo: null }],
  ['pestaña oculta 40 s en mitad', { oculta: 100 }, NADA], ['pestaña oculta y procesador al límite', { js: 19, oculta: 100 }, { escala: 0, carga: [1, 2] }],
  ['elegido a mano: no se mueve nada', { js: 19, grafica: 40, mueveEscala: false, mueveCarga: false }, NADA],
  ['calidad a mano, carga automática', { js: 9, grafica: 40, mueveEscala: false }, NADA],
  ['límite de 30', { js: 20, grafica: 20, antes: (r) => { r.objetivo.escala = r.objetivo.carga = O30; } }, NADA],
  ['Baja en una integrada a 30', { js: 9, grafica: 25, antes: (r) => { r.objetivo.escala = O30; } }, NADA],
  ['un minuto malo y luego bien', { js: 9, grafica: (t) => (t < 60 ? 24 : 8) }, { escala: [2, 4], carga: 0, acabaEn: [0, 0] }],
  ['cuesta arriba y abajo cada 40 s', { js: 9, grafica: (t) => (t % 80 < 40 ? 24 : 9), muere: 25 }, { escala: [1, 5], carga: 0 }],
  ['calor: la gráfica pierde un 40 % poco a poco', { js: 9, grafica: (t) => 14 * (1 + 0.4 * Math.min(1, t / 200)), hz: 144 }, { escala: [0, 2], carga: 0 }],
  ['procesador que va y viene', { js: (t) => (t % 80 < 40 ? 19 : 9), muere: 25 }, { escala: 0, carga: [1, 5] }],
];
casos.push(['frena el procesador, con los tres niveles', { js: 19, niveles: 3 }, { escala: 0, carga: [1, 2] }], ['y, recién aliviado, el doble: no se da por inútil', { js: (t) => (t < 24 ? 19 : 38), grafica: 7, niveles: 3 }, { escala: 0, carga: 2, acabaEn: [0, 2] }]);
const cabe = (v, q) => (Array.isArray(q) ? v >= q[0] && v <= q[1] : v === q);
for (const [nombre, eq, ex] of casos) {
  let peor = null;
  for (let semilla = 1; semilla <= 8; semilla++) {
    const x = juega(Regulador, { ...eq, semilla });
    const quejas = [];
    if (!cabe(x.escala.length, ex.escala)) quejas.push(`${x.escala.length} cambios de escala`);
    if (!cabe(x.carga.length, ex.carga)) quejas.push(`${x.carga.length} cambios de carga`);
    if (ex.acabaEn && (x.r.escala !== ex.acabaEn[0] || x.r.carga !== ex.acabaEn[1])) quejas.push(`acaba en escala ${x.r.escala}, carga ${x.r.carga}`);
    if (ex.mejora && x.acaba > x.empieza * (1 - ex.mejora)) quejas.push(`no mejora: ${x.empieza.toFixed(1)} → ${x.acaba.toFixed(1)} ms`);
    if (ex.fondo !== undefined && x.r.fondo !== ex.fondo) quejas.push(`fondo ${x.r.fondo}`);
    if (x.vista > 2) quejas.push(`${x.vista} cambios de escala a la vista`);
    const t = x.cambios.map((c) => c.s); if (t.some((v, i) => i && v - t[i - 1] < 19.9 && x.cambios[i].por !== 'no servía')) quejas.push('dos cambios en menos de 20 s');
    if (x.escala.some((c) => c.a < c.de && c.como === 'jugando')) quejas.push('ha subido la escala jugando');
    es(`${nombre} (semilla ${semilla})`, quejas, []);
    if (!peor || quejas.length || x.cambios.length > peor.cambios.length) peor = x;
  }
  if (detalle) console.log(`   ${nombre}: ${peor.empieza.toFixed(1)} → ${peor.acaba.toFixed(1)} ms (p90 ${peor.p90.toFixed(1)}) · ${cuenta(peor)}${peor.r.fondo ? ` · fondo: ${peor.r.fondo}` : ''}`);
}
{ // la calidad nueva vuelve a empezar, y lo cerrado se queda cerrado para siempre
  const x = juega(Regulador, { js: 19, alivio: [1, 1, 1], seg: 900 }); es('quince minutos: el escalón de carga que no sirve no se vuelve a probar', x.carga.length, 2);
  const y = juega(Regulador, { js: 9, grafica: 24, seg: 900, hz: 144 }); es('quince minutos con la gráfica justa: dos cambios como mucho', y.escala.length <= 2, true);
}
cierra();

parte('mando de carga');
{
  es('la automática no usa niveles que casi no cambian nada', AUTOMATICOS.every((n, i) => n === NIVELES[i]) && AUTOMATICOS.length >= 2, true);
  const pide = () => ({ sombras: { cascades: 4, list: [1, 1, 2, 4].map((every, i) => ({ i, every })) }, munecos: { max: 4 } });
  const j = pide(), ritmo = () => [...j.sombras.list.map((c) => c.every), j.munecos.max];
  aplica(j); es('completa no toca nada', ritmo(), [1, 1, 2, 4, 4]);
  es('pon aliviada', pon('aliviada'), true); aplica(j); es('aliviada', ritmo(), [1, 2, 4, 8, 3]); es('el objeto es el mismo', CARGA.sombraCuerpo, 32);
  es('poner lo que ya está no hace nada', pon('aliviada'), false); es('nivel que no existe', pon('xx'), false);
  pon('minima'); aplica(j); es('mínima', ritmo(), [1, 2, 4, 8, 2]); es('la sombra del rival llega a 25 m', NIVELES.every((n) => TABLA[n].sombraCuerpo >= 25), true);
  const otra = pide(); otra.sombras.list.pop(); otra.sombras.cascades = 3; aplica(otra); es('sombras rehechas con tres capas', otra.sombras.list.map((c) => c.every), [1, 3, 8]);
  pon('completa'); aplica(j); es('de vuelta a completa, como estaba', ritmo(), [1, 1, 2, 4, 4]); aplica({}); aplica();
}
cierra();

await (await import('./calidad_gobernador.mjs')).default({ Gobernador, CARGA, es, parte, cierra });

parte('reparto de tiempos');
{ const p = new Reparto(); for (let i = 1; i <= 1000; i++) p.mete(i / 25); es('media', +p.media.toFixed(1), 20); es('p90', Math.abs(p.p(0.9) - 36) < 0.3, true); es('p99', Math.abs(p.p(0.99) - 39.6) < 0.3, true); es('lentos', p.lentos, [165, 0]); es('vacío', new Reparto().p(0.5), 0); }
cierra();

await (await import('./calidad_visitas.mjs')).default({ SRC, es, parte, cierra });
console.log(`\n${mal ? 'FALLA' : 'TODO BIEN'}: ${bien} comprobaciones bien, ${mal} mal`);
process.exit(mal ? 1 : 0);
