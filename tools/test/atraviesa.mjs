// Lo que delata a un soldado de mentira: el arma metida en el cuerpo, la mano que no llega, el brazo que cruza el chaleco, la bota dentro del suelo.
// Coloca al soldado de verdad (modelo, base de capturas, motor, capas de arma, manos y pies de src/ai) en todos sus movimientos y con todas las armas,
// y mide cada imagen a 30 por segundo, en milímetros. Sin navegador ni gráfica.
//   node tools/test/atraviesa.mjs [--armas toro_ar,…] [--variantes lobos_asalto,…|todas] [--escenas expresión] [--hilos 8] [--peores 25]
//        [--guarda]            apunta lo medido (con cinco azares) como nuevo límite en atraviesa.json
//        [--dibuja f.png --caso escena/arma/variante/imagen]   lo mismo, dibujado: en rojo, lo metido
//        [--src src] [--public public] [--semilla 1] [--datos f.json, y luego --lee f.json: las tablas y los límites, sin volver a medir]
// Unos cuatro minutos entera; veinte con --guarda.
// Falla si algo empeora respecto a atraviesa.json más de lo que cambia solo por azar (MARGEN), o si el medidor no ve unos fallos puestos adrede.
import fs from 'node:fs'; import path from 'node:path'; import os from 'node:os'; import { Worker, isMainThread, parentPort, workerData } from 'node:worker_threads'; import { fileURLToPath } from 'node:url';
import { RAIZ, monta } from './soldado_node.mjs'; import { anatomia, forja, Medidor } from './medidor.mjs';

const AQUI = path.dirname(fileURLToPath(import.meta.url)), arg = (k, d) => { const i = process.argv.indexOf('--' + k); return i < 0 ? d : process.argv[i + 1]; }, hay = (k) => process.argv.includes('--' + k);
const LIMITES = path.join(AQUI, 'atraviesa.json');

/** Lo que una escena puede cambiar solo por azar, mm (lo que no está, 6): una pisada en el borde de un peldaño cae o no cae. */
const MARGEN = { arma_pierna: 25, brazo_otros: 25, bota: 25, rodilla: 12, arma_torso: 10, brazo_torso: 10 };

/** Qué se mide, y desde cuántos mm se nota de cerca (por debajo es holgura de la tela o del propio medidor: no puntúa). */
export const MEDIDAS = {
  arma_torso: ['arma dentro del torso o del chaleco', 8], arma_cabeza: ['arma dentro de la cabeza o del casco', 8], arma_brazo: ['arma dentro de un brazo', 8], arma_pierna: ['arma dentro de una pierna', 8],
  culata: ['culata hundida en el hombro', 25], brazo_torso: ['brazo dentro del torso o del chaleco', 12], mano_torso: ['mano dentro del torso o del chaleco', 8], brazo_otros: ['brazo o mano en cabeza, piernas o el otro brazo', 10],
  no_llega: ['lo que le falta a la mano para llegar', 5], agarre: ['de la palma a su agarre', 12], suelta: ['hueco entre la mano y el arma', 5], dedos_arma: ['dedos dentro del arma', 6],
  bota: ['bota dentro del suelo o del peldaño', 12], rodilla: ['rodilla dentro del suelo', 15],
};

// ---------------------------------------------------------------------------------------------- escenas
const rep = (l, t, o) => l.map((x) => [t, { ...o, ...x }]), DIRS = [0, 45, 90, 135, 180, -135, -90, -45].map((dir) => ({ dir }));
/** nombre: { suelo, z, yaw °, g: [[segundos, orden]…] }. Velocidades de la partida (MARCHA): 1,4 anda · 2 alerta · 1,5 agachado · 3,2 trote · 5,2 corre · 6,3 esprinta. */
const ESCENAS = {
  quieto_baja: { g: [[3, { apunta: 0.1 }]] }, quieto_alerta: { g: [[3, { apunta: 0.35 }]] }, quieto_apunta: { g: [[2.5, { apunta: 1 }]] },
  apunta_arriba: { g: [[1.2, { apunta: 1, pitch: 20 }], [1.4, { apunta: 1, pitch: 42 }]] }, apunta_abajo: { g: [[1.2, { apunta: 1, pitch: -20 }], [1.4, { apunta: 1, pitch: -42 }]] },
  alerta_arriba_abajo: { g: [[1.2, { apunta: 0.35, pitch: 35 }], [1.2, { apunta: 0.35, pitch: -35 }]] },
  gira_apuntando: { g: rep([{ mira: 45 }, { mira: 90 }, { mira: 0 }, { mira: -60 }, { mira: -150 }], 1, { apunta: 1 }) }, gira_alerta: { g: rep([{ mira: 60 }, { mira: 150 }, { mira: 60 }, { mira: -60 }], 1.1, { apunta: 0.35 }) },
  encara_y_baja: { g: [[0.8, { apunta: 1 }], [0.9, { apunta: 0.1 }], [0.8, { apunta: 1 }], [0.9, { apunta: 0.35 }]] },
  anda_baja: { g: rep(DIRS, 1, { v: 1.4, apunta: 0.1 }) }, anda_alerta: { g: rep(DIRS, 1, { v: 1.4, apunta: 0.35 }) }, anda_apuntando: { g: rep(DIRS, 1, { v: 2, apunta: 1 }) },
  trota: { g: rep([{ dir: 0 }, { dir: 60 }, { dir: -60 }, { dir: 180 }], 1.3, { v: 3.2, apunta: 0.1 }) }, trota_apuntando: { g: rep([{ dir: 0 }, { dir: 90 }, { dir: 180 }, { dir: -90 }], 1.2, { v: 3.2, apunta: 1 }) },
  corre: { g: [[2.2, { v: 5.2, apunta: 0.1 }], [1.2, { v: 5.2, apunta: 0.35, gira: 70 }], [1.2, { v: 5.2, apunta: 0.1, gira: -110 }]] }, corre_encarando: { g: [[1, { v: 5.2, apunta: 0.1 }], [1.4, { v: 4.6, apunta: 0.75 }], [1, { v: 3.2, apunta: 1 }]] },
  esprinta: { g: [[2.6, { v: 6.3, esprinta: true }], [1.4, { v: 6.3, esprinta: true, gira: 80 }], [1, { apunta: 1 }]] },
  arranca_y_frena: { g: [[0.9, { v: 5.2, apunta: 0.1 }], [0.9, { apunta: 0.35 }], [0.8, { v: 3.2, apunta: 0.35, dir: 90 }], [0.8, { apunta: 1 }], [0.9, { v: 5.2, apunta: 0.1, dir: 180 }], [0.9, { apunta: 0.35 }]] },
  salta: { g: [[0.5, { v: 5.2, apunta: 0.1 }], [1.2, { v: 5.2, apunta: 0.1, salta: true }], [0.4, { apunta: 0.35 }], [1.2, { apunta: 0.35, salta: true }]] },
  agachado: { g: [[1.2, { agacha: true, apunta: 0.1 }], [1.2, { agacha: true, apunta: 0.35 }], [1.4, { agacha: true, apunta: 1 }]] }, agachado_mira: { g: [[0.9, { agacha: true, apunta: 1, pitch: 30 }], [0.9, { agacha: true, apunta: 1, pitch: -25 }], [1, { agacha: true, apunta: 1, mira: 70 }], [1, { agacha: true, apunta: 1, mira: -60 }]] },
  agachado_anda: { g: rep(DIRS, 0.9, { v: 1.5, agacha: true, apunta: 0.35 }) }, agachado_anda_apuntando: { g: rep(DIRS, 0.9, { v: 1.5, agacha: true, apunta: 1 }) }, se_agacha_y_levanta: { g: [[0.4, { apunta: 1 }], [1, { apunta: 1, agacha: true }], [1, { apunta: 1 }], [0.9, { v: 3.2, apunta: 0.35 }], [1, { agacha: true, apunta: 0.35 }], [1, { v: 5.2, apunta: 0.1 }]] },
  se_asoma: { g: [[1, { apunta: 1, asomo: 1 }], [1.2, { apunta: 1, asomo: -1 }], [1, { apunta: 1, asomo: 1, agacha: true }], [1.2, { apunta: 1, asomo: -1, agacha: true }]] },
  cojea: { g: [[1.8, { v: 1.4, apunta: 0.35, cojo: 'l' }], [1.8, { v: 3.2, apunta: 0.1, cojo: 'l' }], [1.8, { v: 1.4, apunta: 0.35, cojo: 'r' }], [1.8, { v: 3.2, apunta: 0.1, cojo: 'r' }]] },
  recarga: { g: [[3.4, { apunta: 1, hace: 'recarga' }]] }, recarga_vacia: { g: [[3.4, { apunta: 1, hace: 'vacia' }]] }, recarga_agachado: { g: [[3.4, { apunta: 1, agacha: true, hace: 'vacia' }]] }, recarga_andando: { g: [[3.4, { apunta: 0.35, v: 1.4, hace: 'recarga' }]] }, recarga_corriendo: { g: [[3.4, { apunta: 0.1, v: 5.2, hace: 'vacia' }]] },
  granada: { g: [[2.2, { apunta: 1, hace: 'granada' }]] }, granada_agachado: { g: [[2.2, { apunta: 1, agacha: true, hace: 'granada' }]] }, granada_andando: { g: [[2.2, { apunta: 0.35, v: 2, hace: 'granada' }]] },
  dispara: { g: [[2.8, { apunta: 1, hace: 'dispara' }]] }, dispara_agachado: { g: [[2.8, { apunta: 1, agacha: true, hace: 'dispara' }]] }, dispara_andando: { g: [[2.8, { apunta: 1, v: 1.4, dir: 90, hace: 'dispara' }]] },
  gesto_revisa: { g: [[2.6, { apunta: 0.35, gesto: { tipo: 'revisa' } }]] }, gesto_mira: { g: [[2.6, { apunta: 0.35, gesto: { tipo: 'mira' } }]] }, gesto_casco: { g: [[2.6, { apunta: 0.35, gesto: { tipo: 'casco' } }]] }, gesto_alto: { g: [[2.4, { apunta: 0.35, gesto: { tipo: 'sena', cual: 'alto' } }]] }, gesto_avanza: { g: [[2.4, { apunta: 0.35, gesto: { tipo: 'sena', cual: 'avanza' } }]] },
  recibe_tiros: { g: rep([{ golpe: { de: 0 } }, { golpe: { de: 90 } }, { golpe: { de: 180, zona: 'cabeza', hueso: 'Head' } }, { golpe: { de: -90 } }, { golpe: { de: 0, zona: 'pierna', hueso: 'thigh_l' } }], 0.8, { apunta: 1 }) }, recibe_corriendo: { g: [[0.6, { v: 5.2, apunta: 0.1 }], [0.9, { v: 5.2, apunta: 0.1, golpe: { de: 0 } }], [0.9, { v: 5.2, apunta: 0.1, golpe: { de: 180 } }]] },
  cuesta_quieto: { suelo: 'cuesta', g: rep([{ mira: 0 }, { mira: 90 }, { mira: 180 }], 1.2, { apunta: 0.35 }) }, cuesta_agachado: { suelo: 'cuesta', g: rep([{ mira: 0 }, { mira: 90 }, { mira: 180 }], 1.2, { apunta: 1, agacha: true }) },
  cuesta_anda: { suelo: 'cuesta', g: rep([{ dir: 0 }, { dir: 90 }, { dir: 180 }, { dir: -90 }], 1.5, { v: 1.4, apunta: 0.35 }) }, cuesta_corre_arriba: { suelo: 'cuesta', g: [[2.4, { v: 5.2, apunta: 0.1 }]] }, cuesta_corre_abajo: { suelo: 'cuesta', yaw: 180, g: [[2.4, { v: 5.2, apunta: 0.1 }]] },
  escalera_quieto: { suelo: 'escalera', z: -2.2, g: rep([{ mira: 0 }, { mira: 90 }, { mira: 180 }], 1.2, { apunta: 0.35 }) }, escalera_agachado: { suelo: 'escalera', z: -2.2, g: rep([{ mira: 0 }, { mira: 180 }], 1.3, { apunta: 1, agacha: true }) },
  escalera_sube: { suelo: 'escalera', z: -0.5, g: [[3.2, { v: 1.4, apunta: 0.35 }]] }, escalera_baja: { suelo: 'escalera', z: -5, yaw: 180, g: [[3.2, { v: 1.4, apunta: 0.35 }]] }, escalera_sube_trotando: { suelo: 'escalera', z: 0.4, g: [[1.8, { v: 3.2, apunta: 0.1 }]] }, escalera_baja_trotando: { suelo: 'escalera', z: -5.4, yaw: 180, g: [[1.8, { v: 3.2, apunta: 0.1 }]] },
  escalera_sube_corriendo: { suelo: 'escalera', z: 1, g: [[1.3, { v: 5.2, apunta: 0.1 }]] }, escalera_baja_corriendo: { suelo: 'escalera', z: -6, yaw: 180, g: [[1.4, { v: 5.2, apunta: 0.1 }]] }, escalera_baja_apuntando: { suelo: 'escalera', z: -4, yaw: 180, g: [[2.4, { v: 1.4, apunta: 1, pitch: -20 }]] },
};
const VARIAS = 'lobos_asalto,cuervos_fusilero'; // uno de cada bando, los más cargados
const ARMAS = ['toro_ar', 'chispa_smg', 'trueno_sg', 'halcon_sr', 'bravo_pistol'], VARIANTES = ['lobos_asalto', 'lobos_operador', 'lobos_fusilero', 'cuervos_asalto', 'cuervos_operador', 'cuervos_fusilero'];

// ---------------------------------------------------------------------------------------------- un soldado en una escena
let N = null; const _anat = new Map(), _forja = new Map();
async function actor(op, escena, arma, variante, semilla) {
  N ||= await monta(op); const E = ESCENAS[escena], e = N.escena({ suelo: E.suelo || 'llano' }), s = await e.soldado({ variante, arma, semilla, z: E.z || 0, yaw: ((E.yaw || 0) * Math.PI) / 180 }), f = s.variante.face;
  if (!_anat.has(variante)) _anat.set(variante, anatomia(s.av, N.soldados.pieces, { cuerpo: ['Outfit', 'Boots', `Head_${f}`, `Hands_${f}`, `Hair_${f}`], equipo: s.variante.pieces }));
  if (!_forja.has(arma)) _forja.set(arma, forja(s.av));
  return { s, med: new Medidor(N, s.av, _anat.get(variante), _forja.get(arma), e.suelo), g: E.g };
}
/** Mueve al soldado por la escena a 60 pasos por segundo y llama a `ve(imagen, segundos)` en uno de cada dos. */
function recorre({ s, g }, ve) {
  const { golpe, hace, gesto, salta, ...antes } = g[0][1]; for (let i = 0; i < 45; i++) s.paso(1 / 60, antes); // se coloca
  let n = 0, k = 0; for (const [seg, o] of g) for (let i = 0; i < Math.round(seg * 60); i++) { s.paso(1 / 60, o); if (++k % 2 === 0 && ve(n++, k / 60) === false) return; }
}
async function rueda(op, escena, arma, variante, semilla) {
  const a = await actor(op, escena, arma, variante, semilla), S = {}, { loco: Lo } = a.s.av.motor, vistas = new Set(); let n = 0;
  recorre(a, (i) => { n++; vistas.add(Lo.base.clipDe[Math.floor(Lo.f)]); for (const [k, x] of Object.entries(a.med.mide())) { const m = (S[k] ||= { l: [], mm: 0, donde: '', i: 0 }); m.l.push(x.mm); if (x.mm > m.mm) { m.mm = x.mm; m.donde = x.donde; m.i = i; } } });
  a.s.suelta();
  for (const m of Object.values(S)) { m.l.sort((x, y) => y - x); m.alto = m.l[Math.floor(n * 0.05)] ?? 0; m.media = m.l.reduce((x, y) => x + y, 0) / n; delete m.l; } // alto: lo que se pasa una de cada veinte imágenes
  return { escena, arma, variante, semilla, n, S, vistas: [...vistas], capturas: Lo.base.clips.length };
}

// ---------------------------------------------------------------------------------------------- fallos puestos adrede
/** Estropea al soldado una cantidad conocida, en la misma imagen, y mira si el medidor lo dice. */
async function seFia(op) {
  const L = [], V3 = (x, y, z) => new N.THREE.Vector3(x, y, z), giro = (m) => new N.THREE.Quaternion().setFromRotationMatrix(m), mm = (r, k) => r[k]?.mm || 0;
  const a = await actor(op, 'quieto_baja', 'toro_ar', 'lobos_asalto', 1); recorre(a, (i) => i < 40); const { av } = a.s, M = a.med, R = av.weapon.root.matrixWorld, R0 = R.clone(), pr = av.root.position, y0 = pr.y, u = av.b.upperarm_l, u0 = u.position.clone(), b = M.mide(), izq = () => M._dentro('torso', M.A.sondas.brazo_l).mm, bi = izq();
  const caso = (que, pon, dice) => { pon(); const r = M.mide(), [mide, de, a2, txt] = dice(r); L.push({ que, bien: mide > de && mide < a2, txt: txt.replace('#', mide.toFixed(0)) }); R.copy(R0); pr.y = y0; u.position.copy(u0); };
  const arma = (x, y, z) => { R.elements[12] += x; R.elements[13] += y; R.elements[14] += z; }; // en el mundo: el soldado mira a −Z, su derecha es +X
  caso('arma 40 mm hacia el pecho', () => arma(0, 0, 0.04), (r) => [Math.max(mm(r, 'arma_torso'), mm(r, 'culata')) - Math.max(mm(b, 'arma_torso'), mm(b, 'culata')), 6, 42, 'entra # mm más']);
  caso('arma 40 mm a un lado: la mano ya no llega', () => arma(-0.04, 0, 0), (r) => [mm(r, 'agarre'), 37, 43, 'la palma queda a # mm de su agarre']);
  caso('arma 40 mm a un lado: los dedos la atraviesan', () => arma(-0.04, 0, 0), (r) => [mm(r, 'dedos_arma'), 10, 45, 'dedos # mm dentro']);
  caso('arma a 150 mm de las manos', () => arma(0, 0.15, -0.1), (r) => [mm(r, 'suelta'), 20, 150, 'hueco de # mm']);
  caso('brazo izquierdo 20 mm hacia el pecho', () => u.position.add(V3(0.01, 0, 0.0175).applyQuaternion(giro(u.parent.matrixWorld).invert())), () => [izq() - bi, 6, 24, 'entra # mm más']);
  caso('soldado 20 mm hundido', () => { pr.y -= 0.02; }, (r) => [mm(r, 'bota') - mm(b, 'bota'), 17, 21, 'bota # mm más dentro']);
  { // y contra otra cuenta: el torso rellenado de verdad en esa postura
    arma(0, 0, 0.03); M.mide(); const P = [M.F.piezas.arma, M.A.sondas.brazo_l], m = P.map((p) => M._dentro('torso', p).mm), d = M.directo('torso', P); R.copy(R0); L.push({ que: 'a lo bruto sale lo mismo', bien: m.every((x, i) => Math.abs(x - d[i]) < 6), txt: `arma ${m[0].toFixed(0)} y ${d[0].toFixed(0)} mm, brazo ${m[1].toFixed(0)} y ${d[1].toFixed(0)}` });
  }
  const r = M.mide(); L.push({ que: 'deshecho todo, vuelve a dar lo mismo', bien: Object.keys(b).every((k) => Math.abs(mm(r, k) - mm(b, k)) < 0.5), txt: '' });
  a.s.suelta(); return L;
}

// ---------------------------------------------------------------------------------------------- hilos
if (!isMainThread && workerData?.atraviesa) {
  const { op } = workerData;
  parentPort.on('message', async (t) => { try { parentPort.postMessage(t === 'fallos' ? { fallos: (N ||= await monta(op), await seFia(op)) } : await rueda(op, ...t)); } catch (e) { parentPort.postMessage({ error: `${t}: ${e.stack}` }); } });
} else if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) await principal();

async function principal() {
  const op = { src: path.resolve(arg('src', path.join(RAIZ, 'src'))), publico: path.resolve(arg('public', path.join(RAIZ, 'public'))) }, semillas = arg('semilla', hay('guarda') ? '1,2,3,4,5' : '1').split(',').map(Number), semilla = semillas[0];
  if (hay('dibuja')) {
    const { Lienzo, dibuja } = await import('./dibujo.mjs'), [escena, arma, variante, imagen] = arg('caso', 'quieto_baja/toro_ar/lobos_asalto/30').split('/'), a = await actor(op, escena, arma, variante, semilla), cams = JSON.parse(arg('camaras', '[{"az":25},{"az":-60,"d":2.6,"y":1.25},{"az":70,"d":2.6,"y":1.25}]'));
    recorre(a, (i) => i < +imagen); a.med.puntos = []; const m = a.med.mide(), L = new Lienzo(520 * cams.length, 640); cams.forEach((c, i) => dibuja(L, { x: 520 * i, y: 0, w: 520, h: 640 }, a.med, c)); L.guarda(arg('dibuja'));
    for (const [k, x] of Object.entries(m)) if (x.mm >= 1) console.log(`${k.padEnd(12)} ${x.mm.toFixed(0).padStart(4)} mm  ${x.donde}`); return;
  }
  const armas = arg('armas', ARMAS.join()).split(','), va = arg('variantes', VARIAS), vars = va === 'todas' ? VARIANTES : va.split(','), filtro = new RegExp(arg('escenas', '.')), escenas = Object.keys(ESCENAS).filter((e) => filtro.test(e)), t0 = performance.now();
  const tareas = []; for (const v of vars) for (const a of armas) for (const z of semillas) for (const e of escenas) tareas.push([e, a, v, z]);
  const hilos = Math.min(tareas.length + 1, +arg('hilos', Math.max(1, Math.min(10, os.availableParallelism() - 2)))), lee = arg('lee'), hechas = lee ? JSON.parse(fs.readFileSync(lee)) : []; let fallos = null, errores = 0;
  // cada hilo sigue con el soldado y el arma que ya tiene hechos mientras queden
  if (!lee) await new Promise((fin) => { let vivos = hilos; for (let h = 0; h < hilos; h++) {
    const w = new Worker(fileURLToPath(import.meta.url), { workerData: { atraviesa: true, op } }); let ult = null;
    const da = () => { if (h === 0 && !fallos) { w.postMessage('fallos'); return; } if (!tareas.length) { w.terminate(); if (--vivos === 0) fin(); return; } let i = ult ? tareas.findIndex((t) => t[2] === ult[2] && t[1] === ult[1]) : Math.floor((h * tareas.length) / hilos); if (i < 0) i = tareas.findIndex((t) => t[2] === ult[2]); ult = tareas.splice(Math.max(0, i), 1)[0]; w.postMessage(ult); };
    w.on('message', (r) => { if (r.error) { errores++; console.error('ERROR', r.error); if (!fallos && h === 0) fallos = []; } else if (r.fallos) fallos = r.fallos; else hechas.push(r); da(); }); w.on('error', (e) => { errores++; console.error('ERROR', e.message); if (--vivos === 0) fin(); }); da();
  } });
  hechas.sort((a, b) => (a.escena + a.arma + a.variante < b.escena + b.arma + b.variante ? -1 : 1));
  if (arg('datos') && !lee) fs.writeFileSync(arg('datos'), JSON.stringify(hechas));
  const n = hechas.reduce((a, r) => a + r.n, 0); console.log(`${escenas.length} escenas × ${armas.length} armas × ${vars.length} soldados${semillas.length > 1 ? ` × ${semillas.length} azares` : ''}: ${n} imágenes en ${((performance.now() - t0) / 1000).toFixed(0)} s; salen ${new Set(hechas.flatMap((r) => r.vistas)).size} de las ${hechas[0]?.capturas} capturas de la base\n`);
  if (!lee) console.log('El medidor, con fallos puestos adrede:'); for (const f of fallos || []) console.log(`  ${f.bien ? 'bien' : 'MAL '}  ${f.que}${f.txt ? ': ' + f.txt : ''}`);
  let mal = errores + (fallos || []).filter((f) => !f.bien).length + (fallos?.length || lee ? 0 : 1);

  // ---- lo peor, ordenado por cuántas veces pasa de lo que se nota
  const filas = hechas.flatMap((r) => Object.entries(r.S).filter(([k, x]) => x.mm > MEDIDAS[k][1]).map(([k, x]) => ({ ...x, k, r, veces: x.mm / MEDIDAS[k][1] }))).sort((a, b) => b.veces - a.veces);
  const tabla = (l) => { for (const f of l) console.log(`  ${f.mm.toFixed(0).padStart(4)}  ${f.k.padEnd(12)} ${f.r.escena.padEnd(24)} ${f.r.arma.padEnd(12)} ${f.r.variante.padEnd(17)} ${String(f.i).padStart(4)}   ${f.donde}`); }, cab = '    mm  medida       movimiento               arma         soldado         imagen   dónde';
  console.log(`\nLo peor de cada medida\n${cab}`); tabla(Object.keys(MEDIDAS).map((k) => filas.filter((f) => f.k === k).sort((a, b) => b.mm - a.mm)[0]).filter(Boolean));
  console.log(`\nLo peor de todo (respecto a lo que se nota; una fila por movimiento y medida)\n${cab}`); const v = new Set(); tabla(filas.filter((f) => { const q = f.r.escena + f.k; if (v.has(q)) return false; v.add(q); return true; }).slice(0, +arg('peores', 25)));
  console.log('\nMedia de todas las imágenes, mm (entre paréntesis, en cuántas escenas de cada cien pasa de lo que se nota una de cada veinte imágenes)');
  for (const [k, [que, desde]] of Object.entries(MEDIDAS)) { const t = hechas.reduce((a, r) => a + (r.S[k]?.media || 0) * r.n, 0) / n; console.log(`  ${k.padEnd(12)} ${t.toFixed(1).padStart(6)}  (${String(Math.round((100 * hechas.filter((r) => (r.S[k]?.alto || 0) > desde).length) / hechas.length)).padStart(3)})  ${que}`); }
  const por = {}; for (const z of new Set(hechas.map((r) => r.semilla))) { const l = hechas.filter((r) => r.semilla === z), t = l.reduce((a, r) => a + r.n, 0); por[z] = Object.fromEntries(Object.keys(MEDIDAS).map((k) => [k, +(l.reduce((a, r) => a + (r.S[k]?.media || 0) * r.n, 0) / t).toFixed(2)])); }
  mal += limites(hechas, por, hay('guarda'), va === VARIAS && !arg('escenas') && !arg('armas')); process.exit(mal ? 1 : 0);
}

/**
 * Compara con atraviesa.json, o lo escribe. De cada movimiento y arma se guarda lo que pasa de una de cada veinte imágenes en el peor de los soldados
 * y de cinco azares distintos (cada uno es un soldado con su manera de llevar el arma): así el límite ya lleva dentro lo que varía solo. La media de
 * todo se compara con la del mismo azar si está guardada, y si no con la peor. Lo que falle por poco en una escena suelta puede ser azar: --semilla 2.
 */
function limites(hechas, medias, guarda, entera) {
  const D = {}, K = Object.keys(MEDIDAS); for (const r of hechas) for (const k of K) { const l = ((D[r.escena] ||= {})[r.arma] ||= K.map(() => 0)), i = K.indexOf(k); l[i] = Math.max(l[i], Math.round(r.S[k]?.alto || 0)); }
  if (guarda) { const l = Object.entries(D).map(([e, a]) => ` ${JSON.stringify(e)}: {${Object.entries(a).map(([k, v]) => `${JSON.stringify(k)}:${JSON.stringify(v)}`).join(',')}}`); fs.writeFileSync(LIMITES, `{"medidas":${JSON.stringify(K)},\n"medias":${JSON.stringify(medias)},\n"altos":{\n${l.join(',\n')}\n}}\n`); console.log(`\nLímites guardados en ${path.basename(LIMITES)}`); return 0; }
  if (!fs.existsSync(LIMITES)) { console.log('\nSin límites guardados: lánzame con --guarda'); return 1; }
  const L = JSON.parse(fs.readFileSync(LIMITES)), peor = [], medio = []; let hay = 0;
  for (const [e, a] of Object.entries(D)) for (const [w, l] of Object.entries(a)) for (const k of K) { const t = L.altos[e]?.[w]?.[L.medidas.indexOf(k)]; if (t === undefined) continue; hay++; const v = l[K.indexOf(k)]; if (v > t + (MARGEN[k] || 6) && v > MEDIDAS[k][1]) peor.push([v - t, `${k.padEnd(12)} ${e.padEnd(24)} ${w.padEnd(12)} ${t} → ${v} mm`]); }
  if (entera) for (const [z, m] of Object.entries(medias)) for (const k of K) { const t = L.medias[z]?.[k] ?? Math.max(...Object.values(L.medias).map((x) => x[k] ?? 0)); if (m[k] > t * 1.12 + 0.4) medio.push(`${k.padEnd(12)} media de todo ${t} → ${m[k]} mm`); }
  if (!peor.length && !medio.length) { console.log(`\nBIEN: nada empeora respecto a los límites (${hay} comparados)`); return 0; }
  console.log(`\nPEOR QUE LOS LÍMITES: ${peor.length + medio.length} de ${hay}`); for (const m of medio) console.log('  ' + m); for (const [, t] of peor.sort((a, b) => b[0] - a[0]).slice(0, 40)) console.log('  ' + t);
  return peor.length + medio.length;
}
