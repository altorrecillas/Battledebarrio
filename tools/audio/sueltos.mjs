// Sonidos de lo que se mueve y se rompe: síntesis propia, sin grabaciones ni dependencias (Node y oggenc).
//
//   node tools/audio/sueltos.mjs public/assets/audio/sueltos src/audio/sueltosManifest.js [--solo expresión]
//
// Cada golpe es un cuerpo que vibra: una suma de modos (frecuencia, cuánto dura, fuerza) excitados por un choque de cierta duración. El
// choque corto y duro despierta los agudos; el blando, solo los graves. Encima va el roce del contacto (ruido de unos milisegundos) y,
// si algo se parte, una lluvia de golpes pequeños con el ritmo de un trozo que bota: intervalos que se acortan y pierden fuerza.
import { execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync, unlinkSync, statSync } from 'node:fs';
import { join } from 'node:path';

const SR = 48000, TAU = Math.PI * 2;
const [salida, manifiesto, ...resto] = process.argv.slice(2);
const solo = resto[0] === '--solo' ? new RegExp(resto[1]) : null;

function azar(semilla) { // mulberry32
  let a = 0;
  for (const c of semilla) a = (Math.imul(a ^ c.charCodeAt(0), 2654435761) + 1013904223) | 0;
  const r = () => { a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  r.en = (x, y) => x + (y - x) * r();
  r.n = () => Math.sqrt(-2 * Math.log(1 - r())) * Math.cos(TAU * r());
  return r;
}
const db = (x) => 10 ** (x / 20);

// --- filtros (bicuadráticos de Audio EQ Cookbook) ----------------------------------------------------------------------------------
function bic(x, tipo, f, q = 0.7071, g = 0) {
  const w = TAU * Math.min(f, SR * 0.47) / SR, c = Math.cos(w), al = Math.sin(w) / (2 * q), A = 10 ** (g / 40);
  let b0, b1, b2, a0, a1, a2;
  if (tipo === 'lp') { b1 = 1 - c; b0 = b2 = b1 / 2; a0 = 1 + al; a1 = -2 * c; a2 = 1 - al; }
  else if (tipo === 'hp') { b1 = -(1 + c); b0 = b2 = -b1 / 2; a0 = 1 + al; a1 = -2 * c; a2 = 1 - al; }
  else if (tipo === 'bp') { b0 = al; b1 = 0; b2 = -al; a0 = 1 + al; a1 = -2 * c; a2 = 1 - al; }
  else { const s = 2 * Math.sqrt(A) * al; b0 = A * (A + 1 + (A - 1) * c + s); b1 = -2 * A * (A - 1 + (A + 1) * c); b2 = A * (A + 1 + (A - 1) * c - s); a0 = A + 1 - (A - 1) * c + s; a1 = 2 * (A - 1 - (A + 1) * c); a2 = A + 1 - (A - 1) * c - s; }
  const y = new Float64Array(x.length);
  let x1 = 0, x2 = 0, y1 = 0, y2 = 0;
  for (let i = 0; i < x.length; i++) { const v = (b0 * x[i] + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2) / a0; x2 = x1; x1 = x[i]; y2 = y1; y1 = v; y[i] = v; }
  return y;
}
const banda = (x, a, b) => bic(bic(x, 'hp', a), 'lp', b);

// --- piezas -------------------------------------------------------------------------------------------------------------------------
const hueco = (s) => new Float64Array(Math.ceil(s * SR));
/** Suma `src` en `dst` desde el segundo t; con `vuelta`, lo que se sale vuelve al principio (bucles sin costura). */
function mete(dst, src, t = 0, g = 1, vuelta = false) {
  const o = Math.round(t * SR), n = dst.length;
  for (let i = 0; i < src.length; i++) { const k = o + i; if (k < n) dst[k] += src[i] * g; else if (vuelta) dst[k % n] += src[i] * g; else break; }
}
/** Cuerpo que vibra: modos [Hz, s hasta -60 dB, fuerza]; `ms` = duración del choque. */
function golpe(r, modos, { ms = 0.5, roce = 0.3, roceHz = [800, 8000], roceMs = 6 } = {}) {
  const T = Math.max(...modos.map((m) => m[1])) * 1.15 + 0.01, y = hueco(T), tc = ms / 1000;
  for (const [f, t60, a] of modos) {
    const corta = 1 / (1 + (f * tc * 1.6) ** 2); // un choque de tc segundos no despierta lo que vibra más deprisa
    const k = Math.exp(-6.9078 / (t60 * SR)), w = TAU * f / SR, fase = r.en(0, 0.6);
    let e = a * corta;
    for (let i = 0; i < y.length; i++) { y[i] += e * Math.sin(w * i + fase); e *= k; if (e < 1e-6 && e > -1e-6) break; }
  }
  const nr = Math.ceil((roceMs / 1000) * 7 * SR), n = new Float64Array(Math.min(nr, y.length));
  for (let i = 0; i < n.length; i++) n[i] = r.n() * Math.exp(-i / (roceMs / 1000 * SR));
  const nf = banda(n, ...roceHz);
  let p = 1e-9, pn = 1e-9;
  for (const v of y) p = Math.max(p, Math.abs(v));
  for (const v of nf) pn = Math.max(pn, Math.abs(v));
  for (let i = 0; i < y.length; i++) y[i] = y[i] / p + (i < nf.length ? (nf[i] / pn) * roce : 0);
  const sube = Math.max(2, Math.round(tc * SR * 0.5));
  for (let i = 0; i < sube; i++) y[i] *= Math.sin((i / sube) * Math.PI / 2);
  return y;
}
/** Golpe sordo de algo blando o pesado: un grave que cae y ruido tapado. */
function sordo(r, f, ms, tapa, ruido = 0.5) {
  const y = hueco((ms / 1000) * 6), t = (ms / 1000) * SR;
  let fase = 0;
  const n = new Float64Array(y.length);
  for (let i = 0; i < y.length; i++) { fase += TAU * f * (1 + 0.7 * Math.exp(-i / (t * 0.3))) / SR; y[i] = Math.sin(fase) * Math.exp(-i / t); n[i] = r.n() * Math.exp(-i / (t * 0.45)); }
  const nf = bic(bic(n, 'lp', tapa), 'hp', 60);
  let p = 1e-9; for (const v of nf) p = Math.max(p, Math.abs(v));
  const s = Math.round(0.0008 * SR);
  for (let i = 0; i < y.length; i++) y[i] = (y[i] + (nf[i] / p) * ruido) * Math.min(1, i / s);
  return y;
}
/** Granos sueltos (tierra, astillas): ruido en motas, más denso al principio. */
function granos(r, dur, porS, a, b, cae, vuelta = false) {
  const y = hueco(dur);
  for (let t = 0; t < dur; t -= Math.log(1 - r()) / porS) {
    if (!vuelta && r() > Math.exp(-t / cae)) continue;
    const n = Math.ceil(r.en(0.0004, 0.0024) * SR), g = new Float64Array(n * 4), f = Math.exp(r.en(Math.log(a), Math.log(b))), amp = r() ** 3 * (vuelta ? 1 : Math.exp(-t / cae));
    for (let i = 0; i < g.length; i++) g[i] = r.n() * Math.exp(-i / n);
    mete(y, bic(g, 'bp', f, 1.2), t, amp, vuelta);
  }
  return y;
}
/** Golpes de un trozo que bota: el hueco entre golpes se acorta y pierde fuerza. */
function botes(r, dst, haz, t0, cada, n, g) {
  let t = t0, d = cada;
  for (let i = 0; i < n; i++) { mete(dst, haz(r, i), t, g * r.en(0.7, 1)); t += d; d *= r.en(0.4, 0.62); g *= r.en(0.4, 0.6); }
}

// --- materiales ---------------------------------------------------------------------------------------------------------------------
// Tiesto de barro cocido, casi lleno de tierra: anillo que se ovala (n = 2, 3, 4…), cada modo desdoblado y muy apagado.
const barro = (r, f, t) => [[1, 1, 1], [1.013, 0.9, 0.7], [2.35, 0.7, 0.75], [2.39, 0.7, 0.4], [3.1, 0.6, 0.3], [4.3, 0.5, 0.5], [5.2, 0.45, 0.25], [6.6, 0.35, 0.3], [9.1, 0.3, 0.15]].map(([k, d, a]) => [f * k * r.en(0.96, 1.04), t * d * r.en(0.8, 1.2), a * r.en(0.6, 1)]);
// Casco suelto: placa pequeña con los bordes libres.
const casco = (r) => { const f = r.en(1500, 3300), t = r.en(0.035, 0.075); return [[1, 1, 1], [1.73, 0.8, 0.7], [2.41, 0.7, 0.55], [3.9, 0.5, 0.35], [4.6, 0.4, 0.2]].map(([k, d, a]) => [f * k * r.en(0.94, 1.06), t * d, a * r.en(0.5, 1)]); };
// Tabla de pino fina, clavada: graves cortos y secos.
const tabla = (r, f, t = 0.055) => [[1, 1, 1], [1.62, 0.8, 0.8], [2.76, 0.65, 0.6], [3.4, 0.5, 0.45], [5.1, 0.4, 0.35], [7.2, 0.3, 0.2]].map(([k, d, a]) => [f * k * r.en(0.93, 1.07), t * d * r.en(0.8, 1.2), a * r.en(0.6, 1)]);
// Tubo de aluminio de 25 mm: flexión de barra libre (1 · 2,76 · 5,40 · 8,93).
const tubo = (r, f, t) => [[1, 1, 0.8], [1.02, 0.8, 0.4], [2.76, 0.8, 1], [5.4, 0.55, 0.8], [8.93, 0.35, 0.45], [13.3, 0.22, 0.2]].map(([k, d, a]) => [f * k * r.en(0.97, 1.03), t * d * r.en(0.8, 1.2), a * r.en(0.6, 1)]);
// Bombona: chapa gruesa cerrada, medio llena. Pocos modos, largos, a pares que baten.
const bombona = (r, t) => [[612, 1, 0.9], [618, 0.95, 0.7], [1043, 0.8, 0.8], [1052, 0.8, 0.5], [1690, 0.55, 0.6], [2480, 0.4, 0.5], [2512, 0.4, 0.3], [3370, 0.3, 0.3], [4420, 0.22, 0.2]].map(([f, d, a]) => [f * r.en(0.99, 1.01), t * d, a * r.en(0.6, 1)]);
// Bidón de 200 litros vacío: chapa fina, muchísimos modos y una panza grave.
const bidon = (r, t) => { const m = [[78, 0.4, 0.55], [121, 0.5, 0.55]]; for (let i = 0; i < 34; i++) { const f = 160 * (1 + i * 0.42) ** 1.12 * r.en(0.95, 1.05); m.push([f, t * (220 / f) ** 0.35 * r.en(0.6, 1.1), 0.8 * (300 / (f + 200)) ** 0.25 * r.en(0.3, 1)]); } return m; };

// --- recetas: [nombre, variantes, sonoridad de 50 ms (LUFS), calidad, hacer(r, v), bucle] ------------------------------------------------
const S = {
  'suelto.tiesto.golpe': [5, -24, (r) => { const y = hueco(0.3); mete(y, golpe(r, barro(r, r.en(680, 980), r.en(0.075, 0.12)), { ms: 0.16, roce: 0.45, roceHz: [900, 7000], roceMs: 4 })); mete(y, sordo(r, r.en(120, 150), 20, 900), 0, 0.28); if (r() < 0.6) mete(y, golpe(r, barro(r, r.en(700, 950), 0.06), { ms: 0.4, roce: 0.4, roceMs: 3 }), r.en(0.05, 0.12), r.en(0.12, 0.3)); return y; }],
  'suelto.tiesto.rompe': [6, -16.5, (r) => {
    const y = hueco(1.0);
    for (let i = 0; i < 4; i++) mete(y, golpe(r, barro(r, r.en(800, 1700), r.en(0.035, 0.06)), { ms: 0.07, roce: 1.5, roceHz: [900, 11000], roceMs: r.en(4, 10) }), i ? r.en(0.002, 0.035) : 0, i ? r.en(0.35, 0.8) : 1);
    mete(y, sordo(r, r.en(100, 130), 26, 1200, 0.9), 0.003, 0.38);
    for (let i = 0; i < 7; i++) botes(r, y, (q) => golpe(q, casco(q), { ms: 0.12, roce: 0.45, roceHz: [1500, 11000], roceMs: 2 }), r.en(0.02, 0.24), r.en(0.07, 0.15), 1 + Math.floor(r() * 4), r.en(0.25, 0.65));
    mete(y, granos(r, 0.8, 1100, 900, 6500, 0.16), 0.015, 0.7);
    return y;
  }],
  'suelto.casco.golpe': [7, -27, (r) => { const y = hueco(0.28); botes(r, y, (q) => golpe(q, casco(q), { ms: 0.12, roce: 0.4, roceHz: [1500, 11000], roceMs: 2 }), 0, r.en(0.04, 0.09), 1 + Math.floor(r() * 3), 1); return y; }],
  'suelto.tierra.golpe': [4, -26, (r) => { const y = hueco(0.4); mete(y, sordo(r, r.en(85, 115), 34, 650, 1.1)); mete(y, granos(r, 0.36, 700, 600, 4200, 0.08), 0.004, 0.55); return y; }],
  'suelto.madera.golpe': [6, -23, (r) => { const y = hueco(0.35), f = r.en(260, 430); mete(y, golpe(r, tabla(r, f), { ms: 0.9, roce: 0.35, roceHz: [400, 5000], roceMs: 5 })); for (let i = 0, n = 1 + Math.floor(r() * 3); i < n; i++) mete(y, golpe(r, tabla(r, f * r.en(1.1, 2)), { ms: 0.6, roce: 0.3, roceHz: [600, 6000], roceMs: 3 }), r.en(0.008, 0.09), r.en(0.2, 0.5)); return y; }],
  'suelto.madera.rompe': [5, -17, (r) => {
    const y = hueco(0.8);
    for (let i = 0, t = 0; i < 5; i++, t += r.en(0.006, 0.05)) { // la tabla se astilla a saltos
      mete(y, golpe(r, [[r.en(900, 1500), 0.02, 1], [r.en(1800, 2600), 0.014, 0.9], [r.en(3200, 4800), 0.009, 0.7]], { ms: 0.1, roce: 1.6, roceHz: [700, 9000], roceMs: r.en(2, 6) }), t, i ? r.en(0.35, 0.95) : 1);
      mete(y, granos(r, 0.05, 1800, 1200, 7000, 0.02), t, 0.6);
    }
    mete(y, golpe(r, tabla(r, r.en(210, 300), 0.08), { ms: 1, roce: 0.3, roceHz: [300, 3000], roceMs: 7 }), 0.002, 0.9);
    for (let i = 0; i < 5; i++) botes(r, y, (q) => golpe(q, tabla(q, q.en(420, 900), 0.045), { ms: 0.5, roce: 0.3, roceHz: [600, 6000], roceMs: 3 }), r.en(0.09, 0.36), r.en(0.06, 0.13), 1 + Math.floor(r() * 3), r.en(0.12, 0.34));
    return y;
  }],
  'suelto.fruta.golpe': [4, -29, (r) => { const y = hueco(0.16); mete(y, sordo(r, r.en(150, 215), 15, 1100, 0.8)); return y; }],
  'suelto.aluminio.golpe': [6, -22, (r) => {
    const y = hueco(0.75), f = r.en(330, 520);
    mete(y, golpe(r, tubo(r, f, r.en(0.22, 0.4)), { ms: 0.09, roce: 0.4, roceHz: [1500, 10000], roceMs: 4 }));
    for (let i = 0, n = 3 + Math.floor(r() * 4); i < n; i++) mete(y, golpe(r, tubo(r, r.en(620, 1700), r.en(0.06, 0.18)), { ms: 0.08, roce: 0.35, roceHz: [2000, 11000], roceMs: 3 }), r.en(0.006, 0.17), r.en(0.2, 0.6)); // listones y remaches que bailan
    return y;
  }],
  'suelto.bombona.golpe': [5, -20, (r) => { const y = hueco(1.3); mete(y, golpe(r, bombona(r, r.en(0.55, 0.95)), { ms: 0.16, roce: 0.35, roceHz: [900, 8000], roceMs: 4 })); mete(y, sordo(r, 105, 36, 420, 0.4), 0, 0.35); return y; }],
  'suelto.bidon.golpe': [5, -19, (r) => { const y = hueco(1.2); mete(y, golpe(r, bidon(r, r.en(0.5, 0.8)), { ms: 0.22, roce: 0.35, roceHz: [700, 7000], roceMs: 6 })); if (r() < 0.5) mete(y, golpe(r, bidon(r, 0.35), { ms: 0.6, roce: 0.25, roceHz: [600, 6000], roceMs: 4 }), r.en(0.05, 0.13), r.en(0.2, 0.4)); return y; }],
  'suelto.plastico.golpe': [3, -23, (r) => { const y = hueco(0.35); mete(y, sordo(r, r.en(140, 175), 30, 1200, 0.7)); mete(y, golpe(r, tabla(r, r.en(520, 700), 0.035), { ms: 0.8, roce: 0.5, roceHz: [900, 5000], roceMs: 5 }), 0.001, 0.7); return y; }],
  'suelto.rueda.metal': [1, -27, (r) => {
    const y = hueco(2.4), vueltas = 4; // cuatro vueltas por bucle: la abolladura suena siempre en el mismo sitio
    for (let k = 0; k < vueltas; k++) for (const [fase, g] of [[0.02, 0.5], [0.31, 0.22], [0.58, 0.32]]) mete(y, golpe(r, bombona(r, 0.3), { ms: 1.1, roce: 0.2, roceMs: 4 }), ((k + fase) / vueltas) * 2.4 + r.en(0, 0.012), g * r.en(0.7, 1), true);
    for (let i = 0; i < 520; i++) mete(y, golpe(r, bombona(r, 0.12), { ms: r.en(0.6, 1.6), roce: 0.5, roceHz: [400, 5000], roceMs: 2 }), r.en(0, 2.399), 0.09 * r() ** 2, true);
    return y;
  }, true],
  'suelto.rueda.barro': [1, -29, (r) => {
    const y = hueco(2.0);
    for (let k = 0; k < 5; k++) for (const [fase, g] of [[0.05, 0.4], [0.4, 0.25], [0.7, 0.3]]) mete(y, golpe(r, barro(r, 760, 0.05), { ms: 0.9, roce: 0.4, roceMs: 4 }), ((k + fase) / 5) * 2 + r.en(0, 0.02), g * r.en(0.6, 1), true);
    for (let i = 0; i < 480; i++) mete(y, golpe(r, barro(r, r.en(650, 1100), 0.03), { ms: r.en(0.4, 1.2), roce: 0.8, roceHz: [500, 6000], roceMs: 2 }), r.en(0, 1.999), 0.13 * r() ** 2, true);
    return y;
  }, true],
  'suelto.arrastra.aluminio': [1, -26, (r) => {
    const y = hueco(1.8); // la pata agarra y suelta: ráfagas de tirones, no un pitido
    for (let t = 0; t < 1.8; t += r.en(0.006, 0.02)) mete(y, golpe(r, tubo(r, r.en(420, 640), 0.05), { ms: 0.35, roce: 1.2, roceHz: [900, 7500], roceMs: 3 }), t % 1.799, 0.25 * r() * (0.55 + 0.45 * Math.sin(TAU * t / 0.45 + 1)), true);
    mete(y, banda(ruidoVuelta(r, 1.8), 1100, 5200), 0, 0.12);
    return y;
  }, true],
  'suelto.arrastra.madera': [1, -27, (r) => {
    const y = hueco(1.8);
    for (let t = 0; t < 1.8; t += r.en(0.008, 0.028)) mete(y, golpe(r, tabla(r, r.en(230, 420), 0.04), { ms: 1, roce: 1, roceHz: [350, 3800], roceMs: 5 }), t % 1.799, 0.3 * r() * (0.6 + 0.4 * Math.sin(TAU * t / 0.6)), true);
    mete(y, banda(ruidoVuelta(r, 1.8), 350, 2600), 0, 0.14);
    return y;
  }, true],
};
/** Ruido cuyo final empalma con su principio (se cruzan los últimos 80 ms). */
function ruidoVuelta(r, dur) {
  const n = Math.ceil(dur * SR), x = 0.08 * SR, y = new Float64Array(n), z = Float64Array.from({ length: n + x }, () => r.n() * 0.3);
  for (let i = 0; i < n; i++) y[i] = i < x ? z[i] * Math.sqrt(i / x) + z[n + i] * Math.sqrt(1 - i / x) : z[i];
  return y;
}

// --- medida y archivo ----------------------------------------------------------------------------------------------------------------
/** Sonoridad máxima en ventanas de `ms`, con la ponderación K de BS.1770. */
export function sonoridad(x, ms = 50) {
  const k = bic(bic(x, 'hs', 1681.97, 0.7072, 4), 'hp', 38.135, 0.5003), n = Math.round(ms * SR / 1000), z = new Float64Array(Math.max(k.length, n) + n);
  z.set(k);
  let s = 0, m = 0;
  for (let i = 0; i < z.length; i++) { s += z[i] ** 2; if (i >= n) s -= z[i - n] ** 2; if (s > m) m = s; }
  return -0.691 + 10 * Math.log10(m / n + 1e-12);
}
function wav(f, x) {
  const b = Buffer.alloc(44 + x.length * 2);
  b.write('RIFF', 0); b.writeUInt32LE(36 + x.length * 2, 4); b.write('WAVEfmt ', 8); b.writeUInt32LE(16, 16); b.writeUInt16LE(1, 20); b.writeUInt16LE(1, 22);
  b.writeUInt32LE(SR, 24); b.writeUInt32LE(SR * 2, 28); b.writeUInt16LE(2, 32); b.writeUInt16LE(16, 34); b.write('data', 36); b.writeUInt32LE(x.length * 2, 40);
  const r = azar('trama');
  for (let i = 0; i < x.length; i++) b.writeInt16LE(Math.max(-32768, Math.min(32767, Math.round(x[i] * 32767 + (r() - r()) * 0.5))), 44 + i * 2);
  writeFileSync(f, b);
}

if (salida) {
  mkdirSync(salida, { recursive: true });
  const man = {};
  let total = 0;
  for (const [nombre, [variantes, objetivo, haz, bucle = false]] of Object.entries(S)) {
    if (solo && !solo.test(nombre)) continue;
    const e = (man[nombre] = { files: [], dur: [], cat: 'sueltos', loop: bucle, ch: 1 });
    for (let v = 0; v < variantes; v++) {
      let x = haz(azar(`${nombre}#${v}`));
      if (!bucle) { x = bic(x, 'hp', 45); let f = x.length; while (f > 1 && Math.abs(x[f - 1]) < 3e-4) f--; x = x.slice(0, Math.min(x.length, f + 480)); for (let i = 1; i <= 480 && i <= x.length; i++) x[x.length - i] *= i / 480; }
      const g = db(objetivo - sonoridad(x, bucle ? 400 : 50)), tope = db(-1.5);
      let pico = 0;
      for (let i = 0; i < x.length; i++) { x[i] *= g; pico = Math.max(pico, Math.abs(x[i])); }
      if (pico > tope) for (let i = 0; i < x.length; i++) { const a = Math.abs(x[i]), c = tope * 0.7; if (a > c) x[i] = Math.sign(x[i]) * (c + (tope - c) * Math.tanh((a - c) / (tope - c))); } // rodilla suave, solo en la punta
      const base = `${nombre.replaceAll('.', '_')}${variantes > 1 ? `_${v + 1}` : ''}`, w = join(salida, `${base}.wav`), o = join(salida, `${base}.ogg`);
      wav(w, x);
      execFileSync('oggenc', ['-Q', '-q', bucle ? '4' : '5', '-o', o, w]);
      if (!process.env.GUARDA_WAV) unlinkSync(w);
      const kb = statSync(o).size / 1024;
      total += kb;
      e.files.push(`sueltos/${base}.ogg`);
      e.dur.push(+(x.length / SR).toFixed(3));
      console.log(`${base.padEnd(30)} ${(x.length / SR).toFixed(2)} s  pico ${(20 * Math.log10(Math.min(pico, tope))).toFixed(1)}${pico > tope ? '*' : ' '}  50 ms ${sonoridad(x).toFixed(1)} LUFS  ${kb.toFixed(1)} KB`);
    }
  }
  if (!solo) writeFileSync(manifiesto, `// Escrito por tools/audio/sueltos.mjs: no se toca a mano.\nexport const ARCHIVOS = ${JSON.stringify(man)};\n`);
  console.log(`${Object.values(man).reduce((n, e) => n + e.files.length, 0)} archivos, ${total.toFixed(0)} KB`);
}
