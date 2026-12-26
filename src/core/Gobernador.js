// Corrige en marcha lo que esté frenando, y solo eso. Tres piezas:
//   Ritmo       a qué fotogramas les toca dibujarse (límite de imágenes y pausa a 30). El límite «Automático» lo lleva Cadencia.js
//   Regulador   quién frena y qué se cambia. Lógica pura: se prueba sin navegador (tools/test/calidad.mjs)
//   Gobernador  los conecta al motor. Es el dueño del cronómetro de la gráfica, de la escala de render y del mando de carga
//
// Reglas, todas aprendidas a base de medir (docs/research/rendimiento_dispositivos.md):
//  - Si frena el procesador, bajar la resolución no gana nada y cada cambio es un tirón de 28 a 35 ms: se baja la carga y punto.
//  - Dos ventanas malas seguidas antes de tocar nada; un cambio cada 20 s; y si no gana un 5 %, se deshace y ese escalón se cierra para toda la sesión.
//  - Subir, solo cuando no se nota: muerto, en pausa o con la ronda acabada. Si la subida sale mal, no se repite.
//  - La calidad no cambia sola en partida, porque recompila. Si se toca fondo, se propone al acabar la ronda (Equipo.js).
import { NIVELES, AUTOMATICOS, CARGA, pon as ponCarga, aplica as aplicaCarga } from './Carga.js';
import { Cadencia } from './Cadencia.js';

export const ESCALAS = [1, 0.85, 0.7]; // parte de la resolución de la calidad elegida
const VENTANA = 120; // fotogramas
const MALAS = 2; // ventanas seguidas
const ESPERA = 20; // s entre dos cambios, y lo que se tarda en juzgar uno
const HOLGURA = 30; // s con sitio de sobra antes de subir
const RECAIDA = 60; // s: si hay que volver a bajar antes de esto, la subida ha salido mal
const GANA = 0.05; // lo menos que ha de mejorar un cambio para quedarse
const OTRA_COSA = -0.1; // si tras aligerar va aún peor es que ha cambiado la escena: de ahí no se saca nada
const LLENO = 0.8; // parte del fotograma que se puede ocupar: el resto se lo lleva el navegador
const OCIOSA = 0.75; // si la gráfica trabaja menos de esta parte del fotograma, no va a toda velocidad

/** Objetivo de tantas imágenes por segundo, en ms: lo que dura el fotograma, a partir de cuánto va mal su percentil 90 y por debajo de cuánto le sobra. */
export const objetivoDe = (ips) => ({ ms: 1000 / ips, mal: ips > 30 ? 1110 / ips : 1062 / ips, bien: 750 / ips }); // a 60: 18,5 y 12,5 · a 30: 35,4 y 25

const percentil = (v, n, p) => {
  if (!n) return null;
  const o = v.slice(0, n).sort((a, b) => a - b);
  return o[Math.min(n - 1, Math.floor(n * p))];
};

/**
 * Quién frena, con los percentiles 90 de lo que tarda el JavaScript y de lo que trabaja la gráfica.
 * El margen: si el JavaScript solo ya no cabe, aligerar la gráfica apenas gana; y en WebGL2 su cronómetro cuenta también los ratos en que espera.
 */
export function quienFrena({ js, grafica }, ms, webgpu = true) {
  const margen = webgpu && js < ms * 0.99 ? 1.15 : 1.5;
  if (grafica !== null && grafica > ms * LLENO && grafica > js * margen) return 'grafica';
  return js > ms * LLENO ? 'procesador' : 'ninguno';
}

// ------------------------------------------------------------------------------------------------------------------ ritmo

const REFRESCOS = [30, 48, 50, 60, 72, 75, 85, 90, 100, 120, 144, 160, 165, 170, 175, 180, 200, 240, 280, 300, 360, 390, 480, 500, 540];
export const LIMITES = [120, 72, 60, 30];

/**
 * Los límites que reparten bien las imágenes en una pantalla de `hz`: los de siempre que quepan un número exacto de veces y, si son menos de dos
 * (75, 100, 144, 165 Hz…), también la mitad y el tercio. Sin saber el refresco, los de siempre.
 */
export function limitesPara(hz) {
  if (!hz) return LIMITES;
  const l = LIMITES.filter((v) => v <= hz && Math.abs(hz / v - Math.round(hz / v)) < 0.01);
  for (const k of [2, 3]) if (l.length < 2 && hz / k >= 30 && !l.includes(Math.round(hz / k))) l.push(Math.round(hz / k));
  return l.sort((a, b) => b - a);
}

/**
 * En qué se queda en una pantalla de `hz` el límite que pidió el jugador: la parte exacta más cercana (60 en una de 144 son 72; 83 en una de 165, la
 * mitad justa), nunca menos de 28. 0 = la pantalla ya no pasa de ahí. Así, al cambiar de monitor, el límite se adapta en vez de apagarse.
 */
export function limiteEn(pide, hz) {
  if (!(pide > 0)) return 0;
  if (!hz) return pide;
  let mejor = hz;
  for (let k = 2; hz / k >= 28; k++) if (Math.abs(Math.log(hz / k / pide)) < Math.abs(Math.log(mejor / pide))) mejor = hz / k;
  return mejor < hz || Math.abs(hz / pide - 1) < 0.03 ? mejor : 0;
}

/**
 * Refresco de la pantalla a partir de los huecos entre avisos del navegador (ms). Solo valen los huecos en que el juego no trabajaba.
 * Es la media, no un hueco cualquiera: Firefox y Safari dan la hora redondeada a 1 ms y a 60 Hz los huecos salen de 16 y de 17. Antes se quitan los
 * saltos (avisos perdidos). 0 = no se puede saber: hay relojes tan gruesos que la mayoría de los huecos son cero.
 */
export function refrescoDe(huecos) {
  if (huecos.length < 8) return 0;
  const uno = percentil(Float64Array.from(huecos), huecos.length, 0.3), buenos = huecos.filter((h) => h >= uno * 0.5 && h <= uno * 1.5);
  if (!(uno > 0)) return 0;
  const hz = (1000 * buenos.length) / buenos.reduce((a, b) => a + b, 0);
  const c = REFRESCOS.reduce((a, b) => (Math.abs(b - hz) < Math.abs(a - hz) ? b : a));
  return Math.abs(c / hz - 1) < 0.05 ? c : Math.round(hz);
}

export class Ritmo {
  constructor() { this.hz = 0; this._ultimo = -Infinity; this._aviso = 0; this._libre = false; this._huecos = []; this._mide = false; }

  /** Huecos ya medidos con el juego parado (la prueba corta). */
  mira(huecos) { this.hz = refrescoDe(huecos) || this.hz; }

  /** Vuelve a medir el refresco (la ventana puede haber cambiado de pantalla): algo más de un segundo dibujando a 30, para tener huecos libres. */
  vuelveAMedir() { this._mide = true; this._hasta = 0; this._huecos.length = 0; }

  get midiendo() { return this._mide; }

  /** Deja de medirlo: la prueba corta necesita todas las imágenes. */
  noMidas() { this._mide = false; }

  /** ¿Se dibuja en este aviso del navegador? t: su hora en ms · limite: imágenes por segundo, 0 = sin límite */
  toca(t, limite) {
    if (this._mide && (this._hasta ||= t + 4000) < t) this._mide = false; // va tan justo que no hay huecos libres: se queda con lo que sabía
    if (this._mide && !(limite > 0 && limite < 30)) limite = 30;
    if (this._libre && t > this._aviso) {
      this._huecos.push(t - this._aviso);
      if (this._huecos.length >= 40) { this.hz = refrescoDe(this._huecos) || this.hz; this._huecos.length = 0; this._mide = false; }
    }
    this._aviso = t;
    // medio refresco de margen: el aviso puede llegar una pizca antes de tiempo y esperar al siguiente sería perder una imagen
    if (limite > 0 && t - this._ultimo < 1000 / limite - 500 / (this.hz || 60) && t >= this._ultimo) { this._libre = true; return false; }
    this._libre = false;
    this._ultimo = t;
    return true;
  }
}

// ------------------------------------------------------------------------------------------------------------------ regulador

export class Regulador {
  /**
   * @param {{webgpu?:boolean, cronometro?:boolean, mueveEscala?:boolean, mueveCarga?:boolean, carga?:number, niveles?:number}} [o]
   *   cronometro: el navegador dice lo que trabaja la gráfica · niveles: cuántos niveles de carga puede usar
   */
  constructor(o = {}) {
    Object.assign(this, { webgpu: true, cronometro: true, mueveEscala: true, mueveCarga: true, niveles: AUTOMATICOS.length, ...o });
    this.escala = 0; // posición en ESCALAS
    this.carga = o.carga ?? 0; // posición en NIVELES
    this.objetivo = { escala: objetivoDe(60), carga: objetivoDe(60) };
    this.t = 0; // s de juego medidos (la pausa y la pestaña oculta no cuentan)
    this.cambios = []; // { t, que, de, a, por, ms, js, grafica }
    this.ultima = null; // última ventana medida
    this._fondo = { escala: 0, carga: 0 }; // s de esta partida en que seguía yendo lento sin nada más que bajar
    this._ciegas = 0; // ventanas lentas seguidas sin lectura del cronómetro
    this._ms = new Float32Array(VENTANA);
    this._js = new Float32Array(VENTANA);
    this._g = new Float32Array(VENTANA);
    this._n = this._ng = 0;
    this._salta = 0;
    this._suelo = { escala: ESCALAS.length - 1, carga: this.niveles - 1 }; // hasta dónde se puede bajar
    this._techo = { escala: 0, carga: 0 }; // y hasta dónde subir
    this._malas = { escala: 0, carga: 0 };
    this._sobra = { escala: 0, carga: 0 }; // s seguidos con sitio
    this._ultimo = -Infinity; // cuándo fue el último cambio
    this._prueba = null; // el cambio que se está juzgando
    this._subida = null;
    this._deshacer = null;
    this._quiere = null; // bajada decidida que espera a que el jugador deje de apuntar y disparar
    this._racha = null; // media de las ventanas malas que van seguidas: con eso se compara lo que venga después del cambio
    this._origen = null; // cómo iba antes de empezar a bajar la escala
    this._gananciaCarga = 1.15; // cuánto más costaba el nivel de arriba; se corrige con lo que se mida
    this._enJuego = 0; // cambios de escala a la vista en esta partida
    this._pendiente = true; // solo es false cuando se ha mirado, va lento y no queda nada que rebajar
  }

  /** Aún no ha visto que no quede nada que rebajar, o está juzgando lo que acaba de rebajar: mientras tanto, el ritmo automático no baja de 60. */
  get pendiente() { return this._pendiente || !!this._prueba; }

  /** ¿Hace falta el cronómetro de la gráfica? Cuesta algo, así que solo si va lento o si hay algo rebajado que quizá sobre. */
  get mide() { return this._malas.escala + this._malas.carga > 0 || this.escala > 0 || this.carga > 0; }

  /** Ya no queda nada que bajar y sigue frenando: 'grafica', 'procesador' o null. */
  get fondo() { return this._fondo.escala >= ESPERA ? 'grafica' : this._fondo.carga >= ESPERA ? 'procesador' : null; }

  /** Nivel de carga que merece recordarse: el puesto o, si no servía y está por deshacer, el de antes. */
  get cargaBuena() { return this._deshacer?.que === 'carga' ? this._deshacer.a : this.carga; }

  /** Muestra del cronómetro (ms que han sumado los pases de un fotograma). */
  grafica(ms) { if (ms > 0 && ms < 1000 && this._ng < VENTANA) this._g[this._ng++] = ms; }

  /** Lo medido hasta ahora en esta ventana no vale (pausa, carga, pestaña oculta). */
  corta() { this._n = this._ng = 0; }

  /** Empieza una partida: diez segundos para asentarse y otra vez dos cambios de escala. */
  partida() {
    this.corta();
    this._malas.escala = this._malas.carga = 0;
    this._enJuego = this._fondo.escala = this._fondo.carga = 0;
    this._quiere = null;
    this._pendiente = true;
    this._ultimo = Math.max(this._ultimo, this.t - ESPERA + 10);
  }

  /** Calidad nueva: la escala vuelve a empezar y lo que se sabía de ella ya no vale. */
  calidadNueva() {
    this.corta();
    this.escala = this._techo.escala = this._malas.escala = this._sobra.escala = this._fondo.escala = 0;
    this._suelo.escala = ESCALAS.length - 1;
    this._origen = this._quiere = null;
    this._pendiente = true;
    for (const k of ['_prueba', '_subida', '_deshacer']) if (this[k]?.que === 'escala') this[k] = null;
    this._ultimo = Math.max(this._ultimo, this.t - ESPERA + 5);
  }

  /**
   * Un fotograma medido: ms desde el anterior y ms de JavaScript. Devuelve el cambio que hay que hacer, o null.
   * @param {{ocupado?:boolean, mira?:boolean}} [q] ocupado: apuntando o disparando · mira: solo medir (en el menú)
   */
  fotograma(ms, js, { ocupado = false, mira = false } = {}) {
    this.t += ms / 1000;
    if (this._salta > 0) { this._salta -= ms / 1000; return null; } // los fotogramas del propio cambio no cuentan
    this._ms[this._n] = ms;
    this._js[this._n++] = js;
    if (this._quiere && !ocupado && !mira) { const q = this._quiere; this._quiere = null; return this._cambia('escala', q.a, q.por); }
    if (this._n < VENTANA) return null;
    const v = this._ventana();
    this._n = this._ng = 0;
    return mira ? null : this._decide(v, ocupado);
  }

  _ventana() {
    const n = this._n;
    let suma = 0;
    for (let i = 0; i < n; i++) suma += this._ms[i];
    const v = { media: suma / n, mitad: percentil(this._ms, n, 0.5), ms: percentil(this._ms, n, 0.9), js: percentil(this._js, n, 0.9), grafica: this._ng >= 5 ? percentil(this._g, this._ng, 0.9) : null };
    // sin cronómetro solo se da por seguro que manda la gráfica si va lento y al procesador le sobra más de medio fotograma
    if (!this.cronometro) v.grafica = v.ms > this.objetivo.escala.mal && v.js < v.media * 0.45 ? v.media : null;
    v.frena = v.ms > this.objetivo.carga.mal ? quienFrena(v, this.objetivo.carga.ms, this.webgpu) : 'nada';
    return (this.ultima = v);
  }

  _decide(v, ocupado) {
    const { carga: oc, escala: oe } = this.objetivo, dura = (v.media * VENTANA) / 1000;
    this._quiere = null;
    this._juzga(v);
    // sitio de sobra, cada cosa por lo suyo. Al subir la escala la gráfica trabaja más, en proporción a los píxeles: tiene que seguir cabiendo
    const crece = this.escala > 0 ? (ESCALAS[this.escala - 1] / ESCALAS[this.escala]) ** 2 : 1;
    // Con ratos sin nada que hacer (el límite de imágenes la deja así casi siempre) la gráfica baja de velocidad y tarda más de lo que tardaría
    const g = v.grafica !== null && v.grafica < v.media * OCIOSA ? v.grafica * 0.8 : v.grafica;
    const cabeE = v.ms <= oe.mal && (g === null ? !this.cronometro : g < oe.bien && g * crece < oe.ms * LLENO);
    const cabeC = v.ms <= oc.mal && v.js < oc.bien && v.js * this._gananciaCarga < oc.ms * LLENO;
    this._sobra.escala = cabeE ? this._sobra.escala + dura : 0;
    this._sobra.carga = cabeC ? this._sobra.carga + dura : 0;
    this._malas.carga = v.ms > oc.mal ? this._malas.carga + 1 : 0;
    this._malas.escala = v.ms > oe.mal ? this._malas.escala + 1 : 0;
    if (!this._malas.carga && !this._malas.escala) this._racha = null; else this._suma((this._racha ??= { n: 0, media: 0, js: 0, grafica: 0, ng: 0 }), v);
    this._pendiente = true;
    if (this._malas.carga < MALAS && this._malas.escala < MALAS) return null;
    if (this.cronometro && v.grafica === null) { // va lento pero aún no se sabe por qué: a la siguiente
      if (++this._ciegas > 4) this.cronometro = false; // el navegador promete cronómetro y no lo da
      return null;
    }
    this._ciegas = 0;
    // Si los dos caben y aun así va lento, no se toca nada: es el navegador, otro programa o el calor
    const que = this._malas.escala >= MALAS && quienFrena(v, oe.ms, this.webgpu) === 'grafica' ? 'escala'
      : this._malas.carga >= MALAS && v.frena === 'procesador' ? 'carga' : null;
    this._pendiente = !!que && (que === 'escala' ? this.mueveEscala && this._enJuego < 2 : this.mueveCarga) && this[que] < this._suelo[que] && !this._deshacer;
    if (!que || !(que === 'escala' ? this.mueveEscala : this.mueveCarga)) return null;
    if (this[que] >= this._suelo[que]) { // no queda nada que bajar. Sin cronómetro y sin que bajar sirviera, no se sabe ni que fuera la gráfica
      if (que === 'carga' || this.cronometro || this.escala > 0) this._fondo[que] += dura;
      return null;
    }
    if (this.t - this._ultimo < ESPERA || this._deshacer || (que === 'escala' && this._enJuego >= 2)) return null;
    // Sin cronómetro no hay forma de saber si el primer escalón alivia (la pantalla va a saltos): se baja de una vez y se mira si hay más imágenes
    const a = que === 'escala' && !this.cronometro ? this._suelo.escala : this[que] + 1;
    if (que === 'escala' && ocupado) { this._quiere = { a, por: 'grafica' }; return null; }
    return this._cambia(que, a, que === 'escala' ? 'grafica' : 'procesador');
  }

  _suma(m, v) {
    m.n++; m.media += v.media; m.js += v.js;
    if (v.grafica !== null) { m.grafica += v.grafica; m.ng++; }
  }

  /** ¿Ha servido el último cambio? */
  _juzga(v) {
    const p = this._prueba;
    if (!p) return;
    this._suma(p, v);
    if (this.t - p.t < ESPERA) return;
    this._prueba = null;
    const media = p.media / p.n, js = p.js / p.n, g = p.ng ? p.grafica / p.ng : null;
    const mejora = (antes, ahora) => (antes > 0 && ahora !== null ? 1 - ahora / antes : 0);
    if (p.que === 'carga') {
      if (mejora(p.antes.js, js) < OTRA_COSA) return;
      if (mejora(p.antes.media, media) < GANA && mejora(p.antes.js, js) < GANA) { this._cierra('carga', p.de); return; }
      this._gananciaCarga = Math.min(1.5, Math.max(1.02, p.antes.js / js));
      return;
    }
    // Un escalón que alivia a la gráfica vale aunque no se vea aún: la pantalla va a saltos y puede hacer falta el siguiente. Al final sí se pide
    // que haya más imágenes que al empezar; si no, verlo menos nítido no ha servido de nada
    const ultimo = p.a >= this._suelo.escala;
    if ((g === null || p.antes.grafica === null ? mejora(p.antes.media, media) : mejora(p.antes.grafica, g)) < OTRA_COSA) return;
    if (mejora(p.antes.media, media) < GANA && mejora(p.antes.grafica, g) < GANA) this._cierra('escala', p.de);
    else if (ultimo && mejora(this._origen.media, media) < GANA) this._cierra('escala', 0);
  }

  /** De ahí para abajo no se vuelve en toda la sesión; se deshace en cuanto no se note. */
  _cierra(que, a) { this._suelo[que] = a; this._deshacer = { que, a }; }

  /** Va a ir más despacio porque aquí ya no quedaba nada que rebajar: es que se ha tocado fondo, sin esperar a más ventanas. */
  rendido() { for (const k in this._fondo) if (this._fondo[k] > 0) this._fondo[k] = ESPERA; }

  /** Momento en que un cambio no se nota (muerto, en pausa, ronda acabada): se deshace lo que no sirvió o, si sube, se sube un escalón. */
  calma(sube = true) {
    const d = this._deshacer;
    if (d) { this._deshacer = null; if (this[d.que] !== d.a) return this._cambia(d.que, d.a, 'no servía', true); }
    if (!sube || this.t - this._ultimo < ESPERA) return null;
    for (const que of ['escala', 'carga']) {
      if (!(que === 'escala' ? this.mueveEscala : this.mueveCarga) || this[que] <= this._techo[que] || this._sobra[que] < HOLGURA) continue;
      const de = this[que], c = this._cambia(que, de - 1, 'sobra', true);
      this._subida = { que, de, t: this.t };
      return c;
    }
    return null;
  }

  _cambia(que, a, por, enCalma = false) {
    const de = this[que], v = this.ultima, s = this._subida;
    if (a > de) {
      // Había que volver a bajar: esa subida sobraba y no se repite. Y ya se sabe lo que se gana: no hay nada que juzgar
      const recae = s?.que === que && this.t - s.t < RECAIDA;
      if (recae) { this._techo[que] = de + 1; this._subida = null; }
      const m = this._racha, antes = m ? { media: m.media / m.n, js: m.js / m.n, grafica: m.ng ? m.grafica / m.ng : null } : v;
      if (que === 'escala' && de === 0) this._origen = antes;
      this._prueba = recae ? null : { que, de, a, t: this.t, antes, n: 0, media: 0, js: 0, grafica: 0, ng: 0 };
    } else this._prueba = null;
    this[que] = a;
    this._racha = null;
    if (que === 'escala' && !enCalma) this._enJuego++;
    this._ultimo = this.t;
    this._sobra.escala = this._sobra.carga = this._malas.escala = this._malas.carga = 0;
    this.corta();
    this._salta = 0.6;
    const c = { t: this.t, que, de, a, por, ms: v?.ms, js: v?.js, grafica: v?.grafica };
    this.cambios.push(c);
    return c;
  }
}

// ------------------------------------------------------------------------------------------------------------------ medidas de la partida

/** Reparto de los tiempos de una partida entera, sin guardar cada fotograma: cajones de un cuarto de milisegundo. */
export class Reparto {
  constructor() { this.n = 0; this.suma = 0; this.lentos = [0, 0]; this._c = new Uint32Array(801); }

  mete(ms) {
    this.n++;
    this.suma += ms;
    this._c[Math.min(800, Math.floor(ms * 4))]++;
    if (ms > 33.4) this.lentos[0]++;
    if (ms > 50) this.lentos[1]++;
  }

  get media() { return this.n ? this.suma / this.n : 0; }

  p(q) {
    let falta = Math.max(1, this.n * q);
    for (let i = 0; i < 801; i++) { falta -= this._c[i]; if (falta <= 0) return (i + 0.5) / 4; }
    return 0;
  }
}

// ------------------------------------------------------------------------------------------------------------------ en el motor

export class Gobernador {
  constructor(engine) {
    this.e = engine;
    const q = (this.q = engine.params), dyn = q.get('dynres');
    this.pruebas = q.has('dev') && q.get('auto') !== '1'; // pruebas y capturas: nada se mueve solo ni la pausa va a 30
    this.activo = !['0', 'off'].includes(dyn) && !q.has('cam') && !q.has('bench') && !q.has('freecam');
    this.manda = dyn === '1'; // ?dynres=1: corrige aunque la calidad venga en la dirección
    this.reg = null;
    this.ritmo = new Ritmo();
    this.cadencia = new Cadencia(); // el límite «Automático»
    this._limite = 0; // el que se aplicó la última vez
    this.cadaVez = null; // (ms, js) => void: lo usa la prueba corta (Equipo.js)
    this.mirando = false; // Ajustes está abierto: que la línea viva sepa también lo de la gráfica
    this.partida = null; // medidas de la partida en curso o de la última
    this.munecos = null; // () => el grupo de cuerpos con física de la partida (main.js)
    this._n = this._t = this._pasos = 0;
    this._lim = { pide: 0, hz: 0, vale: 0 };
    this._toma = 0; // número de ventana: las lecturas de la gráfica llegan tarde y las de antes de un corte no valen
    this._dentro = false;
    this._vivo = true;
    this._enCalma = false;
    this._largos = 0; // fotogramas seguidos de un cuarto de segundo o más
    this._fuera = false; // la pestaña ha estado oculta desde el último fotograma
    const oculta = () => { if (document.hidden) this._fuera = true; };
    document.addEventListener('visibilitychange', oculta);
    this._offs = [
      ['match:start', () => { this._dentro = this._vivo = true; this.reg?.partida(); this.cadencia.partida(); this._abre(); }],
      ['match:end', () => { this._dentro = false; this._enCalma = true; }],
      ['player:spawn', () => { this._vivo = true; }],
      ['player:death', () => { this._vivo = false; this._enCalma = true; this.cadencia.calma(); }],
      ['ui:pause', (p) => { this._enCalma = !!p?.paused; }],
      ['ui:menu', (p) => { if (p?.open) this._dentro = false; }],
      ['engine:quality', () => { this._sincroniza(); }],
    ].map(([ev, fn]) => engine.bus.on(ev, fn));
    this._offs.push(() => document.removeEventListener('visibilitychange', oculta));
  }

  /** Con el renderizador ya creado: a partir de aquí cada vuelta del bucle pasa por `_vuelta`. */
  conecta(renderer) {
    const be = renderer.backend, pon = renderer.setAnimationLoop;
    this.reg = new Regulador({ webgpu: !!be.isWebGPUBackend, cronometro: !!be.hasTimestamp });
    renderer.setAnimationLoop = (fn) => pon.call(renderer, fn && ((t, x) => this._vuelta(fn, t, x)));
    this._sincroniza();
  }

  /** Nivel de carga con el que se empieza (Equipo.js): el regulador lo mueve desde ahí. */
  empiezaCon(nivel) {
    const i = NIVELES.indexOf(nivel);
    if (i >= 0 && this.reg) { this.reg.carga = i; this._sincroniza(); }
  }

  /** Resolución entera otra vez (la calidad la ha puesto el jugador, o se va a medir). */
  escalaEntera() {
    if (!(this.reg?.escala > 0)) return;
    this.reg.calidadNueva();
    this.e.dynScale = 1;
    this.e._applySize();
  }

  /** ¿Elige el juego el ritmo? En las pruebas (?dev=1), solo si lo pide la dirección: ?limite=auto */
  get auto() { return this.e.settings.limite === 'auto' && this.activo && (!this.pruebas || this.manda || this.q.has('limite')); }

  /** Límite de imágenes que se aplica: el elegido, ajustado a lo que en esta pantalla reparte bien, o el automático. 0 = sin límite. Puede tener decimales. */
  get limite() {
    if (this.auto) return this.cadencia.limite;
    const L = this._lim, pide = this.e.settings.limite | 0, { hz } = this.ritmo;
    if (pide !== L.pide || hz !== L.hz) Object.assign(L, { pide, hz, vale: limiteEn(pide, hz) });
    return L.vale;
  }

  _vuelta(fn, t = performance.now(), x) {
    const { e, reg } = this, pausa = e.paused && !this.pruebas;
    if (this.cadaVez) this.ritmo.noMidas(); // la prueba corta va sin límite: con él puesto parecería que la gráfica no llega
    const limite = this.limite;
    if (limite !== this._limite) { this._limite = limite; if (reg) { this._corta(); reg.ultima = null; } } // lo medido con el otro ritmo no se mezcla, ni se enseña
    if (!this.ritmo.toca(t, this.cadaVez ? 0 : pausa ? 30 : limite)) return;
    const ms = t - this._t;
    this._t = t;
    if (++this._pasos % 60 === 0) this._sincroniza();
    if (this._enCalma) { // aquí y no al llegar el aviso: a mitad de fotograma no se puede cambiar el tamaño de lo que se está pintando
      this._enCalma = false;
      const c = this.activo && reg.calma(!(this.auto && this.cadencia.corto)); // por debajo de 60, el sitio que sobre es para volver a 60 y no para más resolución
      if (c) this._haz(c);
    }
    // Lo que tarda en prepararse el fotograma se cuenta aquí y no en el bucle, para que quepa todo lo que haga
    const con = !!this.cadaVez || (this.activo && (reg.mide || this.mirando || (this.cadencia.quiereGrafica && this.auto)) && ++this._n % 11 === 0); // 11 y no 10: las sombras y otras cosas van cada 2, 4 u 8 y saldrían siempre o nunca
    const a = performance.now();
    if (con) this.cronometra(() => fn(t, x)); else fn(t, x);
    const js = performance.now() - a;
    if (this.cadaVez) this.cadaVez(ms, js); else if (this.activo) this._mira(ms, js);
  }

  _mira(ms, js) {
    const { e, reg } = this, fuera = this._fuera;
    this._fuera = document.hidden;
    if (!e.world || e.paused || e._prewarming || e._holdRender || this.ritmo.midiendo || fuera || document.hidden || !(ms > 0 && ms < 2500)) { this._largos = 0; this._corta(); return; }
    if (this._dentro) this._apunta(ms, js);
    // un parón suelto se apunta, pero no dice quién frena; varios seguidos es que el equipo no da para más, y eso sí hay que corregirlo
    this._largos = ms < 250 ? 0 : this._largos + 1;
    if (this._largos > 0 && this._largos < 4) { this._corta(); return; }
    const antes = reg.ultima, ocupado = !!(e.input?.action('ads') || e.input?.action('fire'));
    const c = reg.fotograma(ms, js, { ocupado, mira: !this._dentro });
    if (reg.ultima !== antes) this._toma++;
    if (this.auto) this._acompasa(ms, js, ocupado);
    if (c) this._haz(c);
    else if (reg.ultima !== antes && !this._vivo) this._enCalma = true;
  }

  /** El límite «Automático» mira cada fotograma y, de tarde en tarde, cambia de ritmo. */
  _acompasa(ms, js, ocupado) {
    const { cadencia: k, ritmo, reg } = this, c = k.imagen(ms, js, { hz: ritmo.hz, agotado: !reg.pendiente, ocupado, mira: !this._dentro });
    if (k.dudoso) { k.dudoso = false; ritmo.vuelveAMedir(); }
    if (!c) return;
    if (k.corto) reg.rendido();
    this._sincroniza();
    console.info(`[gobernador] ritmo ${c.de.toFixed(1)} → ${c.a.toFixed(1)} imágenes por segundo (pantalla de ${ritmo.hz} Hz)`);
    this.partida?.cambios.push({ s: Math.round(this.partida.ms.suma / 1000), que: 'ritmo', de: Math.round(c.de), a: Math.round(c.a), por: c.a < c.de ? 'no llega' : 'sobra' });
  }

  /** Lo medido hasta aquí en esta ventana se tira, y las lecturas de la gráfica que aún no hayan llegado también. */
  _corta() { this.reg.corta(); this.cadencia.corta(); this._toma++; }

  /** Para el banco: `interruptor --a "__BDB_ENGINE.gobernador.ponNivel('completa')" --b "__BDB_ENGINE.gobernador.ponNivel('minima')"`. */
  ponNivel(nivel) { this.q.set('carga', nivel); this._sincroniza(); }

  _haz(c) {
    const { e } = this, n = (v) => (v === null || v === undefined ? '¿?' : v.toFixed(1)), k = (i) => (c.que === 'escala' ? ESCALAS[i] : NIVELES[i]);
    console.info(`[gobernador] ${c.que} ${k(c.de)} → ${k(c.a)} (${c.por}): p90 ${n(c.ms)} ms por fotograma, procesador ${n(c.js)}, gráfica ${n(c.grafica)}`);
    if (this.partida) this.partida.cambios.push({ s: Math.round(this.partida.ms.suma / 1000), que: c.que, de: k(c.de), a: k(c.a), por: c.por });
    this._toma++;
    this.cadencia.corta();
    if (c.que === 'carga') { this._sincroniza(); return; }
    e.dynScale = ESCALAS[c.a];
    e._applySize();
  }

  /** Pone al día lo que dependa de los ajustes, de la calidad y del mapa. Barato: se llama una vez por segundo. */
  _sincroniza() {
    const { e, reg } = this, s = e.settings, url = this.q.get('carga');
    if (!reg) return;
    const suelto = this.activo && !this.pruebas && !this.q.has('quality');
    reg.mueveEscala = this.manda || (suelto && s.autoQuality !== false);
    if (!reg.mueveEscala) this.escalaEntera(); // la ha elegido el jugador
    const fijo = NIVELES.includes(url) ? url : NIVELES.includes(s.carga) ? s.carga : null;
    reg.mueveCarga = !fijo && (this.manda || suelto);
    ponCarga(fijo ?? (reg.mueveCarga ? NIVELES[reg.carga] : 'completa'));
    // En Baja la meta son 30 imágenes: ya va a tres cuartos de resolución y rebajarla más se paga caro. La carga no se nota: ahí se busca siempre 60
    // Más de 60 no se persigue; menos, si la pantalla o el límite no dan para tanto. Un «refresco» de menos de 48 no es de la pantalla: es el navegador
    // ahorrando batería, que se acaba al enchufarlo. Con él como objetivo el juego se conformaría con 30 para siempre
    const { hz } = this.ritmo, ips = Math.min(60, this.limite || 60, hz >= 48 ? hz : 60);
    if (reg.objetivo.carga.ms !== 1000 / ips) reg.objetivo.carga = objetivoDe(ips);
    const ipsE = s.quality === 'low' ? Math.min(30, ips) : ips;
    if (reg.objetivo.escala.ms !== 1000 / ipsE) reg.objetivo.escala = objetivoDe(ipsE);
    aplicaCarga({ sombras: e.world?.sky?.csm, munecos: this.munecos?.() });
  }

  /** La calidad ha cambiado (Engine.setQuality): la resolución vuelve a empezar entera. */
  calidadNueva() { this.reg?.calidadNueva(); this.cadencia.olvida(); this.cadencia.corta(); this._toma++; }

  /**
   * Cronometra la gráfica mientras se hace `pinta`. En WebGPU, pase a pase y sumando: de principio a fin contaría también los
   * huecos en que la gráfica espera al procesador. La lectura llega unos fotogramas después.
   */
  cronometra(pinta, avisa = null) {
    const be = this.e.renderer.backend, toma = this._toma;
    avisa ??= this.cadaVez?.grafica ?? ((ms) => { if (toma === this._toma) { this.reg.grafica(ms); this.cadencia.grafica(ms); } });
    if (!be.hasTimestamp) { pinta(); return; }
    let suma = 0, faltan = 1, vale = true;
    const cuenta = (x) => {
      if (x && x.delta >= 0 && x.delta < 250) suma += x.delta; else vale = false; // un reloj reiniciado da cifras absurdas
      if (--faltan === 0 && vale) avisa(suma);
    };
    const roto = () => cuenta(null);
    if (!be.isWebGPUBackend) { // un solo cronómetro alrededor de lo que se pinta, sin la lógica del juego: en ese rato la gráfica solo espera
      const p = this.e.pipeline, pone = p.render;
      p.render = (...a) => {
        const c = be.beginTimer();
        try { return pone.apply(p, a); } finally { be.endTimer(c).then(cuenta, roto); }
      };
      try { pinta(); } finally { delete p.render; }
      return;
    }
    const abre = be.beginRender;
    be.beginRender = function (pase) {
      const c = this.beginTimer();
      faltan++;
      try { return abre.call(this, pase); } finally { this.endTimer(c).then(cuenta, roto); }
    };
    try { pinta(); } finally { be.beginRender = abre; }
    cuenta({ delta: 0 });
  }

  // ---------------------------------------------------------------- lo que se enseña
  _abre() {
    this.partida = { ms: new Reparto(), js: new Reparto(), grafica: new Reparto(), frena: { nada: 0, procesador: 0, grafica: 0, ninguno: 0 }, cambios: [], creados: 0 };
    this._creados = null;
    this._vista = null;
  }

  _apunta(ms, js) {
    const p = this.partida, v = this.reg.ultima;
    if (!p) return;
    p.ms.mete(ms);
    p.js.mete(js);
    if (v === this._vista) return;
    this._vista = v;
    if (!v) return;
    p.frena[v.frena]++;
    if (v.grafica !== null && this.reg.cronometro) p.grafica.mete(v.grafica);
    // sombreadores que han tenido que crearse en plena partida: cada uno es un tirón
    const n = this.e.renderer._pipelines?.caches?.size ?? 0;
    if (this._creados !== null && n > this._creados) p.creados += n - this._creados;
    this._creados = n;
  }

  /** Para la línea viva de Ajustes: { fps, frena, tirones } de la última ventana, o null si aún no hay. */
  get ahora() {
    const v = this.reg?.ultima, { hz } = this.ritmo;
    if (!v) return null;
    const T = 1000 / (this.limite || hz || 1); // sin saber el refresco, un segundo: nada está «al tope»
    let frena;
    // la mediana dice que casi todas van al tope; la media, si alguna se retrasa
    if ((this.limite || hz) && v.mitad < T * 1.08 && v.ms < T * 1.3) frena = v.media > T * 1.08 ? 'casi' : !this.limite ? 'pantalla' : this.auto ? 'ritmo' : 'limite';
    else if (v.grafica !== null && v.grafica > v.js * (this.reg.webgpu ? 1.15 : 1.5)) frena = 'grafica';
    else frena = v.js > Math.min(T, v.mitad) * 0.55 ? 'procesador' : 'ninguno';
    return { fps: Math.round(1000 / v.media), frena, tirones: v.media > v.mitad * 1.08 };
  }

  dispose() { for (const off of this._offs) off(); }
}

export { CARGA };
