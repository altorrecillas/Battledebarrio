// Vigila la gráfica: si se queda sin memoria o se pierde, el juego no puede seguir dibujando (se quedaría en negro, con
// sonido y marcador). El navegador no dice cuánta memoria libre hay, así que no se puede elegir antes de cargar: se detecta
// el fallo y se vuelve a arrancar un escalón más ligero. Quién avisa y recarga: Game._graficaCaida (src/main.js).
//
// Perder la gráfica sin que haya avisado de falta de memoria es otra cosa: un fallo del controlador que sale unas veces sí y
// otras no al compilar los sombreadores. Recortar texturas no lo arregla. La primera vez se repite tal cual; la segunda se
// pasa a WebGL2 con las mismas texturas; la tercera ya no se reinicia solo, porque el navegador deja sin gráfica a la página
// que la pierde varias veces seguidas.
const CLAVE = 'bdb.grafica';
const CADUCA = 20 * 60e3; // pasado este rato se vuelve a intentar con todo: lo que ocupaba la memoria puede haberse cerrado
const CADUCA_PERDIDA = 5 * 60e3; // una pérdida suelta se olvida antes: si luego ha ido bien, no cuenta para la siguiente

/** Escalones: lado máximo de las texturas y si se cambia a WebGL2 (gestiona la memoria el controlador, y puede repartirla con la RAM). */
export const ESCALONES = [
  { texMax: Infinity, webgl: false },
  { texMax: 1024, webgl: false },
  { texMax: 512, webgl: true },
];

/** n: escalón por falta de memoria · p: veces seguidas que se ha perdido la gráfica */
function lee() {
  try {
    const s = JSON.parse(sessionStorage.getItem(CLAVE));
    const hace = s ? Date.now() - s.t : Infinity;
    if (hace < CADUCA) {
      const p = Math.max(0, s.p | 0);
      return { n: Math.min(ESCALONES.length - 1, Math.max(0, s.n | 0)), p: p === 1 && hace > CADUCA_PERDIDA ? 0 : p };
    }
  } catch { /* sin almacenamiento */ }
  return { n: 0, p: 0 };
}

export class GpuGuard {
  /** @param {(f:{causa:'memoria'|'perdida', recarga:boolean, webgl:boolean, igual:boolean}) => void} avisa se llama una sola vez */
  constructor(avisa) {
    this.avisa = avisa;
    const { n, p } = lee();
    this.nivel = n;
    this.perdidas = p;
    this.caida = false;
    this._n = 0;
  }

  get escalon() {
    const e = ESCALONES[this.nivel];
    return this.perdidas > 1 ? { ...e, webgl: true } : e;
  }

  /** Olvida el escalón (al cambiar la calidad a mano o al pulsar «Reintentar»). */
  static olvida() { try { sessionStorage.removeItem(CLAVE); } catch { /* nada que olvidar */ } }

  vigila(renderer) {
    this.renderer = renderer;
    const { onError, onDeviceLost } = renderer;
    renderer.onError = (info) => {
      if (this.caida) return; // tras el primero llegan miles, uno por cada textura que no existe
      if (++this._n <= 20) onError.call(renderer, info);
      if (info.type === 'GPUOutOfMemoryError') this._falla('memoria');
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
    const perdida = causa === 'perdida';
    const n = this.nivel + (perdida ? 0 : 1);
    const p = this.perdidas + (perdida ? 1 : 0);
    let recarga = n < ESCALONES.length && p < 3;
    if (recarga) {
      try { sessionStorage.setItem(CLAVE, JSON.stringify({ n, p, t: Date.now() })); } catch { recarga = false; } // sin memoria del escalón sería un bucle
    }
    this.avisa({ causa, recarga, webgl: recarga && (ESCALONES[n].webgl || p > 1), igual: perdida });
  }
}
