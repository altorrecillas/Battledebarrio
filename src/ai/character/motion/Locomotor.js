// Piernas, cadera y tronco del soldado a partir de la base de capturas. Cada 0,1 s (o cuando cambia la intención) busca el
// fotograma que mejor continúa la pose y la trayectoria deseadas, salta a él por inercia, ajusta zancada y dirección a lo
// que hace la simulación y clava los pies. La raíz la manda el juego: aquí solo se suaviza (la persona tarda en arrancar).
import { clamp, envuelve, suave, qMul, qMulInv, qLog, qEje, Muelle, hip } from './mate.js';
import { DIM, ET, EST, HORIZONTES } from './BaseMovimiento.js';
import { busca, costeDe, reflejaConsulta, res } from './Buscador.js';
import { Inercia } from './Inercia.js';
import { Cuerpo, H, PIERNA, ROL } from './Cuerpo.js';
import { Pies } from './Pies.js';

const _b1 = new Float64Array(2), _b2 = new Float64Array(2), _b3 = new Float64Array(2);
const _t = new Float32Array(DIM), _k = new Float32Array(DIM);
const _va = new Float64Array(3), _q = new Float64Array(4);
const _pa = new Float64Array(3), _pb = new Float64Array(3);

/** Presupuesto de búsquedas por fotograma compartido por todos los soldados. */
export const turno = { libre: 3 };

export class Locomotor {
  constructor(base, reposo, { escala = 1, adap = null, semilla = 0 } = {}) {
    this.base = base;
    this.adap = adap;
    this.c = new Cuerpo(reposo, escala);
    this.pies = new Pies(this.c);
    this.e = escala;
    this.semilla = semilla;
    this.rodillera = 0.07;                                   // de la articulación de la rodilla a lo que toca el suelo (con rodilleras, más)
    const B = base.b;
    this.mapa = Int32Array.from(base.huesos, (n) => ROL.indexOf(n));
    this.in = new Inercia(B, 0.14);
    this.Q = new Float64Array(B * 4); this.Qp = new Float64Array(B * 4); this.Qd = new Float64Array(B * 4); this.Qn = new Float64Array(B * 4);
    this.W = new Float64Array(B * 3); this.Wd = new Float64Array(B * 3);
    this.p = new Float64Array(3); this.pp = new Float64Array(3); this.pd = new Float64Array(3); this.pn = new Float64Array(3);
    this.vp = new Float64Array(3); this.vd = new Float64Array(3);
    this.cons = new Float32Array(DIM);
    this.f = 0; this.esp = false; this.tb = 0; this.primera = true;
    this.x = 0; this.y = 0; this.z = 0; this.yaw = 0;      // raíz visible en el mundo
    this.vx = 0; this.vz = 0;                                // velocidad visible (mundo)
    this.wy = 0;                                             // giro visible (rad/s)
    this.ritmo = 1; this.zancada = 1; this.giroCad = 0; this.desvio = 0;
    this.rap = 0; this.modo = 0; this.agacha = 0; this.aire = 0; this.reposoT = 0; this.gira = false;
    this.incl = new Muelle(2, 9, 1); this.empuje = new Muelle(2, 13, 1); this.arranca = this.frena = 0; this.estira = new Float64Array(3);
    this.pend = 0; this.yAnt = 0; this.ySant = 0; this.vyS = 0; this.saltos = 0; this.busquedas = 0; this.tParado = 0; this.nReposo = 0; this.nSale = 0; this.enMarcha = false;
    // cómo planta los pies este soldado cuando se queda quieto: abiertos, uno adelantado, algo agazapado
    {
      const a = (k) => this._azar(k) * 2 - 1;
      this.planta0 = { ab: 0.012 + this._azar(11) * 0.03, ad: a(12) * 0.045, pelea: 0.085 + this._azar(16) * 0.04 };
      this.carga = this._azar(14) > 0.5 ? 1 : -1; this.cargaT = 1 + this._azar(15) * 5; this.peso = 0; this.pesoV = 0; this.nCarga = 0;
      this.pelea = null; this.baja1 = 0; this.baja0 = this._azar(13) * 0.035; this._planta(false);
    }
    this._ant = { vx: 0, vz: 0, modo: -1, t: 0 };
    this._pies = { x: 0, y: 0, z: 0, yaw: 0, dt: 0, bits: 0, quieto: false, rapidez: 0, vx: 0, vz: 0, hs: 0, n: null, suelo: null, agacha: 0, enSuelo: 1, pend: 0, pisa: [0, 1].map(() => ({ hay: false, t: 0, x: 0, z: 0, yaw: 0 })) };
    this._op = { pide: 0, pideE: 0, veta: 0, tope: 1e9, evitaF: -1, evitaE: false, zona: 8, soloLado: 0 };
  }

  coloca(x, y, z, yaw) {
    this.x = x; this.y = y; this.z = z; this.yaw = yaw; this.vx = this.vz = this.wy = 0;
    this.pend = 0; this.yAnt = this.ySant = y; this.vyS = 0;
    this.primera = true; this.c.torsion = null; this.in.borra(); this.empuje.fija(null); this.arranca = this.frena = 0; this.pies.reinicia(); this.ritmo = this.zancada = 1; this.giroCad = this.desvio = 0; this.estira.fill(0);
  }

  /**
   * s: { x, y, z, vx, vz (mundo), yaw, apunta (0..1), agachado, esprinta, enSuelo, n, suelo, tray, cojera, lado, lejos (0..2) }
   */
  paso(dt, s) {
    const c = this.c, B = this.base;
    c.dt = dt;
    if (this.primera) this.coloca(s.x, s.y, s.z, s.yaw);
    // ---- raíz visible: sigue a la simulación con ~0,1 s de inercia (tope 22 cm)
    if (hip(s.x - this.x, s.z - this.z) > 2.5 || Math.abs(s.y - this.y) > 3) { const p = this.primera; this.coloca(s.x, s.y, s.z, s.yaw); this.primera = p; this.primera = true; }
    const ax0 = this.vx, az0 = this.vz;
    if (dt > 0) {
      const y = 15, e = Math.exp(-y * dt);
      for (let i = 0; i < 2; i++) {
        const X = i ? 'z' : 'x', V = i ? 'vz' : 'vx';
        const d = this[X] - s[X] + s[V] * dt, dv = this[V] - s[V]; // la meta ya se ha movido este fotograma
        const j = dv + d * y;
        let o = e * (d + j * dt);
        this[V] = s[V] + e * (dv - j * y * dt);
        o = clamp(o, -0.22, 0.22);
        this[X] = s[X] + o;
      }
      // la altura se suaviza (escalones) pero sin quedarse atrás en una subida larga: lleva la velocidad vertical media
      this.vyS += (clamp((s.y - this.ySant) / dt, -4, 4) - this.vyS) * (1 - Math.exp(-dt * 9)); this.ySant = s.y;
      this.y += this.vyS * dt * (s.enSuelo ? 1 : 0);
      this.y += (s.y - this.y) * (1 - Math.exp(-dt * (s.enSuelo ? 16 : 40)));
    }
    const rap = (this.rap = hip(this.vx, this.vz));
    // pendiente que se está subiendo de verdad (vale también para escaleras, donde la normal es horizontal)
    if (dt > 0) {
      const pe = s.enSuelo ? clamp((this.y - this.yAnt) / dt / Math.max(rap, 0.6), -0.8, 0.8) : 0;
      this.pend += (pe - this.pend) * (1 - Math.exp(-dt * 6));
    }
    this.yAnt = this.y;
    // ---- hacia dónde miran las caderas: por debajo de 2 m/s, donde el cuerpo; más deprisa, hacia la marcha
    const vS = hip(s.vx, s.vz);
    const yawM = this._caderas(s.yaw, s.vx, s.vz, vS);
    const quieto = vS < 0.25 && rap < 0.35;
    let dY = envuelve(yawM - this.yaw);
    if (quieto) {
      // de pie: el cuerpo no gira hasta que la mirada se aleja; entonces gira entero
      if (Math.abs(dY) > (s.apunta > 0.6 ? 0.42 : 0.6)) this.gira = true;
      if (Math.abs(dY) < 0.06) this.gira = false;
      if (!this.gira) dY = 0;
    } else this.gira = true;
    if (dt > 0) {
      const w = quieto ? 5.5 : 11, vm = quieto ? 3.7 : 9; // muelle crítico; parado, a lo que dan los pasos
      const h = Math.min(dt, 0.05), n = Math.max(1, Math.ceil(dt / h));
      let r = -dY, v = this.wy;
      for (let i = 0; i < n; i++) { const g = dt / n; v += (-w * w * r - 2 * w * v) * g; v = clamp(v, -vm, vm); r += v * g; }
      this.wy = v; this.yaw = envuelve(this.yaw + (r + dY)); this.faltaY = -r;
    }
    // ---- arrancar y frenar: lo que la marcha va a cambiar en los próximos 0,2 s (el cuerpo se echa antes de que cambie la velocidad)
    if (dt > 0) {
      const T = s.tray, E = this.empuje, u = vS > 0.6 || !T ? 1 : 0, nx = u ? s.vx : T.vel[0], nz = u ? s.vz : T.vel[1], m = hip(nx, nz);
      let a = 0;
      if (m > 0.4 && s.enSuelo) a = ((T ? (T.vel[0] - s.vx) * nx + (T.vel[1] - s.vz) * nz : 0) / 0.2) / m;
      // ponerse a andar no pide echarse adelante; salir corriendo, sí
      E.obj[0] = suave(1.6, 4.4, a) * (1 - suave(2.2, 4, rap)) * (T ? suave(1.5, 4, hip(T.vel[6], T.vel[7])) : 1); E.obj[1] = suave(1.8, 5.5, -a) * suave(0.8, 2.6, rap);
      E.paso(dt, E.obj[0] + E.obj[1] > 0.1 ? 13 : 7, 1);
      this.arranca = clamp(E.x[0], 0, 1); this.frena = clamp(E.x[1], 0, 1);
    }
    // ---- consulta y búsqueda
    const modo = this._modo(s, vS, quieto);
    this.tb -= dt;
    const A = this._ant;
    A.t += dt;
    const cambio = modo !== A.modo || hip(s.vx - A.vx, s.vz - A.vz) > 0.7;
    const clip = B.clips[B.clipDe[Math.min(B.n - 1, Math.floor(this.f))]];
    const fin = !clip.b && this.f >= clip.i + clip.t - 3;
    if (this.primera || fin || ((this.tb <= 0 || (cambio && A.t > 0.07)) && turno.libre > 0)) {
      turno.libre--;
      this._busca(s, modo, quieto, fin || this.primera, dt);
      A.vx = s.vx; A.vz = s.vz; A.modo = modo; A.t = 0;
      this.tb = (modo === 4 || modo === 7 || modo === 3 ? 0.8 : quieto ? 0.2 : 0.11) * (s.lejos > 1 ? 3.5 : s.lejos ? 1.8 : 1);
    }
    // ---- ritmo y zancada: el clip avanza a su velocidad natural y el resto lo pone la zancada
    B.velocidad(this.f, this.esp, _va);
    const va = hip(_va[0], _va[1]) * this.e;
    let r = 1, desv = 0;
    const sy = Math.sin(this.yaw), cy = Math.cos(this.yaw);
    const vl = -cy * this.vx + sy * this.vz, vf = -sy * this.vx - cy * this.vz; // izquierda, adelante
    if (va > 0.25 && rap > 0.15) {
      r = clamp(rap / va, 0.45, 1.75);
      desv = clamp(envuelve(Math.atan2(vl, vf) - Math.atan2(_va[0], _va[1])), -1.1, 1.1) * suave(0.3, 0.9, Math.min(va, rap));
    }
    const kr = 1 - Math.exp(-dt * 9);
    const cues = Math.min(0.6, Math.abs(this.pend)) * suave(0.8, 2.5, rap); // en cuesta y escalera, pasos más cortos y seguidos
    this.ritmo += (clamp(Math.pow(r, r > 1 ? 0.75 : 0.6) * (this.cadencia || 1) * (1 + 0.55 * cues + 0.2 * this.frena), 0.78, 1.36 + 0.3 * cues) - this.ritmo) * kr;
    // rodilla en tierra y ya asentado: la toma corta casi se detiene en vez de repetirse (la vida la ponen respiración y arma)
    if (modo === 3 && this.reposoT > 1) this.ritmo += (0.12 - this.ritmo) * kr * 2;
    this.zancada += (clamp(r / this.ritmo, 0.55, 1.22) - this.zancada) * kr;
    this.desvio += (desv - this.desvio) * (1 - Math.exp(-dt * 10));
    // ---- avanza el clip
    let f = this.f + dt * B.hz * this.ritmo;
    const cl = B.clips[B.clipDe[Math.floor(this.f)]];
    if (f >= cl.i + cl.t - 1) f = cl.b ? cl.i + ((f - cl.i) % (cl.t - 1)) : cl.i + cl.t - 1.001;
    this.f = f;
    // ---- pose: clip + desfase que se apaga
    B.muestra(f, this.esp, this.Q, this.p, this.adap);
    this.in.aplica(dt, this.Q, this.p);
    this._velocidades(dt);
    // ---- al cuerpo
    const L = c.L;
    for (let b = 0; b < this.mapa.length; b++) { const i = this.mapa[b] * 4, k = b * 4; L[i] = this.Q[k]; L[i + 1] = this.Q[k + 1]; L[i + 2] = this.Q[k + 2]; L[i + 3] = this.Q[k + 3]; }
    c.p[0] = this.p[0] * this.e; c.p[1] = this.p[1] * this.e; c.p[2] = this.p[2] * this.e;
    // inclinación por aceleración (la captura ya trae la suya en arranques; esto cubre los cambios que no tiene)
    if (dt > 0) {
      const al = (-cy * (this.vx - ax0) + sy * (this.vz - az0)) / dt, af = (-sy * (this.vx - ax0) - cy * (this.vz - az0)) / dt;
      // y la cuesta: cuerpo hacia delante al subir, atrás al bajar
      let cu = 0;
      if (s.n && s.n.y > 0.2 && s.enSuelo) cu = clamp((s.n.x * sy + s.n.z * cy) / s.n.y, -0.6, 0.6) * suave(0.3, 2, rap);
      this.incl.obj[0] = clamp(af * 0.011, -0.11, 0.13) * (1 - this.frena) + cu * (cu > 0 ? 0.42 : 0.25); this.incl.obj[1] = clamp(al * 0.011, -0.1, 0.1);
      this.incl.paso(dt);
    }
    c.fk(0);
    if (Math.abs(this.desvio) > 1e-3) c.gira(0, 0, 1, 0, this.desvio);
    // al frenar, el cuerpo entero se echa atrás sobre unos pies que van por delante; al arrancar, se deja caer hacia delante
    c.gira(0, 1, 0, 0, this.incl.x[0] * 0.6 + (this.arranca * 0.06 - this.frena * 0.095) * (this.lado < 0 ? -0.6 : 1)); c.gira(0, 0, 0, 1, -this.incl.x[1] * 0.6);
    c.fkPiernas();
    for (let i = 1; i < 6; i++) c.fk(i);
    c.fk(6); c.fk(7);
    if (Math.abs(this.desvio) > 1e-3) {
      // el tronco deshace el giro de la cadera
      const W = [0.35, 0.7, 1];
      for (let i = 1; i < 8; i++) { c.pos(i); c.gira(i, 0, 1, 0, -this.desvio * (i < 4 ? W[i - 1] : 1)); }
    }
    // ---- zancada: separa o junta los pies respecto a la cadera, en la dirección de la marcha
    //      (estiramiento como matriz simétrica suavizada: ni signo ni saltos cuando la marcha frena o se da la vuelta)
    {
      const Z = this.estira, a = Math.atan2(_va[0], _va[1]) + this.desvio, dx = Math.sin(a), dz = Math.cos(a), k = (this.zancada - 1) * suave(0.1, 0.5, va);
      Z[0] += (k * dx * dx - Z[0]) * kr; Z[1] += (k * dx * dz - Z[1]) * kr; Z[2] += (k * dz * dz - Z[2]) * kr;
      const P = c.P, kt = Math.min(0, Z[0] + Z[2]);
      const mx = (P[H.thigh_l * 3] + P[H.thigh_r * 3]) / 2, mz = (P[H.thigh_l * 3 + 2] + P[H.thigh_r * 3 + 2]) / 2;
      for (let q = 0; q < 2; q++) {
        const ft = PIERNA[q][2] * 3, ba = PIERNA[q][3] * 3, x = P[ft] - mx, z = P[ft + 2] - mz;
        const ex = Z[0] * x + Z[1] * z, ez = Z[1] * x + Z[2] * z;
        P[ft] += ex; P[ft + 2] += ez; P[ba] += ex; P[ba + 2] += ez;
        // zancada más corta: el pie en vuelo sube menos
        const h = P[ba + 1] - 0.02; if (h > 0) { P[ft + 1] += h * kt * 0.6; P[ba + 1] += h * kt * 0.6; }
      }
    }
    // ---- agachado: la base no baja tanto; la pelvis baja lo que falte
    const baja = s.agachado && !(B.marcas[Math.floor(f)] & (EST.rodilla_l | EST.rodilla_r | EST.cuclillas));
    const meta = baja ? clamp(c.p[1] - 0.68 * this.e, 0, 0.32) : 0;
    this.agacha += (meta - this.agacha) * (1 - Math.exp(-dt * 8));
    this.aire += ((s.enSuelo ? 0 : 1) - this.aire) * (1 - Math.exp(-dt * (s.enSuelo ? 16 : 9)));
    const P = this._pies;
    P.x = this.x; P.y = this.y; P.z = this.z; P.yaw = this.yaw; P.dt = dt;
    P.bits = B.contactos(f, this.esp);
    P.quieto = quieto && this.reposoT > 0.3 && (this.gira || !!(B.marcas[Math.floor(f)] & EST.reposo)); // girando parado los pasos los da Pies
    P.rapidez = rap; P.pend = this.pend; P.n = s.n; P.vx = this.vx; P.vz = this.vz; P.wy = this.wy; P.falta = this.gira ? this.faltaY || 0 : 0;
    // suelo bajo la raíz visible: el de la simulación más lo que sube la cuesta entre las dos
    P.hs = s.y - this.y - (s.n && s.n.y > 0.2 ? (s.n.x * (this.x - s.x) + s.n.z * (this.z - s.z)) / s.n.y : 0); P.suelo = s.lejos ? null : s.suelo; P.agacha = this.agacha + this.baja0 * (P.quieto && modo !== 3 ? 1 : 0);
    // apuntando se planta de otra manera: pie izquierdo delante, piernas abiertas y rodillas flexionadas
    {
      const ap = s.apunta > (this.pelea ? 0.35 : 0.6) && modo !== 3;
      if (ap !== this.pelea && (quieto ? this.reposoT > 0.12 : true)) this._planta(ap);
      const m = quieto && this.pelea && modo !== 3 ? 0.04 * this.e : 0;
      this.baja1 += (m - this.baja1) * (1 - Math.exp(-dt * 7)); P.agacha += this.baja1 + (this.frena * 0.05 + this.arranca * 0.02) * this.e * (s.agachado ? 0.3 : 1);
    }
    // reparte el peso: la cadera se va sobre una pierna y, al cabo de unos segundos, sobre la otra
    {
      const q = quieto && this.reposoT > 0.8 && modo !== 3 && !this.gira, ap = s.apunta > 0.55;
      if ((this.cargaT -= dt) < 0) { this.carga = -this.carga; this.cargaT = 4 + this._azar(20 + this.nCarga++) * 4; }
      const m = q ? this.carga * (ap ? 0.013 : 0.03) * this.e : 0, y = 3.2, h = Math.min(dt, 0.05);
      this.pesoV += ((m - this.peso) * y * y - 2 * y * this.pesoV) * h; this.peso += this.pesoV * h; P.lado = this.peso;
    }
    P.rodilla = modo === 3 && B.marcas[Math.floor(f)] & (this.esp ? EST.rodilla_l : EST.rodilla_r) ? this.rodillera * this.e : 0;
    P.enSuelo = 1 - this.aire;
    this.reposoT = quieto ? this.reposoT + dt : 0;
    if (P.suelo && rap > 0.4) this._pisara(f, P); else P.pisa[0].hay = P.pisa[1].hay = false;
    this.pies.resuelve(P);
    this.primera = false;
  }

  /** Dónde deja los pies parado (respecto a la captura): de descanso o plantado para disparar. */
  _planta(pelea) {
    const A = this.pies.pie, o = this.planta0, ab = o.ab + (pelea ? 0.03 : 0), ad = pelea ? o.pelea + o.ad * 0.4 : o.ad;
    this.pelea = pelea;
    for (let s = 0; s < 2; s++) { const p = A[s], k = s ? -1 : 1; p.bx = p.mx = ab * k; p.bz = p.mz = ad * k; p.pide = true; p.rev = false; p.veces = 0; }
  }

  /** Dónde y cuándo pisará cada pie que va por el aire: la captura ya lo sabe (sirve para colocarlo en los escalones). */
  _pisara(f, P) {
    const B = this.base, f0 = Math.floor(f);
    for (let s = 0; s < 2; s++) {
      const o = P.pisa[s], st = this.esp ? 1 - s : s, mk = 3 << (st * 2);
      o.hay = false;
      if ((P.bits >> (s * 2)) & 3) continue;
      let g = f0 + 1; const z = Math.min(B.n - 1, f0 + 22);
      while (g < z && !(B.marcas[g] & mk) && B.clipDe[g] === B.clipDe[f0]) g++;
      if (!(B.marcas[g] & mk)) continue;
      const t = (g - f) / B.hz / Math.max(0.3, this.ritmo);
      this._bola(g, st, _b1); this._bola(f0, st, _b2); this._bola(f0 + 1, st, _b3);
      // lo que ahora mismo se aparta la pose de la captura (inercia, inclinación) aún quedará en parte al pisar
      const u = f - f0, ba = PIERNA[s][3] * 3, q = Math.exp(-t * 3);
      const x = _b1[0] + (this.c.P[ba] - _b2[0] * (1 - u) - _b3[0] * u) * q, y = _b1[1] + (this.c.P[ba + 2] - _b2[1] * (1 - u) - _b3[1] * u) * q;
      const yaw = this.yaw + this.wy * t, sy = Math.sin(yaw), cy = Math.cos(yaw);
      o.x = this.x + this.vx * t - cy * x - sy * y; o.z = this.z + this.vz * t + sy * x - cy * y;
      o.t = t; o.yaw = yaw + this.desvio; o.hay = true;
    }
  }

  /** Bola del pie en el fotograma g (en el plano, ejes de la raíz) con la zancada y el giro de cadera de ahora. */
  _bola(g, st, out) {
    const B = this.base, Z = this.estira, E = this.e, k = this.esp ? -1 : 1, cd = Math.cos(this.desvio), sd = Math.sin(this.desvio);
    g = Math.min(B.n - 1, g);
    const px = B.pelvis[g * 3] * k * E, pz = B.pelvis[g * 3 + 2] * E, x = B.pie[g * 6 + st * 3] * k * E - px, y = B.pie[g * 6 + st * 3 + 2] * E - pz;
    const a = cd * x + sd * y, b = -sd * x + cd * y;
    out[0] = px + a + Z[0] * a + Z[1] * b; out[1] = pz + b + Z[1] * a + Z[2] * b;
  }

  /** Orientación deseada de las caderas según la velocidad. */
  _caderas(yaw, vx, vz, v, futuro = false) {
    if (v < 1.2) { if (!futuro) this.lado = 0; return yaw; }
    const a = envuelve(Math.atan2(-vx, -vz) - yaw); // dirección de la marcha respecto al cuerpo (+ = izquierda)
    // corre de frente o de espaldas; histéresis para no dudar en el lateral puro
    const m = Math.abs(a);
    let l = this.lado;
    if (!l) l = m > 1.9 ? -1 : 1;
    else if (l > 0 && m > 2.2) l = -1;
    else if (l < 0 && m < 1.6) l = 1;
    if (!futuro) this.lado = l;
    const o = l > 0 ? a : envuelve(a - Math.PI);
    return yaw + clamp(o, -1.25, 1.25) * suave(1.2, 2.4, v);
  }

  _modo(s, v, quieto) {
    if (s.cojera > 0.35 && v < 2.6 && !quieto) return s.lado === 'l' ? 5 : 6;
    if (s.agachado) return quieto ? 3 : 2;
    const pie = quieto && this.reposoT > 0.35; // ya parado: solo posturas de reposo
    if (s.apunta > 0.55 && v < 1.9) return pie ? 7 : 1; // arma al hombro, despacio
    return pie ? 4 : 0;
  }

  _busca(s, modo, quieto, forzada, dt) {
    const B = this.base, q = this.cons, rap0 = this.rap;
    // --- pose actual (la del clip) + trayectoria deseada
    const f0 = Math.min(B.n - 1, Math.floor(this.f));
    if (this.primera) { _k.fill(0); for (let d = 16; d < DIM; d++) _k[d] = 0; } else {
      const k = f0 * DIM;
      for (let d = 0; d < DIM; d++) _t[d] = B.x[k + d] / B.escala[d] + B.media[d];
      if (this.esp) reflejaConsulta(_t, _k); else _k.set(_t);
    }
    this._trayectoria(s, _k, quieto);
    for (let d = 0; d < DIM; d++) q[d] = (_k[d] - B.media[d]) * B.escala[d];
    if (this.primera) for (let d = 16; d < DIM; d++) q[d] = d < 22 ? (NEUTRO[d - 16] - B.media[d]) * B.escala[d] : (0 - B.media[d]) * B.escala[d];
    // --- filtros
    const o = this._op;
    o.pide = o.pideE = 0;
    o.veta = ET.cojo_l | ET.cojo_r | EST.cuclillas | EST.rodilla_l | EST.rodilla_r;
    if (modo === 1) o.pide = o.pideE = EST.arma;
    else if (modo === 2) o.pide = o.pideE = EST.bajo;
    else if (modo === 3) { o.pide = EST.rodilla_r; o.pideE = EST.rodilla_l; o.veta = ET.cojo_l | ET.cojo_r; } // rodilla derecha en tierra
    else if (modo === 5) { o.pide = ET.cojo_l; o.pideE = ET.cojo_r; o.veta = 0; }
    else if (modo === 6) { o.pide = ET.cojo_r; o.pideE = ET.cojo_l; o.veta = 0; }
    else if (modo === 4) { o.pide = o.pideE = EST.reposo; o.veta |= EST.bajo; }
    else if (modo === 7) { o.pide = o.pideE = EST.reposo | EST.arma; }
    else o.veta |= EST.bajo;
    if (quieto) this.enMarcha = false;
    // --- de pie y quieto: la toma larga sigue sola (respira y reparte el peso); se cambia de vez en cuando
    const parado = modo === 4 || modo === 7 || modo === 3;
    if (!forzada && parado && !this.primera && (B.marcas[f0] & (this.esp ? o.pideE : o.pide)) === (this.esp ? o.pideE : o.pide) && (this.tParado += 0.8) < 9) return;
    this.tParado = 0;
    // --- de pie: directamente a una de las tomas largas de reposo (cada soldado la suya, por un sitio distinto); los pies se recolocan solos
    if (modo === 4 || modo === 7) {
      const T = reposos(B)[modo === 7 ? 1 : 0], esp = modo === 4 && this._azar(3) > 0.5;
      if (T.length) {
        for (const t of T) if (!this.primera && f0 >= t[0] && f0 < t[0] + t[1] - 20) { this.tParado = -4; return; }
        const t = T[Math.min(T.length - 1, Math.floor(this._azar(1 + this.nReposo) * T.length))];
        this._salta(t[0] + Math.floor(this._azar(2 + this.nReposo++) * Math.max(1, t[1] - 100)), esp, 0.3);
        return;
      }
    }
    // --- seguir donde está
    let sigue = 1e9;
    const m = B.marcas[f0];
    const cumple = !this.primera && (m & o.veta) === 0 && (((m & (this.esp ? o.pideE : o.pide)) === (this.esp ? o.pideE : o.pide)));
    if (!forzada && cumple) {
      let c = q;
      if (this.esp) { reflejaConsulta(q, _t); c = _t; }
      sigue = costeDe(B, c, f0) * (quieto ? 0.45 : 0.8) - (quieto ? 1.2 : 0.12);
      // mientras arranca o frena, si ya va por una toma de arranque o de parada no la deja por poco
      if (m & (this.frena > 0.3 ? ET.frenada : this.arranca > 0.3 ? ET.arranque : 0)) sigue *= 0.55;
      if (sigue < 0.02) sigue = 0.02;
    }
    o.tope = sigue; o.evitaF = this.primera ? -1 : f0; o.evitaE = this.esp; o.zona = forzada ? 3 : 10;
    this.busquedas++;
    // cambiando de velocidad: primero entre las tomas que de verdad arrancan o se paran, que con algo peor de coste ya ganan
    const et = parado ? 0 : this.frena > 0.3 ? ET.frenada : this.arranca > 0.3 ? ET.arranque : 0;
    // al echar a andar cada uno sale con su pie: si no, tres soldados que arrancan a la vez parecen el mismo
    const sale = !parado && !quieto && !forzada && rap0 < 0.8 && !this.enMarcha;
    if (!quieto) this.enMarcha = true;
    if (sale) o.soloLado = this._azar(30 + this.nSale++) > 0.5 ? 2 : 1;
    let ef = -1, ee = false, ec = 0;
    if (et) {
      o.pide |= et; o.pideE |= et;
      busca(B, q, o);
      o.pide &= ~et; o.pideE &= ~et;
      if (res.f >= 0) { ef = res.f; ee = res.espejo; ec = res.coste; o.tope = ec * 0.55; }
    }
    busca(B, q, o); o.soloLado = 0;
    if (res.f < 0 && ef >= 0) { res.f = ef; res.espejo = ee; res.coste = ec; }
    if (res.f < 0 && forzada) { // sin candidatos con ese filtro: lo mejor que haya
      o.pide = o.pideE = 0; o.veta = EST.cuclillas | ET.cojo_l | ET.cojo_r; o.tope = 1e9;
      busca(B, q, o);
    }
    this.coste = Math.sqrt(res.coste);
    if (res.f < 0) return;
    // cuánto tarda en apagarse el desfase: al suelo se baja con calma y, corriendo, los pasos piden que se vaya antes
    this._salta(res.f, res.espejo, modo === 3 ? 0.17 : rap0 > 1 ? 0.09 : 0.14);
  }

  /** 0..1 fijo por soldado. */
  _azar(k) { const x = Math.sin((this.semilla * 13.7 + k) * 78.233 + 3.1) * 43758.5453; return x - Math.floor(x); }

  _salta(f, esp, vida = 0.14) {
    const B = this.base;
    const pri = this.primera;
    this.in.vida = vida;
    // destino y su velocidad
    B.muestra(f, esp, this.Qd, this.pd, this.adap);
    B.muestra(f + 1 < B.n ? f + 1 : f, esp, this.Qn, this.pn, this.adap);
    if (!pri) {
      for (let b = 0; b < B.b; b++) { qMulInv(_q, 0, this.Qn, b * 4, this.Qd, b * 4); qLog(this.Wd, b * 3, _q, 0); this.Wd[b * 3] *= B.hz; this.Wd[b * 3 + 1] *= B.hz; this.Wd[b * 3 + 2] *= B.hz; }
      for (let i = 0; i < 3; i++) this.vd[i] = (this.pn[i] - this.pd[i]) * B.hz;
      this.in.salta(this.Q, this.W, this.Qd, this.Wd, this.p, this.vp, this.pd, this.vd);
    } else this.in.borra();
    this.f = f; this.esp = esp; this.saltos++;
  }

  /** Velocidad angular de lo que se ve (para el siguiente salto). */
  _velocidades(dt) {
    if (dt > 1e-4 && !this.primera) {
      const i1 = 1 / dt;
      for (let b = 0; b < this.base.b; b++) {
        qMulInv(_q, 0, this.Q, b * 4, this.Qp, b * 4); qLog(this.W, b * 3, _q, 0);
        this.W[b * 3] *= i1; this.W[b * 3 + 1] *= i1; this.W[b * 3 + 2] *= i1;
      }
      for (let i = 0; i < 3; i++) this.vp[i] = (this.p[i] - this.pp[i]) * i1;
    } else { this.W.fill(0); this.vp.fill(0); }
    this.Qp.set(this.Q); this.pp.set(this.p);
  }

  /** Trayectoria deseada en ejes de la raíz visible, a escala de la base. */
  _trayectoria(s, k, quieto) {
    const sy = Math.sin(this.yaw), cy = Math.cos(this.yaw), T = s.tray;
    const top = TOPE_V;
    let px = 0, pz = 0, tA = 0, pxw = this.x, pzw = this.z;
    for (let h = 0; h < 4; h++) {
      const t = HORIZONTES[h];
      let dx, dz, y, vx, vz;
      if (T) { dx = T.pos[h * 3] - pxw; dz = T.pos[h * 3 + 2] - pzw; pxw += dx; pzw += dz; vx = T.vel[h * 2]; vz = T.vel[h * 2 + 1]; y = T.yaw[h]; }
      else { vx = s.vx; vz = s.vz; const u = t - tA; dx = vx * u + (h ? 0 : s.x - this.x); dz = vz * u + (h ? 0 : s.z - this.z); y = s.yaw; }
      const u = t - tA;
      tA = t;
      const v = hip(vx, vz);
      // por encima de lo que hay capturado, la consulta pide el máximo: el resto lo ponen ritmo y zancada
      const d = hip(dx, dz) / u, g = d > top ? top / d : 1;
      const ex = (dx * g) / this.e, ez = (dz * g) / this.e;
      px += -cy * ex + sy * ez; pz += -sy * ex - cy * ez;
      let yd = quieto && !this.gira ? 0 : envuelve(this._caderas(y, vx, vz, v, true) - this.yaw);
      // el cuerpo no llega antes que su propio muelle
      yd *= suave(0, 0.45, t) * 0.5 + 0.5 * Math.min(1, t / 0.5);
      if (quieto && !this.gira) { px = pz = 0; }
      k[h * 2] = px; k[h * 2 + 1] = pz; k[8 + h * 2] = Math.sin(yd); k[9 + h * 2] = Math.cos(yd);
    }
  }
}

/** Tramos de reposo de más de 4 s de la base: [de pie, de pie con el arma al hombro], cada uno [fotograma, largo]. */
function reposos(B) {
  if (B.reposos) return B.reposos;
  const haz = (pide, veta) => {
    const R = [];
    for (let i = 0, i0 = -1; i <= B.n; i++) {
      const ok = i < B.n && (B.marcas[i] & pide) === pide && !(B.marcas[i] & veta) && (i0 < 0 || B.clipDe[i] === B.clipDe[i - 1]);
      if (ok) { if (i0 < 0) i0 = i; } else if (i0 >= 0) { if (i - i0 > B.hz * 4) R.push([i0, i - i0]); i0 = -1; }
    }
    return R;
  };
  const no = EST.cuclillas | EST.rodilla_l | EST.rodilla_r;
  return (B.reposos = [haz(EST.reposo, EST.bajo | no), haz(EST.reposo | EST.arma, no)]);
}

const TOPE_V = 5.0;
const NEUTRO = [0.13, 0.03, 0.12, -0.13, 0.03, 0.02];
void qMul; void qEje; void _va; void _pa; void _pb;
