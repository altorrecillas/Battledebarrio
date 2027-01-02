// Descarga de un archivo del juego, con reintentos y con almacén propio. Un mapa son cientos de archivos: si uno se cortaba (la red del
// móvil, el wifi que cambia de punto, la caché del navegador sin sitio en el disco), el mapa entero no cargaba.
//
// Aquí está la lista de archivos de esta versión, el hilo que los trae y la cuenta de lo que falta. El trabajo lo hace almacen.js.
import { creaAlmacen } from './almacen.js';

const BASE = import.meta.env?.BASE_URL || '/';
const PARAMS = new URLSearchParams(globalThis.location?.search || '');

/** La lista va dentro del programa (vite.config.js): es siempre la de esta versión. No la hay en desarrollo ni en las pruebas sin navegador. */
const LISTA = typeof __BDB_HUELLAS__ === 'string' ? leeLista(__BDB_HUELLAS__) : null;
function leeLista(texto) {
  const [cab, ...lineas] = texto.split('\n'), [edicion, ...mapas] = cab.split(' ');
  const archivos = new Map();
  let dir = '';
  for (const l of lineas) {
    if (l.endsWith('/')) { dir = l; continue; }
    const [nombre, z, h, m] = l.split(' ');
    archivos.set(dir + nombre, { z: parseInt(z, 36), h, m: parseInt(m, 36) }); // m: qué mapas lo piden, un bit por mapa
  }
  return { edicion: Number(edicion), mapas, archivos };
}
const ficha = (url) => LISTA?.archivos.get(url.slice(BASE.length).split('?')[0].replace(/[^/]+\/\.\.\//g, '')); // las rocas nombran texturas del suelo («../textures/…»)

/** ¿Está el archivo en esta versión? false: no se sabe (hay que preguntar). */
export const publicado = (url) => !!ficha(url);

const espera = new Map(); // n.º → { p, ok, mal }
const cuenta = { faltan: new Map(), llegados: 0 }; // huella → tamaño, de lo que la carga en curso trae de la red
let tiene = null; // huellas guardadas al abrir el juego
let hilo = null, aqui = null, turno = 0;

let abre;
const abierto = new Promise((r) => { abre = r; });
const avisa = (m) => {
  if (m.tiene && !tiene) { tiene = new Set(m.tiene); for (const h of tiene) cuenta.faltan.delete(h); abre(); }
  if (m.guardado) { tiene.add(m.guardado); if (m.fondo) cuenta.faltan.delete(m.guardado); }
  if (m.bytes) cuenta.llegados += m.bytes;
  if (m.otraVersion) { otra = true; siOtra?.(); }
};

let otra = false, siOtra = null;
/** `fn` se llama si los archivos que da el servidor ya son de otra versión del juego. */
export function siHayOtraVersion(fn) { siOtra = fn; if (otra) fn(); }
/** Cuál es esta: la hora en que se compiló. */
export const EDICION = LISTA?.edicion ?? 0;

/** Sin hilo aparte: se hace en el del juego. */
function enEsteHilo() {
  if (aqui) return;
  hilo?.terminate();
  hilo = null;
  aqui = creaAlmacen(PARAMS.get('almacen') === '0' ? null : paraElHilo(), avisa);
  for (const [n, e] of espera) { espera.delete(n); encarga(e.p).then(e.ok, e.mal); }
}
const paraElHilo = () => LISTA && { edicion: LISTA.edicion, vivas: new Set([...LISTA.archivos.values()].map((f) => f.h)) };

function arranca() {
  if (hilo || aqui) return;
  if (!LISTA || typeof Worker === 'undefined' || PARAMS.has('almacen')) { enEsteHilo(); return; } // ?almacen=0 sin almacén · =1 sin hilo aparte
  try {
    hilo = new Worker(new URL('./almacen.worker.js', import.meta.url), { type: 'module' });
    hilo.onerror = (e) => { e.preventDefault?.(); console.warn('[descarga] sin hilo aparte:', e.message || 'no arranca'); enEsteHilo(); };
    hilo.onmessage = ({ data }) => {
      const e = espera.get(data.n);
      if (!e) { avisa(data); return; }
      espera.delete(data.n);
      if (data.error) e.mal(Object.assign(new Error(data.error.message), data.error)); else e.ok(data.datos);
    };
    hilo.postMessage({ lista: paraElHilo() });
    // si en unos segundos no contesta (y no es que este hilo estuviera ocupado), se deja
    setTimeout(() => { setTimeout(() => { if (!tiene) enEsteHilo(); }, 500); }, 9000);
  } catch { enEsteHilo(); }
}
if (LISTA) arranca(); // cuanto antes: el mapa se pide enseguida

async function encarga(p) {
  if (hilo) return new Promise((ok, mal) => { espera.set(++turno, { p, ok, mal }); hilo.postMessage({ n: turno, p }); });
  const { bytes, tipo } = await aqui.trae(p);
  return p.blob ? new Blob([bytes], { type: tipo }) : bytes.buffer;
}

const cortados = new Set(); // lo que la carga esperaba y no ha llegado por la red
/** ¿Falta algo por un corte de la red? Quien lo pidió puede haber seguido con un modelo provisional. de: solo lo de esa carpeta. */
export const hayCortes = (de = '') => [...cortados].some((ruta) => ruta.includes(de));
/** Vuelve a pedir lo que falta. Si sigue sin llegar, falla con `e.corte`. */
export const recuperaCortes = () => Promise.all([...cortados].map((url) => descarga(url)));

/**
 * @param como 'arrayBuffer' | 'blob' | 'json'
 * @param fondo la carga del mapa no lo espera (sonidos): no entra en la cuenta de la barra
 * Lo que no existe falla a la primera, con `e.noExiste`; lo demás, tras cuatro intentos seguidos sin avanzar, con `e.corte`.
 */
export async function descarga(url, como = 'arrayBuffer', { fondo = false } = {}) {
  arranca();
  const { h, z } = ficha(url) || {};
  if (h && !fondo && !tiene?.has(h)) cuenta.faltan.set(h, z);
  const ruta = url.split('?')[0];
  let datos;
  try { datos = await encarga({ url: new URL(url, globalThis.location?.href).href, h, z, fondo, blob: como === 'blob' }); } catch (e) {
    if (e.corte && !fondo) cortados.add(ruta); else cortados.delete(ruta);
    throw e;
  }
  cortados.delete(ruta);
  if (h) tiene?.add(h);
  return como === 'json' ? JSON.parse(new TextDecoder().decode(datos)) : datos; // un JSON mal escrito no mejora repitiendo
}

/** Lo que pide un mapa al cargar, según lo que deduce vite.config.js: [ruta, { z, h }]. «comun»: lo que hace falta en todos (soldados y armas). */
const delMapa = (id) => {
  const bit = 2 ** (LISTA?.mapas.indexOf(id) ?? -1);
  return bit < 1 ? [] : [...LISTA.archivos].filter(([, f]) => f.m & bit);
};
/** Que el hilo aparte vaya trayendo `archivos` al almacén, de `juntos` en `juntos`; una lista vacía lo para. fondo: no cuenta para la barra. */
const encadena = (archivos, juntos = 0, fondo = false) => hilo?.postMessage({ juntos, adelanta: archivos.map(([ruta, f]) => ({ url: new URL(BASE + ruta, globalThis.location.href).href, h: f.h, z: f.z, fondo })) });

let bajando = null; // mapa que se está adelantando
/**
 * Lo que hace falta para jugar en un mapa, en bytes, contando lo que vale para todos: { total, faltan (lo que aún no está en este equipo), baja }.
 * baja: se está adelantando ese mapa. null si no se sabe.
 */
export function pesoDe(id) {
  const suyos = delMapa(id), suma = (l) => l.reduce((t, [, f]) => t + f.z, 0);
  if (!suyos.length || !tiene) return null;
  suyos.push(...delMapa('comun'));
  return { total: suma(suyos), faltan: suma(suyos.filter(([, f]) => !tiene.has(f.h))), baja: id === bajando };
}

/**
 * Empieza la carga de un mapa: el hilo aparte se pone ya a bajar lo que falte, sin esperar a que el juego lo vaya pidiendo (lee el mapa,
 * luego los materiales, luego sus texturas…). conComun: detrás va lo que vale para todos, si no se había bajado en el menú. Devuelve la cuenta,
 * { llegados, total } en bytes, de lo que viene de la red (total 0: está todo); espera: cuántos archivos hay pedidos al hilo aparte y sin llegar.
 */
export function cuentaMapa(id, conComun = false) {
  clearTimeout(elige);
  bajando = null;
  cuenta.faltan.clear();
  cuenta.llegados = 0;
  for (const r of cortados) if (r.includes('/env/')) cortados.delete(r); // de un mapa que no acabó de cargar: si este lo quiere, lo pedirá
  const suyos = [...delMapa(id), ...(conComun ? delMapa('comun') : [])];
  let puestos = false;
  const cuentas = () => {
    if (!puestos && tiene) {
      puestos = true;
      const faltan = suyos.filter(([, f]) => !tiene.has(f.h));
      for (const [, f] of faltan) cuenta.faltan.set(f.h, f.z);
      encadena(PARAMS.get('antes') === '0' ? [] : faltan, 8);
    }
    let total = 0;
    for (const z of cuenta.faltan.values()) total += z;
    return { llegados: Math.min(cuenta.llegados, total), total, espera: espera.size };
  };
  abierto.then(cuentas);
  return cuentas;
}

/** ¿Es la conexión de las que se pagan por datos, o va muy lenta? Entonces no se baja nada que no se haya pedido. */
export function ahorraDatos() {
  const c = globalThis.navigator?.connection;
  return !!c?.saveData || c?.type === 'cellular' || /2g|3g/.test(c?.effectiveType || '');
}

let elige = 0;
/**
 * Va bajando, sin prisa, lo que falte de un mapa que todavía no se ha cargado y, detrás, lo que vale para todos («comun», solo eso); null lo deja.
 * Solo si hay almacén donde ponerlo y no hay que ahorrar datos.
 */
export function adelanta(id) {
  clearTimeout(elige);
  bajando = null;
  if (!id || ahorraDatos()) { encadena([]); return; }
  elige = setTimeout(() => { // un segundo, por si solo está mirando los mapas
    if (hilo) bajando = id;
    encadena([...(id === 'comun' ? [] : delMapa(id)), ...delMapa('comun')], 3, true);
  }, 1000);
}
