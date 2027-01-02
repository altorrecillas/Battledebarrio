// La barra de una espera con varias fases: una sola, de principio a fin, que nunca retrocede.
//
// No se reparte en tramos fijos: con el mapa ya en el disco, bajarlo no es nada, y con una conexión lenta son dos minutos; un reparto fijo iría
// a toda prisa hasta la mitad para quedarse clavado, o al revés. Se lleva la cuenta de los segundos que quedan y la barra avanza en cada momento
// lo justo para llegar al final cuando se acaben. Lo que queda sale de lo que se prevé para cada fase y de cómo va la que está en marcha.
//   const b = new Barra({ mundo: 7, sombreadores: 14 }, (p) => pinta(p));   segundos, en el orden en que se hacen
//   b.avanza('mundo', 0.3); b.acaba('mundo'); … b.fin();                    una fase empieza la primera vez que se nombra

const seg = () => performance.now() / 1000;

export class Barra {
  constructor(previsto, pinta = () => {}, ahora = seg) {
    Object.assign(this, { p: 0, pinta, ahora, _t: ahora(), fases: new Map() });
    this.anade(previsto);
    this.sigue();
  }

  /** Más fases, al final; las que ya estaban cambian lo previsto, y si estaban hechas se vuelven a hacer. */
  anade(previsto) {
    for (const [nombre, s] of Object.entries(previsto)) this.fases.set(nombre, { s, k: 0, desde: null, dura: null });
  }

  /** Ya se sabe mejor lo que va a tardar una fase. */
  preve(nombre, s) { const f = this.fases.get(nombre); if (f) f.s = s; }

  /** k: cuánto lleva hecho la fase, de 0 a 1. */
  avanza(nombre, k = 0) {
    const f = this.fases.get(nombre);
    if (!f || f.dura !== null) return;
    f.desde ??= this.ahora();
    f.k = Math.max(f.k, Math.min(1, k || 0));
    this.tic();
  }

  acaba(nombre) {
    const f = this.fases.get(nombre);
    if (!f || f.dura !== null) return;
    f.dura = f.desde === null ? 0 : this.ahora() - f.desde;
    this.tic();
  }

  /** Lo que tardó una fase, en segundos; 0 si no se ha hecho. */
  dura(nombre) { return this.fases.get(nombre)?.dura || 0; }

  /** Segundos que se calcula que faltan. */
  get queda() {
    const t = this.ahora();
    let total = 0;
    for (const { s, k, desde, dura } of this.fases.values()) {
      if (dura !== null) continue;
      if (desde === null) { total += s; continue; }
      const van = t - desde;
      if (k < 0.01) { total += Math.max(s - van, 0.25 * van); continue; }
      const fiable = Math.min(1, k * 3); // los primeros pasos no dicen gran cosa del ritmo: manda lo previsto
      total += (1 - k) * ((1 - fiable) * Math.max(s, van) + fiable * van / k);
    }
    return total;
  }

  tic() {
    const t = this.ahora(), dt = Math.max(0, t - this._t);
    this._t = t;
    if (!this._reloj || !dt) return;
    this.p += (1 - this.p) * dt / (dt + this.queda + 0.05);
    this.pinta(this.p);
  }

  /** Mientras hay un aviso en pantalla el tiempo no cuenta. */
  para() { clearInterval(this._reloj); this._reloj = 0; }
  sigue() {
    if (this._reloj) return;
    this._t = this.ahora();
    this._reloj = setInterval(() => this.tic(), 100);
  }

  fin() { this.para(); this.p = 1; this.pinta(1); }
}
