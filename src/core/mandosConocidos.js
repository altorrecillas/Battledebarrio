// Qué botón es cada cual en los mandos que el navegador entrega sin ordenar (mapping distinto de «standard»). Solo números: se prueba sin navegador.
//
// Un mapa dice de dónde sale cada control del juego: { PadA: C, …, PadRight: C, lx: C, ly: C, rx: C, ry: C }. lx y rx: palanca hacia la derecha; ly y ry: hacia arriba.
// C es uno de estos:
//   { b: 3 }                      el botón 3
//   { a: 5, s: 1, reposo: -1 }    el eje 5 hacia +1 (s: -1, hacia −1). reposo: lo que marca sin tocarlo; los gatillos que son ejes descansan en −1
//   { b: 6, medio: true }         una palanca que llega como botón: 0,5 es el centro
//   { a: 9, s, reposo: 3.29, v }  cruceta entera en un solo eje, que en reposo se sale de −1..1: vale cuando marca v
export const CODIGOS = ['PadA', 'PadB', 'PadX', 'PadY', 'PadLB', 'PadRB', 'PadLT', 'PadRT', 'PadView', 'PadMenu', 'PadLS', 'PadRS', 'PadUp', 'PadDown', 'PadLeft', 'PadRight'];
export const PALANCAS = ['lx', 'ly', 'rx', 'ry'];
const LT = 6, RT = 7;
export const esGatillo = (i) => i === LT || i === RT;

const ab = (a, s = 1, reposo = 0) => ({ a, s, reposo });
/** b: número de botón de cada código, en orden (−1, no lo tiene) · ejes: [lx, ly, rx, ry] · lt, rt: ejes de los gatillos · cruz: [horizontal, vertical] */
function tabla(b, [lx, ly, rx, ry], { lt = -1, rt = -1, cruz = null } = {}) {
  const m = { lx: ab(lx), ly: ab(ly, -1), rx: ab(rx), ry: ab(ry, -1) };
  b.forEach((n, i) => { if (n >= 0) m[CODIGOS[i]] = { b: n }; });
  if (lt >= 0) m.PadLT = ab(lt, 1, -1);
  if (rt >= 0) m.PadRT = ab(rt, 1, -1);
  if (cruz) Object.assign(m, { PadLeft: ab(cruz[0], -1), PadRight: ab(cruz[0], 1), PadUp: ab(cruz[1], -1), PadDown: ab(cruz[1], 1) });
  return m;
}

//                         A  B  X  Y  LB RB LT  RT  View Menu LS RS  ↑   ↓   ←   →
export const ESTANDAR = tabla([0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15], [0, 1, 2, 3]);

// Lo que da Linux tal cual: los botones y los ejes, por orden de código del núcleo (linux/input-event-codes.h)
const T = {
  // controlador xpad (cable y receptor inalámbrico) y los que lo imitan
  xpad: tabla([0, 1, 2, 3, 4, 5, -1, -1, 6, 7, 9, 10], [0, 1, 3, 4], { lt: 2, rt: 5, cruz: [6, 7] }),
  // el mismo con la cruceta en botones (receptor de los de 360)
  xpadBotones: tabla([0, 1, 2, 3, 4, 5, -1, -1, 6, 7, 9, 10, 13, 14, 11, 12], [0, 1, 3, 4], { lt: 2, rt: 5 }),
  // Xbox por Bluetooth: quedan huecos (C, Z, TL2, TR2 no existen), la palanca derecha va en Z/RZ y los gatillos en GAS (derecho) y BRAKE (izquierdo)
  xboxBt: tabla([0, 1, 3, 4, 6, 7, -1, -1, 10, 11, 13, 14], [0, 1, 2, 3], { lt: 5, rt: 4, cruz: [6, 7] }),
  // One S y primeras Elite 2 por Bluetooth: igual, pero «Vista» llega como tecla suelta y va al final
  xboxBtClasico: tabla([0, 1, 3, 4, 6, 7, -1, -1, 16, 11, 13, 14], [0, 1, 2, 3], { lt: 5, rt: 4, cruz: [6, 7] }),
  // y con más de ocho ejes hay uno de más antes de los gatillos
  xboxBtMas: tabla([0, 1, 3, 4, 6, 7, -1, -1, 16, 11, 13, 14], [0, 1, 2, 3], { lt: 6, rt: 5, cruz: [7, 8] }),
  // Xbox por Bluetooth con los primeros programas internos: sin huecos y sin botón de guía entre medias
  xboxBtViejo: tabla([0, 1, 2, 3, 4, 5, -1, -1, 6, 7, 8, 9], [0, 1, 3, 4], { lt: 2, rt: 5, cruz: [6, 7] }),
  // Firefox en Linux dice «standard» con los Xbox por Bluetooth, pero la palanca derecha le sale como los botones 6 y 7, y los gatillos como ejes
  firefoxBt: { ...tabla([0, 1, 2, 3, 4, 5, -1, -1, 8, 9, 10, 11, 12, 13, 14, 15], [0, 1, 2, 3], { lt: 7, rt: 6 }), rx: { b: 6, medio: true }, ry: { b: 7, medio: true, s: -1 } },
  // PlayStation 4 y 5 con el controlador del núcleo: el triángulo va antes que el cuadrado
  ps: tabla([0, 1, 3, 2, 4, 5, -1, -1, 8, 9, 11, 12], [0, 1, 3, 4], { lt: 2, rt: 5, cruz: [6, 7] }),
  // los mismos sin controlador propio
  psGenerico: tabla([1, 2, 0, 3, 4, 5, -1, -1, 8, 9, 10, 11], [0, 1, 2, 5], { lt: 3, rt: 4, cruz: [6, 7] }),
};

/** { fab, prod, nombre } a partir del identificador, en el formato de Chrome y en el de Firefox. */
export function identifica(id = '') {
  const c = /Vendor:\s*([0-9a-f]{4})\s+Product:\s*([0-9a-f]{4})/i.exec(id), f = /^([0-9a-f]{1,4})-([0-9a-f]{1,4})-(.*)$/i.exec(id);
  const nombre = (f ? f[3] : id.replace(/\s*\((?:STANDARD GAMEPAD|Vendor:|XInput)[^)]*\)?.*$/i, '')).trim();
  const h = (s) => (s ? s.toLowerCase().padStart(4, '0') : '');
  return { fab: h(c?.[1] ?? f?.[1]), prod: h(c?.[2] ?? f?.[2]), nombre };
}

export function familiaDe(id) {
  const { fab, nombre } = identifica(id);
  if (fab === '054c' || /dualsense|dualshock|playstation|\bps[345]\b/i.test(nombre)) return 'ps';
  return fab === '045e' || /x-?box|xinput|x360/i.test(id) ? 'xbox' : 'otro';
}

export function nombreCorto(id) {
  const { prod, nombre } = identifica(id), fam = familiaDe(id);
  if (fam === 'ps') return /^0(ce6|df2)$/.test(prod) || /dualsense/i.test(nombre) ? 'DualSense' : /^(05c4|09cc|0ba0)$/.test(prod) || /dualshock/i.test(nombre) ? 'DualShock 4' : 'Mando de PlayStation';
  if (fam === 'xbox') return /360/.test(id) ? 'Mando de Xbox 360' : /elite/i.test(id) || /^(02e3|0b00|0b05|0b22)$/.test(prod) ? 'Mando de Xbox Elite' : 'Mando de Xbox';
  const n = nombre.replace(/\s+/g, ' ');
  return !n ? 'Mando' : n.length > 28 ? `${n.slice(0, 27).trim()}…` : n;
}

/** Qué ejes descansan en −1 (gatillos), escrito «2,5». ejes: lo que marcan recién conectado. */
export const gatillosEn = (ejes) => ejes.map((v, i) => (i > 1 && v < -0.98 ? i : -1)).filter((i) => i >= 0).join();

/** Mandos de desconocidos: lo más corriente según cuántos botones y ejes trae. */
function supuesta(nb, ejes) {
  const na = ejes.length, g = gatillosEn(ejes);
  if (na >= 6 && g === '2,5') return na >= 8 ? (nb >= 13 ? T.ps : T.xpad) : T.xpadBotones;
  if (na >= 6 && g === '4,5') return nb >= 13 ? T.xboxBt : tabla([0, 1, 2, 3, 4, 5, -1, -1, 6, 7, 8, 9], [0, 1, 2, 3], { lt: 5, rt: 4, cruz: na >= 8 ? [6, 7] : null });
  const solo = ejes.findIndex((v) => Math.abs(v) > 1.05); // cruceta en un eje: en reposo se sale
  const cruz = solo < 0 && na >= 6 && nb < 16 ? [na - 2, na - 1] : null, der = na >= 7 ? [3, 4] : [2, 3];
  const m = tabla(CODIGOS.map((_, i) => (i < nb && (i < 12 || nb >= 16) ? i : -1)), [0, 1, ...der], { cruz });
  if (solo > 1) ['PadUp', 'PadRight', 'PadDown', 'PadLeft'].forEach((c, k) => { m[c] = { a: solo, s: k > 1 ? 1 : -1, reposo: ejes[solo], v: -1 + (k * 4) / 7 }; });
  return m;
}

/**
 * Traducción de un mando recién visto: { tipo, tabla, mapa }.
 * tipo: 'estandar' (ya lo ordena el navegador), 'conocida' (está en las tablas de arriba) o 'supuesta' (a ojo: hay que decirlo)
 */
export function traduce({ id, mapping, nb, ejes, botones = [] }) {
  const { prod } = identifica(id);
  if (mapping === 'standard' && /^045e-/i.test(id) && ejes.length >= 8 && (/^(02fd|0b05|0b13|0b2[0-2])$/.test(prod) || (Math.abs(botones[6] - 0.5) < 0.1 && Math.abs(botones[7] - 0.5) < 0.1))) {
    return { tipo: 'conocida', tabla: 'firefoxBt', mapa: T.firefoxBt };
  }
  if (mapping === 'standard') return { tipo: 'estandar', tabla: 'estándar', mapa: ESTANDAR };
  const na = ejes.length, fam = nb < 10 ? '' : familiaDe(id), g = gatillosEn(ejes); // con menos botones no es un mando: hay receptores de teclado y ratón del mismo fabricante
  let t = null;
  if (fam === 'xbox') {
    // los ejes que descansan en −1 no engañan; si aún no se sabe (el navegador da 0 hasta que se tocan), por el modelo y el número de botones
    const bt = prod === '02fd' || prod === '0b05' ? (na > 8 ? 'xboxBtMas' : nb > 16 ? 'xboxBtClasico' : 'xboxBt') : 'xboxBt', cable = nb <= 10 || prod === '02e0' ? 'xboxBtViejo' : 'xpad';
    if (na >= 8) t = g.startsWith('4') ? bt : g.startsWith('2') ? cable : nb >= 13 ? bt : cable;
    else if (na >= 6 && nb >= 15) t = 'xpadBotones';
  } else if (fam === 'ps' && na >= 8) t = nb >= 14 ? 'psGenerico' : 'ps';
  if (t) return { tipo: 'conocida', tabla: t, mapa: T[t] };
  return { tipo: 'supuesta', tabla: 'supuesta', mapa: supuesta(nb, ejes) };
}

/** Lo asignado a mano, encima de lo que se suponía: un control que el jugador ha dado a un botón deja de valer para el otro. */
export function conAsignacion(mapa, suyo) {
  const firma = (c) => (c.b !== undefined ? `b${c.b}` : `a${c.a}${c.v !== undefined ? c.v.toFixed(2) : c.s}`);
  const usados = new Set(Object.values(suyo).filter(Boolean).map(firma)), m = {};
  for (const k in mapa) if (!usados.has(firma(mapa[k]))) m[k] = mapa[k];
  return Object.assign(m, Object.fromEntries(Object.entries(suyo).filter(([, c]) => c)));
}

/** Botón: cuánto está pulsado (0..1). */
export function valorBoton(c, botones, ejes) {
  if (!c) return 0;
  if (c.b !== undefined) return botones[c.b] || 0;
  const v = ejes[c.a];
  if (v === undefined) return 0;
  if (c.v !== undefined) { // cruceta en un eje: ocho posiciones, y las diagonales cuentan para las dos
    if (Math.abs(v) > 1.05) return 0;
    let d = Math.abs(v - c.v);
    if (d > 8 / 7) d = 16 / 7 - d;
    return d < 0.36 ? 1 : 0;
  }
  const reposo = c.reposo || 0, tramo = c.s > 0 ? 1 - reposo : 1 + reposo;
  return tramo > 0.1 ? Math.min(1, Math.max(0, ((v - reposo) * c.s) / tramo)) : 0;
}

/** Palanca: −1..1. También vale un botón (mandos con la palanca en botones). */
export function valorEje(c, botones, ejes) {
  if (!c) return 0;
  if (c.b !== undefined) return c.medio ? ((botones[c.b] ?? 0.5) * 2 - 1) * (c.s || 1) : botones[c.b] || 0;
  const v = ejes[c.a];
  return v === undefined || Math.abs(v) > 1.05 ? 0 : Math.min(1, Math.max(-1, v * c.s));
}

const FILO = 0.04; // casi ninguna palanca llega a 1 en las diagonales: el tope se da un poco antes
/** Zona muerta redonda: por debajo de z, nada; desde ahí hasta el tope se reparte de 0 a 1. Escribe en `o` y devuelve la fuerza. */
export function zonaMuerta(x, y, z, o) {
  const m = Math.hypot(x, y);
  if (!(m > z)) { o.x = o.y = 0; return 0; }
  const k = Math.min(1, (m - z) / Math.max(0.05, 1 - FILO - z));
  o.x = (x / m) * k;
  o.y = (y / m) * k;
  return k;
}

/** Respuesta de la mirada: la progresiva da finura cerca del centro sin perder velocidad en el tope. */
export const curva = (m, tipo) => (tipo === 'lineal' ? m : m ** 1.8);
