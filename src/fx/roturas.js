// Lo que salta cuando algo se rompe: polvo de barro, tierra, hojas y pétalos, astillas y agua.
//
// No crea nada: usa las partículas y los trocitos de FXSystem, que ya están compilados. Entra por el bus:
//   suelto:rompe  { id, son, position, masa, escala, dir }   `dir`, hacia dónde iba la bala o la explosión (opcional)
//   suelto:golpe  { son, position, vel, surface }            solo los cepellones que caen fuerte dejan tierra
//   suelto:chorro { prop, position, normal, fuerza }         han perforado un depósito
import * as THREE from 'three/webgpu';

const rnd = (a, b) => a + Math.random() * (b - a);
// hojas y flores de cada planta (lineal), y cuántas suelta
const HOJAS = {
  pot_geraniums_01: [[0.07, 0.16, 0.03], [0.55, 0.03, 0.03], 12, 0.45],
  pot_geraniums_wall_01: [[0.07, 0.16, 0.03], [0.55, 0.03, 0.03], 12, 0.45],
  pot_gitanilla_01: [[0.08, 0.17, 0.04], [0.62, 0.16, 0.3], 14, 0.5],
  pot_basil_01: [[0.08, 0.2, 0.03], null, 12, 0],
  aspidistra_pot_01: [[0.04, 0.11, 0.03], null, 5, 0],
  agave_pot_01: [[0.16, 0.22, 0.12], null, 3, 0],
  palm_pot_01: [[0.08, 0.15, 0.04], null, 6, 0],
};
const TIERRA = [0.085, 0.058, 0.04], BARRO = [0.52, 0.27, 0.17], AZUL = [0.2, 0.36, 0.62], PINO = [0.46, 0.39, 0.29];
const MAX_CHORROS = 2, DURA_CHORRO = 9; // s
const _o = new THREE.Vector3();

export class Roturas {
  /** @param fx FXSystem · @param eventos bus del juego */
  constructor(fx, eventos) {
    this.fx = fx;
    this.chorros = []; // { prop, p, n, t, fuerza, suelo, debe }
    this.eventos = eventos;
    this._bajas = [['suelto:rompe', this.rompe], ['suelto:golpe', this.golpe], ['suelto:chorro', this.chorro], ['match:start', this.recoge]].map(([e, f]) => { const g = f.bind(this); eventos.on(e, g); return () => eventos.off(e, g); });
  }

  rompe({ id, son, position: p, escala = 1, dir = null }) {
    const fx = this.fx, suelo = fx._floorBelow(p, 8), hx = dir?.x ?? 0, hz = dir?.z ?? 0;
    if (son === 'madera') {
      this._astillas(p, 12, escala, hx, hz, suelo);
      this._bocanadas(p, 3, PINO, 0.16 * escala, 0.55 * escala, 0.34, hx, hz);
      return;
    }
    const barro = id === 'pot_geraniums_wall_01' ? AZUL : BARRO;
    // polvo de barro: se abre deprisa y se queda flotando; el de tierra, más oscuro, cae antes
    this._bocanadas(p, 4, [0.62, 0.47, 0.38], 0.12 * escala, 0.75 * escala, 0.42, hx, hz);
    this._bocanadas(p, 3, [0.2, 0.15, 0.11], 0.1 * escala, 0.5 * escala, 0.5, hx, hz, 1.2);
    // esquirlas de barro y terrones
    for (let i = 0, n = fx._count(9); i < n; i++) this._piedra(p, barro, rnd(0.006, 0.016) * (0.6 + escala * 0.6), 2.4, hx, hz, suelo);
    for (let i = 0, n = fx._count(16); i < n; i++) this._piedra(p, TIERRA, rnd(0.005, 0.02) * (0.6 + escala * 0.6), 1.7, hx, hz, suelo);
    for (let i = 0, n = fx._count(14); i < n; i++) { // tierra fina, en gotas que caen
      const T = fx._t(), a = Math.random() * 6.283, v = rnd(0.4, 2);
      T.x = p.x; T.y = p.y + rnd(-0.05, 0.08); T.z = p.z;
      T.vx = Math.cos(a) * v + hx; T.vy = rnd(0.3, 2.4); T.vz = Math.sin(a) * v + hz;
      T.gravity = 9.8; T.drag = 0.8; T.life = rnd(0.5, 0.9); T.size0 = T.size1 = rnd(0.008, 0.02);
      T.mode = 1; [T.r, T.g, T.b] = TIERRA; T.alpha = 0.9; T.fadeIn = 0; T.floorY = suelo; T.bounce = 0.05;
      fx.alpha.emit(T);
    }
    const H = HOJAS[id];
    if (H) for (let i = 0, n = fx._count(H[2]); i < n; i++) this._hoja(p, H[1] && Math.random() < H[3] ? H[1] : H[0], escala, hx, hz, suelo);
  }

  golpe({ son, position: p, vel }) {
    if (son !== 'tierra' || vel < 1.6) return;
    const suelo = this.fx._floorBelow(p, 1);
    for (let i = 0, n = this.fx._count(Math.min(8, vel * 2)); i < n; i++) this._piedra(p, TIERRA, rnd(0.005, 0.014), 1.1, 0, 0, suelo);
    this._bocanadas(p, 1, [0.24, 0.18, 0.13], 0.08, 0.36, 0.32, 0, 0);
  }

  _bocanadas(p, n, c, s0, s1, alfa, hx, hz, cae = 0) {
    for (let i = 0; i < this.fx._humo(n); i++) {
      const T = this.fx._t(), a = Math.random() * 6.283, v = rnd(0.2, 0.9), t = rnd(0.85, 1.12);
      T.x = p.x + rnd(-0.05, 0.05); T.y = p.y + rnd(-0.04, 0.08); T.z = p.z + rnd(-0.05, 0.05);
      T.vx = Math.cos(a) * v + hx * 0.5; T.vy = rnd(0.05, 0.6); T.vz = Math.sin(a) * v + hz * 0.5;
      T.drag = 3.2; T.gravity = cae; T.life = rnd(0.7, 1.5); T.size0 = s0; T.size1 = s1 * rnd(0.8, 1.2); T.sizePow = 2.4;
      T.r = c[0] * t; T.g = c[1] * t; T.b = c[2] * t; T.alpha = alfa; T.fadeIn = 0.03; T.fadePow = 1.3; T.ero1 = 0.75; T.rotVel = rnd(-0.8, 0.8);
      this.fx.alpha.emit(T);
    }
  }

  _piedra(p, c, s, v, hx, hz, suelo) {
    const a = Math.random() * 6.283, w = rnd(0.3, 1) * v, t = rnd(0.75, 1.2);
    this.fx.rocks.spawn(p.x + rnd(-0.06, 0.06), p.y + rnd(-0.06, 0.08), p.z + rnd(-0.06, 0.06), Math.cos(a) * w + hx, rnd(0.2, 1.1) * v, Math.sin(a) * w + hz, s, s * rnd(0.6, 1), s, rnd(5, 9), suelo, c[0] * t, c[1] * t, c[2] * t, 16, 0.18, 0.3);
  }

  /** Hoja o pétalo: una lámina que casi no pesa; el aire la frena y cae planeando. */
  _hoja(p, c, e, hx, hz, suelo) {
    const a = Math.random() * 6.283, v = rnd(0.3, 1.5), t = rnd(0.7, 1.3), s = rnd(0.7, 1.25) * (0.6 + e * 0.5);
    const i = this.fx.splinters.spawn(p.x + rnd(-0.1, 0.1), p.y + rnd(0.05, 0.3) * e, p.z + rnd(-0.1, 0.1), Math.cos(a) * v + hx * 0.8, rnd(0.6, 2.2), Math.sin(a) * v + hz * 0.8, 0.034 * s, 0.006, 0.075 * s, rnd(6, 10), suelo + 0.004, c[0] * t, c[1] * t, c[2] * t, 9, 0, 5.5);
    return i;
  }

  _astillas(p, n, e, hx, hz, suelo) {
    for (let i = 0, k = this.fx._count(n); i < k; i++) {
      const a = Math.random() * 6.283, v = rnd(0.5, 2.6), t = rnd(0.8, 1.15), s = rnd(0.025, 0.075);
      this.fx.splinters.spawn(p.x + rnd(-0.15, 0.15) * e, p.y + rnd(-0.05, 0.12), p.z + rnd(-0.1, 0.1) * e, Math.cos(a) * v + hx, rnd(0.4, 2.6), Math.sin(a) * v + hz, s, s * rnd(0.3, 0.6), s * rnd(0.3, 0.7), rnd(5, 9), suelo, PINO[0] * t, PINO[1] * t, PINO[2] * t, 20, 0.25, 0.5);
    }
  }

  /** Depósito perforado: un chorro que sale, pierde fuerza y se queda en goteo. Dos a la vez; el tercero apaga el más viejo. */
  chorro({ prop = -1, position, normal, fuerza = 1 }) {
    const c = this.chorros.find((x) => x.p.distanceToSquared(position) < 0.04);
    if (c) { c.t = Math.min(c.t, 1); return; }
    if (this.chorros.length >= MAX_CHORROS) this._cierra(this.chorros[0]);
    const n = new THREE.Vector3(normal.x, 0, normal.z).normalize(), p = new THREE.Vector3().copy(position).addScaledVector(n, 0.02);
    const suelo = this.fx._floorBelow(_o.copy(p).addScaledVector(n, 0.5), 6);
    this.chorros.push({ prop, p, n, t: 0, fuerza, suelo, debe: 0, cae: { x: p.x + n.x * 0.6, y: suelo, z: p.z + n.z * 0.6 } });
  }

  _cierra(c) { this.chorros.splice(this.chorros.indexOf(c), 1); }

  /** Una vez por fotograma. Sin chorros no hace nada. */
  update(dt) {
    for (let k = this.chorros.length - 1; k >= 0; k--) {
      const c = this.chorros[k], fx = this.fx;
      c.t += dt;
      const f = c.fuerza * Math.max(0, 1 - c.t / DURA_CHORRO) ** 0.6; // el nivel baja y con él la presión
      if (c.t > DURA_CHORRO) { this._cierra(c); continue; }
      this.eventos.emit('suelto:rueda', { clave: c, son: 'agua', position: c.cae, vel: 0.15 + 1.1 * f }); // suena donde cae
      c.debe += dt * (18 + 60 * f) * fx.quality;
      while (c.debe > 1) {
        c.debe--;
        const T = fx._t(), v = 0.4 + 3 * f, t = Math.random() * dt;
        T.x = c.p.x; T.y = c.p.y; T.z = c.p.z;
        T.vx = c.n.x * v + rnd(-0.12, 0.12); T.vy = rnd(-0.05, 0.12); T.vz = c.n.z * v + rnd(-0.12, 0.12);
        T.x += T.vx * t; T.z += T.vz * t;
        T.gravity = 9.8; T.drag = 0.1; T.life = Math.sqrt((2 * Math.max(0.1, c.p.y - c.suelo)) / 9.8) + 0.05; T.size0 = 0.011; T.size1 = 0.02;
        T.mode = 2; T.stretch = 0.045; T.r = 0.86; T.g = 0.92; T.b = 0.96; T.alpha = 0.55; T.fadeIn = 0; T.fadePow = 0.4; T.floorY = c.suelo; T.bounce = 0;
        fx.alpha.emit(T);
        if (Math.random() < 0.3) { // salpica donde cae
          const S = fx._t(), a = Math.random() * 6.283, s = rnd(0.2, 0.9), l = T.life - 0.05;
          S.x = c.p.x + T.vx * l; S.y = c.suelo + 0.02; S.z = c.p.z + T.vz * l;
          S.vx = Math.cos(a) * s; S.vy = rnd(0.5, 1.5) * (0.4 + f); S.vz = Math.sin(a) * s; S.gravity = 9.8; S.life = rnd(0.2, 0.4);
          S.size0 = S.size1 = rnd(0.006, 0.013); S.mode = 1; S.r = 0.86; S.g = 0.92; S.b = 0.96; S.alpha = 0.5; S.fadeIn = 0; S.floorY = c.suelo; S.bounce = 0;
          fx.alpha.emit(S);
        }
      }
    }
  }

  recoge() { while (this.chorros.length) this._cierra(this.chorros[0]); }
  dispose() { this.recoge(); for (const f of this._bajas) f(); this._bajas.length = 0; }
}
