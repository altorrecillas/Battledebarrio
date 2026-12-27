// Teclas y botones del mando que salen en pantalla. Dibujos propios en SVG, con letras de trazo (no dependen de ninguna fuente).
//   tecla('reload')          → HTML con «R» o con el botón que recarga en el mando, según lo que se esté usando y el esquema elegido
//   tecla('holdBreath', { texto: 'SHIFT', clase: 'x' })   texto: el que se enseña con teclado
//   boton('PadA')            → el dibujo de un botón suelto; además de los códigos de Mando.js: PadL y PadR (palancas), PadCruz (cruceta entera)
//   alCambiarGlifos(fn)      → fn() cuando cambian de dibujo; devuelve función para quitarla
// Todo lo que lleve data-tecla o data-boton y esté en el documento se repinta solo al cambiar de aparato, de esquema o de mando.
import { KEYMAP } from '../config.js';

const TINTA = '#ece7dc', FONDO = '#101315', ORO = '#f2b33d';

// Letras en una caja de 10×14 centrada en el origen
const LETRA = {
  A: 'M-5 7L0-7L5 7M-3.2 2.6H3.2',
  B: 'M-4-7V7H.6A3.7 3.7 0 0 0 .6-.4H-4M.2-.4A3.3 3.3 0 0 0 .2-7H-4',
  X: 'M-4.6-7L4.6 7M4.6-7L-4.6 7',
  Y: 'M-4.8-7L0 .6L4.8-7M0 .6V7',
  L: 'M-3.2-7V7H4',
  R: 'M-4 7V-7H.4A3.7 3.7 0 0 1 .4 .4H-4M.6 .4L4.6 7',
  T: 'M-4.8-7H4.8M0-7V7',
  1: 'M-3-4.2L.8-7V7',
  2: 'M-3.9-3.4A3.9 3.7 0 0 1 3.7-2.6C3.4 .6-3.9 3.6-3.9 7H4.2',
  // formas de la familia «ps»
  aspa: 'M-5.6-5.6L5.6 5.6M5.6-5.6L-5.6 5.6',
  aro: 'M6.3 0A6.3 6.3 0 1 1-6.3 0A6.3 6.3 0 1 1 6.3 0Z',
  cuadro: 'M-5.6-5.6H5.6V5.6H-5.6Z',
  pico: 'M0-6.6L6.6 4.8H-6.6Z',
};
const trazo = (d, x, y, k, color, g = 2.7) => `<path transform="translate(${x} ${y}) scale(${k})" d="${d}" fill="none" stroke="${color}" stroke-width="${g}" stroke-linecap="round" stroke-linejoin="round"/>`;
const forma = (d, resto = '') => `<path d="${d}" fill="${FONDO}" stroke="${TINTA}" stroke-width="2" stroke-linejoin="round"${resto}/>`;
const svg = (ancho, nombre, dentro) => `<svg class="glifo" viewBox="0 0 ${ancho} 32" style="--gl-p:${ancho / 32}" role="img" aria-label="${nombre}">${dentro}</svg>`;

const cara = (letra, color, k = 1.2) => `<circle cx="16" cy="16" r="14.6" fill="${FONDO}" stroke="${color}" stroke-width="2.2"/>${trazo(LETRA[letra], 16, 16, k, color)}`;
const CARAS = {
  xbox: { PadA: ['A', '#93d17c'], PadB: ['B', '#ff8070'], PadX: ['X', '#8fb2ff'], PadY: ['Y', '#f4c550'] },
  ps: { PadA: ['aspa', '#a9bcff'], PadB: ['aro', '#ff8f84'], PadX: ['cuadro', '#eba6da'], PadY: ['pico', '#84d8b6'] },
};
const NOMBRE = {
  xbox: { PadA: 'A', PadB: 'B', PadX: 'X', PadY: 'Y', PadLB: 'LB', PadRB: 'RB', PadLT: 'LT', PadRT: 'RT', PadLS: 'Pulsar la palanca izquierda', PadRS: 'Pulsar la palanca derecha', PadView: 'Vista', PadMenu: 'Menú' },
  ps: { PadA: 'Equis', PadB: 'Círculo', PadX: 'Cuadrado', PadY: 'Triángulo', PadLB: 'L1', PadRB: 'R1', PadLT: 'L2', PadRT: 'R2', PadLS: 'L3', PadRS: 'R3', PadView: 'Crear', PadMenu: 'Opciones' },
  comun: { PadUp: 'Cruceta arriba', PadDown: 'Cruceta abajo', PadLeft: 'Cruceta izquierda', PadRight: 'Cruceta derecha', PadCruz: 'Cruceta', PadL: 'Palanca izquierda', PadR: 'Palanca derecha' },
};

// Hombros: el botón es una tira con la esquina de fuera redondeada; el gatillo, más alto y con la caída del dedo
const hombro = (izq, dos) => `<g${izq ? '' : ' transform="translate(44 0) scale(-1 1)"'}>${forma('M2 23V17C2 9 8 5 16 5H38A4 4 0 0 1 42 9V23A4 4 0 0 1 38 27H6A4 4 0 0 1 2 23Z')}</g>${trazo(LETRA[izq ? 'L' : 'R'], 15.5, 16, 0.95, TINTA, 3)}${trazo(LETRA[dos], 29.5, 16, 0.95, TINTA, 3)}`;
const gatillo = (izq, dos) => `<g${izq ? '' : ' transform="translate(40 0) scale(-1 1)"'}>${forma('M2 26V19C2 8 9 1.5 21 1.5H33A5 5 0 0 1 38 6.5V26A4.5 4.5 0 0 1 33.5 30.5H6.5A4.5 4.5 0 0 1 2 26Z')}</g>${trazo(LETRA[izq ? 'L' : 'R'], izq ? 14 : 13, 17.5, 0.98, TINTA, 3)}${trazo(LETRA[dos], izq ? 27.5 : 26.5, 17.5, 0.98, TINTA, 3)}`;

const palanca = (l) => `<circle cx="16" cy="16" r="14.6" fill="${FONDO}" stroke="${TINTA}" stroke-width="2"/>${trazo(LETRA[l], 16, 16, 0.86, TINTA, 3.1)}<path d="M16 3.2L18.6 6.6H13.4ZM16 28.8L13.4 25.4H18.6ZM3.2 16L6.6 13.4V18.6ZM28.8 16L25.4 18.6V13.4Z" fill="${ORO}"/>`;
const pulsar = (l) => `<circle cx="16" cy="19.4" r="11.6" fill="${FONDO}" stroke="${TINTA}" stroke-width="2"/>${trazo(LETRA[l], 16, 19.4, 0.94, TINTA, 3)}<path d="M9.6 .6H22.4L16 7.4Z" fill="${ORO}" stroke="${FONDO}" stroke-width="1"/>`;

const CRUZ = 'M11 2.5A1.5 1.5 0 0 1 12.5 1H19.5A1.5 1.5 0 0 1 21 2.5V11H29.5A1.5 1.5 0 0 1 31 12.5V19.5A1.5 1.5 0 0 1 29.5 21H21V29.5A1.5 1.5 0 0 1 19.5 31H12.5A1.5 1.5 0 0 1 11 29.5V21H2.5A1.5 1.5 0 0 1 1 19.5V12.5A1.5 1.5 0 0 1 2.5 11H11Z';
const cruceta = (giro) => `${forma(CRUZ)}${giro == null ? '' : `<path transform="rotate(${giro} 16 16)" d="M12.4 2.4H19.6V11.4L16 15.4L12.4 11.4Z" fill="${ORO}"/>`}`;

const redondo = (d, extra = '') => `<circle cx="16" cy="16" r="14.6" fill="${FONDO}" stroke="${TINTA}" stroke-width="2"/>${extra}<path d="${d}" fill="none" stroke="${TINTA}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>`;
const RAYAS = 'M9.4 10.8H22.6M9.4 16H22.6M9.4 21.2H22.6';

/** Dibujo de un botón del mando. */
export function boton(cod) {
  const ps = familia() === 'ps', f = ps ? 'ps' : 'xbox';
  const nombre = NOMBRE[f][cod] || NOMBRE.comun[cod] || cod;
  switch (cod) {
    case 'PadA': case 'PadB': case 'PadX': case 'PadY': return svg(32, nombre, cara(...CARAS[f][cod]));
    case 'PadLB': case 'PadRB': return svg(44, nombre, hombro(cod === 'PadLB', ps ? 1 : 'B'));
    case 'PadLT': case 'PadRT': return svg(40, nombre, gatillo(cod === 'PadLT', ps ? 2 : 'T'));
    case 'PadL': case 'PadR': return svg(32, nombre, palanca(cod.slice(3)));
    case 'PadLS': case 'PadRS': return svg(32, nombre, pulsar(cod[3]));
    case 'PadUp': return svg(32, nombre, cruceta(0));
    case 'PadRight': return svg(32, nombre, cruceta(90));
    case 'PadDown': return svg(32, nombre, cruceta(180));
    case 'PadLeft': return svg(32, nombre, cruceta(270));
    case 'PadCruz': return svg(32, nombre, cruceta(null));
    case 'PadView': return svg(32, nombre, ps ? redondo('M9.6 11.4L12.6 18.4M16 9.4V17.4M22.4 11.4L19.4 18.4') : redondo('M8.6 9.4H18V16.6H8.6Z', '') + `<path d="M13.6 14.4H23.4V22.6H13.6Z" fill="${FONDO}" stroke="${TINTA}" stroke-width="2.6" stroke-linejoin="round"/>`);
    case 'PadMenu': return svg(32, nombre, redondo(RAYAS));
    default: return '';
  }
}

const TECLA = {
  Mouse0: 'CLIC IZQ.', Mouse1: 'RUEDA', Mouse2: 'CLIC DCHO.', ShiftLeft: 'MAYÚS', ShiftRight: 'MAYÚS DCHA.', ControlLeft: 'CTRL', Space: 'ESPACIO',
  Escape: 'ESC', Tab: 'TAB', ArrowUp: '↑', ArrowDown: '↓', ArrowLeft: '←', ArrowRight: '→',
};
/** Nombre de una tecla o de un botón del ratón. */
export const nombreTecla = (cod) => (!cod ? '—' : TECLA[cod] || cod.replace(/^(Key|Digit)/, ''));

let mando = null, conMando = false, firma = '';
const buses = new WeakSet(), oyentes = new Set();
const familia = () => mando?.familia || 'xbox';
const zurdo = () => !!mando?.ajustes?.zurdo;

/** Código del botón que hace una acción con el esquema elegido, o null. */
export function botonDe(accion) {
  if (accion === 'mover') return zurdo() ? 'PadR' : 'PadL';
  if (accion === 'mirar') return zurdo() ? 'PadL' : 'PadR';
  return KEYMAP[accion]?.find((c) => c.startsWith('Pad')) || null;
}

const deTeclado = (accion) => (accion === 'mover' ? 'W A S D' : accion === 'mirar' ? 'RATÓN' : nombreTecla(KEYMAP[accion]?.find((c) => !c.startsWith('Pad'))));

/** true si lo que se enseña ahora son botones del mando. */
export const glifosDeMando = () => conMando;

export function tecla(accion, { texto = '', clase = '' } = {}) {
  const b = conMando && botonDe(accion);
  return `<kbd class="tecla${b ? ' con-mando' : ''}${clase ? ` ${clase}` : ''}" data-tecla="${accion}"${texto ? ` data-texto="${texto}"` : ''}>${b ? boton(b) : texto || deTeclado(accion)}</kbd>`;
}

export function alCambiarGlifos(fn) {
  oyentes.add(fn);
  return () => oyentes.delete(fn);
}

function repinta() {
  let f = `${conMando}|${familia()}|${zurdo()}`;
  for (const a in KEYMAP) f += `|${botonDe(a)}`;
  if (f === firma) return;
  firma = f;
  for (const k of document.querySelectorAll('[data-tecla]')) {
    const b = conMando && botonDe(k.dataset.tecla);
    k.classList.toggle('con-mando', !!b);
    if (b) k.innerHTML = boton(b);
    else k.textContent = k.dataset.texto || deTeclado(k.dataset.tecla);
  }
  for (const k of document.querySelectorAll('[data-boton]')) k.innerHTML = boton(k.dataset.boton);
  for (const fn of oyentes) fn();
}

/** Une los dibujos al mando y al bus. Se puede llamar las veces que haga falta. */
export function enlazaGlifos({ mando: m, bus }) {
  if (m) { mando = m; conMando = !!m.activo; }
  if (bus && !buses.has(bus)) {
    buses.add(bus);
    bus.on('input:dispositivo', (e) => { conMando = e?.tipo === 'mando'; repinta(); });
    for (const t of ['mando:conectado', 'mando:desconectado', 'mando:ajustes']) bus.on(t, repinta);
  }
  repinta();
}
