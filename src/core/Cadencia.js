// Límite de imágenes «Automático»: la velocidad más alta que reparte bien la pantalla y que el equipo sostiene de verdad.
//
// La pantalla enseña cada imagen un número entero de refrescos. En una de 144 Hz, un juego que tarda 8 ms alterna imágenes de 7 y de 14 ms y se ve a
// trompicones aunque la media sea buena; a 72 clavadas se ve suave. Por eso aquí se cuenta en refrescos por imagen (`cada`): en 144 Hz, 1, 2 y 3 son
// 144, 72 y 48 imágenes por segundo.
//
//  - Se empieza por la más baja que llega a 60 (72 en 144 Hz, 82,5 en 165, 60 en 120) y solo se sube si sobra sitio.
//  - De ahí para arriba se cambia con libertad. Por debajo de 60, solo cuando el regulador (Gobernador.js) ya no tiene nada que rebajar; y por debajo
//    de 40, solo si además no se llega ni de lejos.
//  - Subir pide seis segundos con sitio de sobra, y una subida que sale mal no se repite en un minuto, luego en dos, en cuatro…
//
// Lógica pura: se prueba sin navegador (tools/test/ritmo.mjs).

const MINIMO = 28; // imágenes por segundo: más abajo no se baja
const SESENTA = 54; // desde aquí se da por bueno: 55 en una de 165 Hz
const CORTO = 40; // por debajo ya se nota al apuntar
const TOMA = 1000; // ms que se miran cada vez
const SOBRA = 6; // tomas seguidas con sitio antes de subir
const LLENO = 0.8; // parte del fotograma que se puede ocupar: el resto se lo lleva el navegador
const ESTRENO = 8; // s en los que una subida está a prueba
const CASTIGO = 60; // s sin volver a probar una subida que ha salido mal; se dobla cada vez

const p90 = (v, n) => v.slice(0, n).sort((a, b) => a - b)[Math.min(n - 1, Math.floor(n * 0.9))];

/** Refrescos por imagen con los que se empieza: la velocidad más baja que llega a 60. */
export const deSalida = (hz) => Math.max(1, Math.floor(hz / 59));

export class Cadencia {
  constructor() {
    this.hz = 0;
    this.cada = 1; // refrescos que dura cada imagen
    this.t = 0; // s medidos
    this.cambios = 0;
    this.quiereGrafica = false; // al procesador le sobra sitio para ir más deprisa: falta saber si a la gráfica también
    this.dudoso = false; // las imágenes no duran refrescos enteros: habrán llevado la ventana a otra pantalla y hay que volver a medir
    this._dudas = 0;
    this._otro = 0; // s que lleva la pantalla diciendo otro refresco
    this._js = new Float32Array(600);
    this._g = new Float32Array(32);
    this._refrescos = new Uint16Array(32); // cuántas imágenes de la toma han durado 1, 2, 3… refrescos
    this.olvida();
    this.corta();
  }

  /** Imágenes por segundo que tocan, con decimales; 0 = todas las que pida la pantalla. */
  get limite() { return this.cada > 1 ? this.hz / this.cada : 0; }

  /** Lo de esta toma no vale (pausa, tirón gordo, cambio de resolución). */
  corta() { this._n = this._ms = this._ng = this._raras = 0; this._refrescos.fill(0); }

  /** Calidad o pantalla nuevas: lo aprendido ya no sirve. */
  olvida() {
    this.cada = deSalida(this.hz);
    this._veto = new Map(); // refrescos por imagen → { hasta, dura }
    this._malas = this._buenas = this._salta = 0;
    this._estreno = null;
    this._calma = -Infinity;
  }

  /** Empieza una partida: con el ritmo de la anterior y tres segundos para asentarse. */
  partida() { this.corta(); this._malas = this._buenas = 0; this._estreno = null; this._salta = 3; }

  /** Un rato en que probar no se nota (han abatido al jugador). */
  calma() { this._calma = this.t; }

  /** Lectura del cronómetro de la gráfica. */
  grafica(ms) { this._g[this._ng++ % 32] = ms; }

  /**
   * Un fotograma: ms desde el anterior y ms de JavaScript. Devuelve { de, a } en imágenes por segundo si hay que cambiar de ritmo, o null.
   * @param {{hz:number, agotado?:boolean, ocupado?:boolean, mira?:boolean}} q agotado: el regulador ya no puede aliviar nada más · ocupado: apuntando
   *   o disparando · mira: en el menú no se cambia nada
   */
  imagen(ms, js, { hz, agotado = true, ocupado = false, mira = false }) {
    if (hz !== this.hz) {
      // un refresco raro suelto no cuenta: solo si lo sigue diciendo pasados dos segundos
      this._otro += ms / 1000;
      if (this.hz && this._otro < 2) return null;
      this.hz = hz; this._otro = 0;
      this.olvida(); this.corta();
      return null;
    }
    this._otro = 0;
    if (!hz || mira) return null;
    this.t += ms / 1000;
    if (this._salta > 0) { this._salta -= ms / 1000; return null; }
    const son = (ms * hz) / 1000, enteros = Math.max(1, Math.round(son));
    this._refrescos[Math.min(31, enteros)]++;
    if (Math.abs(son - enteros) > 0.3) this._raras++;
    if (this._n < 600) this._js[this._n] = js;
    this._n++;
    this._ms += ms;
    if (this._ms < TOMA || this._n < 15) return null;
    return this._decide(agotado, ocupado);
  }

  get ips() { return this.hz / this.cada; }

  /** Se ha tenido que quedar por debajo de 60 en una pantalla que da para más. */
  get corto() { return this.cada > 1 && this.ips < SESENTA; }

  /** Parte de las imágenes de la toma que han durado más de `k` refrescos. */
  _pasan(k) { let n = 0; for (let i = k + 1; i < 32; i++) n += this._refrescos[i]; return n / this._n; }

  _decide(agotado, ocupado) {
    if (this._raras > this._n * 0.6 && this._dudas++ < 3) { this.dudoso = true; this.corta(); return null; }
    const { hz, cada } = this, tarde = this._pasan(cada), js = p90(this._js, Math.min(600, this._n)), v = this._estreno;
    const baja = tarde > 0.08 ? this._abajo(tarde, agotado) : 0;
    // la primera toma mala después de subir basta para volver; si no, hacen falta varias seguidas
    const prueba = v && this.t - v.t < ESTRENO;
    this._malas = baja ? this._malas + 1 : 0;
    this._buenas = tarde <= 0.02 ? this._buenas + 1 : 0;
    if (baja && !ocupado && (prueba || this._malas >= (hz / baja >= SESENTA ? 2 : 5))) return this._pon(prueba ? v.de : baja);
    // ¿cabe una más rápida?
    const sube = tarde <= 0.02 ? this._arriba(js) : 0;
    this.quiereGrafica = sube > 0;
    const g = this._ng >= 5 ? p90(this._g, Math.min(32, this._ng)) : null;
    this._n = this._ms = this._raras = 0; this._refrescos.fill(0); // las lecturas de la gráfica siguen valiendo
    if (!sube || ocupado || this._buenas < SOBRA) return null;
    const cabe = g === null ? 0 : this._arriba(js, g);
    if (cabe) return this._pon(cabe);
    // Sin cronómetro, o con la gráfica ociosa un tercio del fotograma (entonces baja de velocidad y tarda más de lo que tardaría): solo se sabe probando
    if (this.t - this._calma < 1.5 && (g === null || g <= (0.7 * 1000 * cada) / hz)) return this._pon(sube);
    return null;
  }

  /** A qué ritmo habría que bajar: el primero en el que caben nueve de cada diez imágenes, si toca ya bajar hasta ahí. 0 = se queda. */
  _abajo(tarde, agotado) {
    const { hz, cada } = this, ultimo = Math.max(cada, Math.floor(hz / MINIMO)), media = (1000 * this._n) / this._ms;
    let a = cada + 1;
    while (a < ultimo && this._pasan(a) > 0.1) a++;
    for (; a > cada; a--) {
      const ips = hz / a;
      if (a > ultimo) continue;
      if (ips >= SESENTA) return a;
      if (!agotado) continue;
      if (ips >= CORTO ? tarde > 0.15 : media < Math.sqrt(this.ips * ips)) return a; // más cerca del ritmo de abajo que del de ahora
    }
    return 0;
  }

  /** El ritmo más rápido en el que cabe el JavaScript (y la gráfica, si se dice cuánto trabaja) y que no esté castigado, o 0. */
  _arriba(js, grafica = 0) {
    for (let a = 1; a < this.cada; a++) if (Math.max(js + 1, grafica) <= (LLENO * 1000 * a) / this.hz && !(this._veto.get(a)?.hasta > this.t)) return a;
    return 0;
  }

  _pon(a) {
    const de = this.ips;
    if (a > this.cada) {
      const v = this._veto.get(this.cada), dura = v ? v.dura * 2 : CASTIGO;
      this._veto.set(this.cada, { hasta: this.t + dura, dura });
      this._estreno = null;
    } else this._estreno = { t: this.t, de: this.cada };
    this.cada = a;
    this._malas = this._buenas = 0;
    this._salta = 0.3; // el propio cambio no cuenta
    this.quiereGrafica = false;
    this.corta();
    this.cambios++;
    return { de, a: this.ips };
  }
}
