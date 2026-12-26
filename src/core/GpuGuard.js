// Vigila la gráfica: si se queda sin memoria o se pierde, el juego no puede seguir dibujando (se quedaría en negro, con
// sonido y marcador). El navegador no dice cuánta memoria libre hay, así que no se puede elegir antes de cargar: se detecta
// el fallo y se vuelve a arrancar un escalón más ligero. Quién avisa y recarga: Game._graficaCaida (src/main.js).
//
// Perder la gráfica sin que haya avisado de falta de memoria es otra cosa: un fallo del controlador que sale unas veces sí y
// otras no al compilar los sombreadores. Recortar texturas no lo arregla. La primera vez se repite tal cual; la segunda se
// pasa a WebGL2 con las mismas texturas; la tercera ya no se reinicia solo, porque el navegador deja sin gráfica a la página
// que la pierde varias veces seguidas.
//
// Hay equipos en los que WebGPU arranca y dibuja mal: cada fotograma da errores de validación y no se ve nada. Con muchos seguidos se pasa
// a WebGL2. Eso, y que WebGPU se haya caído dos veces, se recuerda para otras visitas mientras no cambie la versión del juego.
import { EDICION } from './descarga.js';

const CLAVE = 'bdb.grafica';
const CLAVE_WEBGPU = 'bdb.webgpu'; // { e: versión del juego, n: veces que se ha caído WebGPU en este equipo }
const CLAVE_ULTIMA = 'bdb.perdida'; // cuándo se perdió la gráfica por última vez en esta visita
const ERRORES = 60, HUECO = 1000; // errores de validación, con menos de un segundo entre uno y otro
const CADUCA = 20 * 60e3; // pasado este rato se vuelve a intentar con todo: lo que ocupaba la memoria puede haberse cerrado
const CADUCA_PERDIDA = 5 * 60e3; // una pérdida suelta se olvida antes: si luego ha ido bien, no cuenta para la siguiente

/** Escalones: lado máximo de las texturas y si se cambia a WebGL2 (gestiona la memoria el controlador, y puede repartirla con la RAM). */
export const ESCALONES = [
  { texMax: Infinity, webgl: false },
  { texMax: 1024, webgl: false },
  { texMax: 512, webgl: true },
];

/**
 * ¿Da este adaptador todo WebGPU? A los que solo dan el modo compatible les faltan cosas que el juego usa (leer la profundidad con las
 * sombras, por ejemplo): allí va mejor WebGL2.
 */
export const webgpuEntero = (adaptador) => !!adaptador?.features?.has('core-features-and-limits');

/** El adaptador de WebGPU, con plazo: hay controladores en los que pedirlo no contesta nunca, y el juego se quedaba en el 1 %. null: no hay, o no contesta. */
export async function pideAdaptador(opciones, plazo = 4000) {
  let reloj;
  const tarda = new Promise((r) => { reloj = setTimeout(r, plazo, 'tarda'); });
  const a = await Promise.race([navigator.gpu?.requestAdapter(opciones), tarda]).finally(() => clearTimeout(reloj));
  if (a !== 'tarda') return a ?? null;
  console.warn('[gráfica] WebGPU no contesta: se sigue sin él');
  return null;
}

const caidasWebGPU = () => {
  try { const s = JSON.parse(localStorage.getItem(CLAVE_WEBGPU)); return s?.e === EDICION ? s.n | 0 : 0; } catch { return 0; }
};

/** n: escalón por falta de memoria · p: veces seguidas que se ha perdido la gráfica · v: WebGPU daba errores en cada fotograma */
function lee() {
  try {
    const s = JSON.parse(sessionStorage.getItem(CLAVE));
    const hace = s ? Date.now() - s.t : Infinity;
    if (hace < CADUCA) {
      const p = Math.max(0, s.p | 0);
      return { n: Math.min(ESCALONES.length - 1, Math.max(0, s.n | 0)), p: p === 1 && hace > CADUCA_PERDIDA ? 0 : p, v: !!s.v };
    }
  } catch { /* sin almacenamiento */ }
  return { n: 0, p: 0, v: false };
}

export class GpuGuard {
  /** @param {(f:{causa:'memoria'|'perdida'|'errores', recarga:boolean, webgl:boolean, igual:boolean}) => void} avisa se llama una sola vez */
  constructor(avisa) {
    this.avisa = avisa;
    const { n, p, v } = lee();
    this.nivel = n;
    this.perdidas = p;
    this.errores = v;
    this.sinWebGPU = caidasWebGPU() > 1; // recordado de otra visita
    this.caida = false;
    this._n = this._malos = this._ultimo = 0;
  }

  get escalon() {
    const e = ESCALONES[this.nivel];
    return this.perdidas > 1 || this.errores || this.sinWebGPU ? { ...e, webgl: true } : e;
  }

  /** Olvida el escalón (al cambiar la calidad a mano o al pulsar «Reintentar»). */
  static olvida() { try { sessionStorage.removeItem(CLAVE); } catch { /* nada que olvidar */ } }

  /** El jugador elige WebGPU a mano: se vuelve a probar, aunque aquí se haya caído. */
  static olvidaWebGPU() { try { localStorage.removeItem(CLAVE_WEBGPU); } catch { /* nada que olvidar */ } }

  /** ¿Se ha perdido la gráfica hace un momento, en esta misma visita? Si ahora no aparece ninguna, puede estar volviendo. */
  static get reciente() { try { return Date.now() - Number(sessionStorage.getItem(CLAVE_ULTIMA)) < CADUCA_PERDIDA; } catch { return false; } }

  vigila(renderer) {
    this.renderer = renderer;
    const { onError, onDeviceLost } = renderer;
    renderer.onError = (info) => {
      if (this.caida) return; // tras el primero llegan miles, uno por cada textura que no existe
      if (++this._n <= 20) onError.call(renderer, info);
      if (info.type === 'GPUOutOfMemoryError') this._falla('memoria');
      else if (info.type === 'GPUValidationError') {
        const t = performance.now();
        this._malos = t - this._ultimo < HUECO ? this._malos + 1 : 1;
        this._ultimo = t;
        if (this._malos >= ERRORES) this._falla('errores');
      }
    };
    renderer.onDeviceLost = (info) => {
      if (info.reason === 'destroyed') return; // lo hemos cerrado nosotros
      if (!this.caida) onDeviceLost.call(renderer, info);
      this._falla('perdida');
    };
  }

  /** WebGL2 no avisa de la falta de memoria: hay que preguntar (tras cargar el mapa y al empezar la partida). */
  comprueba() {
    const gl = this.renderer?.backend?.gl;
    if (!gl || this.caida) return;
    for (let i = 0; i < 8; i++) {
      const e = gl.getError();
      if (e === gl.NO_ERROR) return;
      if (e === gl.OUT_OF_MEMORY || e === gl.CONTEXT_LOST_WEBGL) { this._falla('memoria'); return; }
    }
  }

  _falla(causa) {
    if (this.caida) return;
    this.caida = true;
    const perdida = causa === 'perdida', errores = causa === 'errores', t = Date.now();
    const n = this.nivel + (causa === 'memoria' ? 1 : 0);
    const p = this.perdidas + (perdida ? 1 : 0), v = this.errores || errores;
    let recarga = n < ESCALONES.length && p < 3;
    if (recarga) {
      try { sessionStorage.setItem(CLAVE, JSON.stringify({ n, p, v, t })); } catch { recarga = false; } // sin memoria del escalón sería un bucle
    }
    let veces = 0;
    if (causa !== 'memoria' && this.renderer?.backend?.isWebGPUBackend) {
      veces = errores ? 2 : caidasWebGPU() + 1;
      try { localStorage.setItem(CLAVE_WEBGPU, JSON.stringify({ e: EDICION, n: veces })); } catch { /* se probará otra vez en la próxima visita */ }
    }
    if (perdida) try { sessionStorage.setItem(CLAVE_ULTIMA, String(t)); } catch { /* sin almacenamiento */ }
    this.avisa({ causa, recarga, webgl: recarga && (ESCALONES[n].webgl || p > 1 || v || veces > 1), igual: causa !== 'memoria' });
  }
}
