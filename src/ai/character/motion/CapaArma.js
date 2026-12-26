// Capa del arma y de la vida: encima del cuerpo capturado decide hacia dónde miran pecho y cabeza, sostiene el arma en la
// postura que toca (baja, preparada, al hombro, cruzada al esprintar), lleva las manos a su sitio con los codos abajo,
// absorbe el retroceso con hombros y tronco, y cuenta recarga, granada, cerrojo, señas y respiración por fases.
// Trabaja en el espacio «cuerpo» (Cuerpo.js): +Z adelante, +X a su izquierda, metros.
import { clamp, envuelve, lerp, suave, ruido, qMul, qMulInv, qInvMul, qRot, qRotInv, qEje, qBase, qMezcla, qLog, qExp, qNorm, Muelle, hip } from './mate.js';
import { H } from './Cuerpo.js';
import { DEDOS } from './armas3p.js';

const G2R = Math.PI / 180;
const _q = new Float64Array(4), _q2 = new Float64Array(4), _q3 = new Float64Array(4), _r = new Float64Array(3), _v = new Float64Array(3), _w = new Float64Array(3);
const _d = new Float64Array(4), _dc = new Float64Array(4), _dh = new Float64Array(4), _qf = new Float64Array(4), _c = new Float64Array(12), _e = new Float64Array(9);
const ARMA0 = Float64Array.of(0, 1, 0, 0); // del espacio del arma al del cuerpo, apuntando al frente
const FR = [0.3, 0.66, 1];                 // reparto del giro del tronco en la columna

/** R = Ry(giro) · Rx(inclinación hacia delante) · Rz(-ladeo a la izquierda) */
function compone(o, y, p, r) {
  qEje(o, 0, 0, 1, 0, y);
  qEje(_qf, 0, 1, 0, 0, p); qMul(o, 0, o, 0, _qf, 0);
  if (r) { qEje(_qf, 0, 0, 0, 1, -r); qMul(o, 0, o, 0, _qf, 0); }
}
/** Inversa de compone: [giro, inclinación, ladeo] */
function descompone(q, o) {
  _v[0] = 0; _v[1] = 0; _v[2] = 1; qRot(_v, 0, q, 0, _v, 0);
  const y = Math.atan2(_v[0], _v[2]);
  _w[0] = 0; _w[1] = 1; _w[2] = 0; qRot(_w, 0, q, 0, _w, 0);
  const s = Math.sin(y), c = Math.cos(y);
  const ux = c * _w[0] - s * _w[2], uz = s * _w[0] + c * _w[2];
  o[0] = y; o[1] = Math.atan2(uz, hip(_w[1], ux)); o[2] = Math.atan2(ux, _w[1]);
}

// posturas: culata respecto al hueco del hombro (izquierda, arriba, adelante) y giro del arma: izquierda, arriba, alabeo; cuánto sigue a la mira
const POSTURA = {
  hombro: [0, 0, 0, 0, 0, 0, 1],
  preparada: [0.015, -0.035, 0.0, 9, -27, -4, 0.55],
  baja: [0.03, -0.1, 0.01, 24, -47, -10, 0.2],
  cruzada: [-0.06, -0.24, 0.0, 74, 20, 20, 0],
  recogida: [0.02, -0.1, -0.13, 24, -40, -8, 0], // la pistola al correr: recogida ante el pecho, cañón al suelo
  recarga: [0.02, -0.06, 0.03, 13, 8, -20, 0.15],
  granada: [0.03, -0.12, 0.0, 30, -44, -12, 0],
};

// encare de un arma larga: hueco del hombro respecto a la articulación (dentro, arriba, delante) y lo que ponen el cuerpo y la cabeza para llegar a la mira;
// sin encarar: roce, lo que se aparta del chaleco (m); torso, medio ancho y fondo que esquiva el codo, con el grueso del brazo, y cuánto le importa
export const AJ = { hueco: [0.05, 0.006, 0.072], alza: 0.02, perfil: 0.1, pecho: 0.15, sube: 13, junta: 0.3, ladea: 0.35, tope: 0.55, holgura: 0.034, roce: [0.02, 0.06], torso: [0.23, 0.285, 600] };

export class CapaArma {
  constructor(cuerpo, manos, ojo, semilla = 0) {
    this.c = cuerpo;
    this.manos = manos;               // [izq, der] → { q: ejes anatómicos en el hueso, palma: [3] }
    this.ojo = ojo;                   // ojo derecho respecto al hueso Head en reposo (ejes del cuerpo)
    this.cuello = new Float64Array(2);  // ladeo y flexión de más para llevar el ojo a la mira
    this.error = new Float64Array(3);   // lo que le queda al ojo para estar en la línea de mira (cuerpo, m)
    const z = (n) => { const x = Math.sin((semilla + 1) * 127.1 + n * 311.7) * 43758.5453; return (x - Math.floor(x)) * 2 - 1; };
    this.s = semilla;
    // cada soldado, su manera: perfilado, inclinación del arma, dónde lleva el cañón, cabeza, ritmo
    this.yo = { perfil: (-21 + z(1) * 6) * G2R, alabeo: z(2) * 2.5, prep: z(3) * 6, baja: z(4) * 9, lado: z(5) * 7, cabeza: z(6) * 3 * G2R, resp: 1 + z(7) * 0.15, tronco: z(8) * 2.5 * G2R, codo: z(9) * 0.12 };
    this.sep = 0; this.fase = [0, 0];     // lo que el arma se aparta del chaleco; vaivén de la zancada y su velocidad
    this.m = new Muelle(7, 11, 0.82);  // postura
    this.m.fija(POSTURA.preparada);
    this.vaiven = [0, 0, 0]; this.pesoArma = new Muelle(6, 11, 0.55); // el arma llega tarde: x, y, z, giro, cabeceo
    this.golpe = new Muelle(4, 21, 0.75); // retroceso: atrás, sube, tronco, lado
    this.dano = new Muelle(4, 11, 0.6);  // impactos: adelante, lado, cabeza
    this.mirada = new Muelle(2, 9, 0.95); // cabeza: giro y cabeceo de más (mirar alrededor)
    this.tronco = new Muelle(3, 8.5, 0.95); // pecho: giro, inclinación, ladeo
    this.lento = [0, 0, 0]; this.fijo = false;
    this.apunta = 0; this.corre = 0; this.esfuerzo = 0; this.fr = 0; this.asomo = 0; this.peek = 0;
    this.t = semilla * 3.7;
    this.arma = { q: new Float64Array(4), p: new Float64Array(3) };
    this.ag = null;
    this.acc = null;                  // acción en curso { tipo, t, dur, … }
    this.gesto = null; this.gT = 1 + (z(10) + 1) * 2.2;
    this.dedos = [new Float64Array(20), new Float64Array(20)]; // 5 dedos × 3 falanges y lo que se abre cada dedo
    this.dedosObj = ['guarda', 'empuna'];
    for (let i = 0; i < 2; i++) this._dedos(i, i ? 'empuna' : 'guarda', 1);
    this.mI = { p: new Float64Array(3), q: new Float64Array(4) }; this.mD = { p: new Float64Array(3), q: new Float64Array(4) };
    this.cargador = 0;                // 0 en el arma, 1 en la mano, 2 guardado
    this.mag = { q: new Float64Array(4), p: new Float64Array(3) }; this._agarraMag = null;
    this.enMano = 0;                  // 1 granada en la derecha, 2 cartucho en la izquierda
    // corte de un gesto o de una acción: la mano no salta, lleva la diferencia y la va perdiendo
    this.flanco = { ant: 0, v: 0, v0: 0, t: 0, hay: false };
    this.lanza = [0, 0]; this.corte = false; this.resto = [0, 1].map(() => ({ t: 9, v: new Float64Array(6), p: new Float64Array(3), q: new Float64Array([0, 0, 0, 1]), hay: false }));
    this.qMano = [0, 1].map(() => ({ q: new Float64Array(4), hay: false }));
    this.recto = 0; this.cae = 0; this.caeT = 0;
    this.vAnt = [0, 0, 0]; this.yAnt = 0; this.mira = [0, 0];
    this.fallo = [0, 0];
    this.codo = [0, 0]; this.perf = 0; this.apu = 0; this.libre = [0, 0]; this.alza = [0, 0]; // giro de cada codo alrededor de hombro-muñeca; perfilado del tronco ya aplicado
  }

  coge(ag) {
    // de la culata a la mano de apoyo: cuanto más lejos, más de perfil se pone (el hombro izquierdo se adelanta)
    this.largo = ag?.tipo === 'corto' ? 0 : suave(0.36, 0.6, (ag?.culata?.[2] ?? 0.25) - (ag?.izda?.p?.[2] ?? -0.25));
    if (ag && !ag.cuerpo && ag.tipo !== 'corto') { // costado del arma, de la culata a la mano de apoyo, arriba y abajo
      const z0 = ag.culata[2], z1 = (ag.izda?.p?.[2] ?? -0.25) - 0.06, y0 = ag.culata[1], y1 = ag.dcha?.p?.[1] ?? -0.05, C = []; for (let i = 0; i < 6; i++) { const u = i / 5, z = z0 + (z1 - z0) * u; for (const l of [-0.028, 0.028]) C.push(l, y0, z, l, lerp(y0 - 0.1, Math.min(y1, y0 - 0.05) + 0.02, Math.min(1, u * 2)), z); }
      ag.cuerpo = Float64Array.from(C);
    }
    this.ag = ag; this.acc = this.gesto = null; this.cargador = this.enMano = 0; this._agarraMag = null; this.corte = true; }

  // ------------------------------------------------------------------ sucesos
  dispara(f = 1) {
    const k = Math.min(1.6, f), R = this.ag?.golpe || [1, 1], v = 0.8 + Math.random() * 0.4;
    // [0] m hacia atrás, [1] rad de boca arriba, [2] tronco y hombro, [3] rad de lado (picos por disparo ≈ v/46)
    this.golpe.v[0] += 0.42 * k * R[0]; this.golpe.v[1] += 0.85 * k * R[1] * v; this.golpe.v[2] += 0.6 * k * R[0]; this.golpe.v[3] += (Math.random() - 0.4) * 0.6 * k * R[1];
    this.tiro = 0.12;
    if (this.gesto) { this.gesto = null; this.corte = true; }
    if (!this.acc && this.ag?.corredera) this.acc = { tipo: 'corredera', t: -0.12, dur: 0.62 };
    if (!this.acc && this.ag?.palanca) this.acc = { tipo: 'palanca', t: -0.22, dur: 1.05 };
  }

  golpea(adelante, lado, cabeza, cae = 0) {
    this.dano.v[0] += adelante; this.dano.v[1] += lado; this.dano.v[2] += cabeza;
    if (cae > 0) { this.cae = Math.max(this.cae, cae); this.caeT = 0.28; } // el cañón se le va al suelo un momento
  }

  recarga(dur, def) {
    const r = def?.reload || {}, a = { tipo: 'recarga', t: 0, dur, estilo: r.style || 'mag' };
    const E = r.empty, T = r.tactical;
    a.vacia = !!(E && T && dur > T.time * 1.06 && E.time > T.time);
    const L = (a.vacia ? E : T) || { time: 2.1, magOut: 0.42, magIn: 1.28 };
    const k = 1 / (L.time || 2.1);
    a.sale = (L.magOut ?? 0.42) * k; a.entra = (L.magIn ?? 1.28) * k; a.cierra = (L.bolt && L.bolt > L.magIn ? L.bolt : 0) * k;
    a.palanca = r.style === 'boltmag' ? [(L.bolt ?? 0.35) * k, (L.boltSeat ?? 2.45) * k] : null;
    if (r.style === 'shells') {
      a.ini = (r.start ?? 0.38) / dur; a.ciclo = (r.perShell ?? 0.45) / dur; a.mete = (r.shellInsert ?? 0.28) / dur;
      a.fin = 1 - (r.end ?? 0.36) / dur;
    }
    this.corte = true; this.gesto = null; this.acc = a; this._agarraMag = null; this.cargador = 0;
  }

  granada(dur = 1.25) { this.corte = true; this.cargador = 0; this._agarraMag = null; this.gesto = null; this.acc = { tipo: 'granada', t: 0, dur }; }

  reinicia() {
    this.acc = null; this.gesto = null; this.cargador = 0; this.enMano = 0; this.fijo = false; this.corte = false;
    for (const m of this.resto) { m.t = 9; m.hay = false; }
    this.flanco.hay = false; this.flanco.v = this.flanco.v0 = 0; this.lanza[0] = this.lanza[1] = 0;
    for (const m of [this.pesoArma, this.golpe, this.dano, this.mirada]) m.fija(null);
    this.apunta = this.corre = 0; for (const q of this.qMano) q.hay = false;
  }

  // ------------------------------------------------------------------ fotograma
  /**
   * s: { yaw (raíz visible), aimYaw, aimPitch, apunta 0..1, esprinta, agachado, rapidez, wy (giro de la raíz), ay (aceleración vertical),
   *      asomo -1..1 (+ derecha), cojera, lejos }
   */
  paso(dt, s) {
    const c = this.c, G = c.G, P = c.P, R = c.r, yo = this.yo;
    this.t += dt;
    const A = this.acc;
    this.enMano = 0;
    if (A) { A.t += dt; if (A.t >= A.dur) { this.acc = null; this.cargador = 0; this.corte = true; } }
    const acc = this.acc && this.acc.t >= 0 ? this.acc : null;
    const u = acc ? clamp(acc.t / acc.dur, 0, 1) : 0;
    const rec = acc?.tipo === 'recarga', gra = acc?.tipo === 'granada';
    // ---- intención suavizada
    const kA = 1 - Math.exp(-dt * 9);
    this.apunta += ((gra || rec ? Math.min(s.apunta, 0.3) : s.apunta) - this.apunta) * kA;
    this.corre += ((s.esprinta && s.rapidez > (this.corre > 0.4 ? 1.1 : 1.6) && !acc ? 1 : 0) - this.corre) * (1 - Math.exp(-dt * 8));
    { // fase de la zancada, adelantada lo que luego tarda el arma en seguirla
      const F = this.fase, v = dt > 0 ? clamp((s.fase - F[0]) / dt, -14, 14) : 0; F[1] += (v - F[1]) * (1 - Math.exp(-dt * 20)); F[0] = s.fase; }
    this.asomo += (clamp(s.asomo || 0, -1, 1) - this.asomo) * (1 - Math.exp(-dt * 8));
    const ap = suave(0.45, 0.85, this.apunta), co = this.corre;
    // esfuerzo: sube corriendo, baja despacio
    const es = clamp((s.rapidez - 1.5) / 5, 0, 1);
    this.esfuerzo += (es - this.esfuerzo) * (1 - Math.exp(-dt * (es > this.esfuerzo ? 0.12 : 0.05)));
    this.fr += dt * (0.23 + this.esfuerzo * 0.42) * yo.resp * Math.PI * 2;
    const inh = Math.sin(this.fr) * 0.5 + 0.5, resp = (inh * inh * (3 - 2 * inh) - 0.5) * (0.55 + this.esfuerzo * 1.6) * (s.lejos > 1 ? 0 : 1);
    // ---- pecho capturado: lo lento (postura) y lo rápido (vaivén del paso)
    c.delta(H.spine_03, _d); descompone(_d, _r);
    const cy = _r[0], cp = _r[1], cr = _r[2];
    if (!this.fijo) { this.lento[0] = cy; this.lento[1] = cp; this.lento[2] = cr; }
    const kl = 1 - Math.exp(-dt / 0.32);
    this.lento[0] += (cy - this.lento[0]) * kl; this.lento[1] += (cp - this.lento[1]) * kl; this.lento[2] += (cr - this.lento[2]) * kl;
    const vy = cy - this.lento[0], vp = cp - this.lento[1], vr = cr - this.lento[2];
    // ---- pecho deseado
    const mir = envuelve(s.aimYaw - s.yaw);
    // mirando justo atrás, el lado corto cambia de golpe (de +180° a -180°): el arma y la cabeza cambian de lado sin saltar
    const F = this.flanco;
    if (Math.abs(mir - F.ant) > Math.PI && F.hay) { F.v0 = F.v + Math.sign(F.ant); F.t = 0; }
    F.ant = mir; F.hay = true;
    if (F.v0) { F.t += dt; F.v = F.v0 * Math.exp(-F.t * 6) * (1 + F.t * 6); if (F.t > 1.4) F.v = F.v0 = 0; }
    const mirA = clamp(mir, -1.6, 1.6) + F.v * 3.2, mirC = clamp(mir, -2.6, 2.6) + F.v * 5.2;
    const wA = lerp(lerp(0.62, 0.9, suave(0.2, 0.45, this.apunta)), 1, ap) * (1 - co * 0.75);
    const corto = this.ag?.tipo === 'corto';
    const perfil = (yo.perfil * (corto ? 0.3 * ap : lerp(this.largo * 0.75, 1, ap) * (s.agachado ? 1 + 0.5 * ap : 1)) - (corto ? 0 : AJ.perfil * ap)) * (1 - co);
    const T = this.tronco;
    T.obj[0] = clamp(lerp(this.lento[0] * 0.8, mir + perfil, wA), -1.35, 1.35);
    this.perf += (perfil * wA - this.perf) * (this.fijo ? 1 - Math.exp(-dt * 6) : 1);
    const vm = suave(1.4, 4.6, s.rapidez), pMin = lerp(-0.02, corto ? 0.07 : AJ.pecho, ap) + vm * 0.1, pMax = lerp(0.3, 0.22, ap) + vm * 0.06 + co * 0.1; // corriendo, pecho adelante
    // al frenar el tronco se queda atrás; en los primeros pasos se echa adelante
    const fr = (s.frena || 0) * (1 - 0.75 * ap), arr = (s.arranca || 0) * (1 - 0.6 * ap);
    T.obj[1] = clamp(this.lento[1], pMin - fr * 0.14, pMax + arr * 0.06) - fr * 0.09 + arr * 0.07 + yo.tronco - s.aimPitch * 0.42 * lerp(0.45, 1, ap) + (rec ? 0.06 : 0);
    T.obj[2] = this.lento[2] * 0.5 + (s.cojera ? 0 : 0) - this.asomo * 0.36;
    let gy = 0, gp = 0;
    if (gra) { // cuerpo del lanzamiento: carga atrás, suelta y acompaña
      gy = curva(u, [[0, 0], [0.22, -0.1], [0.48, -0.62], [0.6, 0.35], [0.74, 0.42], [1, 0]]);
      gp = curva(u, [[0, 0], [0.45, -0.16], [0.6, 0.2], [0.76, 0.26], [1, 0]]);
    } else { const k = Math.exp(-dt * 11); gy = this.lanza[0] * k; gp = this.lanza[1] * k; } // cortado a medias: el cuerpo vuelve, no salta
    this.lanza[0] = gy; this.lanza[1] = gp;
    if (!this.fijo) { T.fija([T.obj[0], T.obj[1], T.obj[2]]); this.fijo = true; }
    T.paso(dt, gra ? 16 : 9 + ap * 4, 0.95);
    const g = this.golpe; g.paso(dt); const D = this.dano; if ((this.caeT -= dt) <= 0) this.cae = 0; D.obj[3] = this.cae; D.paso(dt);
    const ks = lerp(lerp(1.15, 0.5, ap), 1, co); // sin apuntar, los hombros contragiran con cada paso
    const py = T.x[0] + vy * ks + gy + D.x[1] * 0.1;
    const pp = T.x[1] + vp * ks * 0.8 + gp - resp * 0.02 - g.x[2] - D.x[0] * 0.2;
    const pr = T.x[2] + vr * ks * 0.8 + D.x[1] * 0.16;
    // corrección repartida en la columna
    compone(_q, py, pp, pr); qMulInv(_q, 0, _q, 0, _d, 0); qNorm(_q, 0); qLog(_r, 0, _q, 0);
    for (let i = 0; i < 3; i++) {
      _v[0] = _r[0] * FR[i]; _v[1] = _r[1] * FR[i]; _v[2] = _r[2] * FR[i];
      qExp(_q2, 0, _v, 0);
      qMul(G, (1 + i) * 4, _q2, 0, G, (1 + i) * 4);
    }
    for (const i of [H.neck_01, H.clavicle_l, H.clavicle_r]) qMul(G, i * 4, _q, 0, G, i * 4);
    // con el arma al hombro el tronco va echado hacia delante, ande hacia donde ande (la captura de andar atrás lo lleva vencido):
    // lo pone la parte baja de la columna; el pecho se queda como está
    for (let i = 1; i < 5; i++) c.pos(i);
    {
      const n = H.neck_01 * 3, l = Math.atan2(P[n + 2] - P[2], P[n + 1] - P[1]), m = clamp(l, 0.06, 0.3) - l, v = Math.max(0, -0.12 - l); // y sin apuntar, al frenar, no más de 7° atrás
      this.recto += ((clamp(m * 1.7, -0.5, 0.5) * ap + Math.min(0.4, v * 1.7) * (1 - ap)) * (gra ? 0 : 1) - this.recto) * (1 - Math.exp(-dt * 8));
      if (Math.abs(this.recto) > 1e-3) { c.gira(1, 1, 0, 0, this.recto); c.gira(2, 1, 0, 0, this.recto * 0.8); c.gira(3, 1, 0, 0, this.recto * 0.12); }
    }
    // asomarse también lleva la cadera
    if (Math.abs(this.asomo) > 0.01) for (let i = 1; i < 8; i++) P[i * 3] -= 0;
    for (let i = 1; i < 5; i++) c.pos(i);
    c.pos(H.clavicle_l); c.pos(H.clavicle_r);
    c.delta(H.spine_03, _dc);
    // hombros: respiran, suben al encarar y encajan el retroceso
    const hd = ap * (corto ? 7 : AJ.sube) * G2R + resp * 0.03, hi = ap * 4 * G2R + resp * 0.03;
    if (hd > 1e-3) { c.gira(H.clavicle_r, 0, 0, 1, -hd - g.x[2] * 1.2); c.gira(H.clavicle_l, 0, 0, 1, hi); }
    c.gira(H.clavicle_r, 0, 1, 0, ap * (corto ? 0.1 : AJ.junta) - g.x[2] * 2.4);
    c.pos(H.upperarm_l); c.pos(H.upperarm_r);
    // ---- cabeza: mira antes de que gire el cuerpo
    this._gestos(dt, s, acc);
    const gs = this.gesto;
    this.mirada.obj[0] = (gs?.mira?.[0] || 0) + (rec && u > 0.12 && u < 0.72 ? 0.16 : 0); this.mirada.obj[1] = (gs?.mira?.[1] || 0) + (rec && u > 0.12 && u < 0.72 ? -0.42 : 0);
    if (!acc && !gs && this.paseo) { // la vista pasea a saltos cortos
      const pz = this.paseo, q = (1 - ap) * (s.lejos ? 0 : 1);
      if ((pz.t -= dt) <= 0) { pz.t = 0.7 + Math.random() * 2.2; pz.a = (Math.random() - 0.5) * 0.7; pz.b = (Math.random() - 0.6) * 0.16; }
      this.mirada.obj[0] += pz.a * q * (s.rapidez > 3 ? 0.35 : 1); this.mirada.obj[1] += pz.b * q;
    }
    this.mirada.paso(dt);
    const hy = clamp(mirC + this.mirada.x[0], py - 1.3, py + 1.3) + vy * 0.15;
    const hp = -clamp(s.aimPitch, -1, 1) * 0.92 - this.mirada.x[1] - vp * 0.1 - D.x[2] * 0.12 + ap * 0.03 - resp * 0.004;
    const enc = ap * (1 - (rec || gra ? 1 : 0));
    this.enc = (this.enc || 0) + (enc - (this.enc || 0)) * (1 - Math.exp(-dt * 10));
    const pist = this.ag?.tipo === 'corto';
    const hr = -this.enc * (pist ? 0.05 : AJ.ladea) + yo.cabeza - this.asomo * 0.12 + D.x[1] * 0.12;
    compone(_dh, hy, hp, hr);
    // cuello: a medio camino, adelantado y ladeado hacia la culata
    // lo que falta para que el ojo caiga en la mira lo busca el cuello, poco a poco
    const cu = this.cuello, kc = 1 - Math.exp(-dt * 5);
    cu[0] += (clamp(cu[0] + this.error[0] * 5, 0, pist ? 0.3 : AJ.tope) * this.enc - cu[0]) * kc;
    cu[1] += (clamp(cu[1] + this.error[1] * -5, 0, pist ? 0.3 : AJ.tope) * this.enc - cu[1]) * kc;
    compone(_q3, lerp(py, hy, 0.45), lerp(pp, hp, 0.4) + this.enc * (pist ? 0.12 : 0.3) + 0.03 + cu[1], lerp(pr, hr, 0.6) - this.enc * (pist ? 0 : 0.2) - cu[0]);
    qMul(G, H.neck_01 * 4, _q3, 0, R.G, H.neck_01 * 4);
    qMul(G, H.Head * 4, _dh, 0, R.G, H.Head * 4);
    c.pos(H.Head);
    if (!this.ag) return;
    this._arma(dt, s, { ap, co, mir: mirA, py, pp, pr, vy, vp, resp, acc, u, rec, gra });
  }

  // ------------------------------------------------------------------ arma y brazos
  _arma(dt, s, e) {
    const c = this.c, P = c.P, ag = this.ag, yo = this.yo, W = this.arma, E = c.e;
    const { ap, co, mir, py, vy, vp, resp, acc, u, rec, gra } = e;
    const corto = ag.tipo === 'corto';
    // ---- postura: mezcla de las que tocan
    const m = this.m, cal = s.agachado ? 0 : 1 - suave(0.18, 0.36, this.apunta); // rodilla en tierra no se baja del todo: el antebrazo daría en el muslo
    const O = m.obj;
    for (let i = 0; i < 7; i++) {
      let v = lerp(POSTURA.preparada[i], POSTURA.baja[i], cal);
      v = lerp(v, POSTURA.hombro[i], ap);
      v = lerp(v, (corto ? POSTURA.recogida : POSTURA.cruzada)[i], co);
      O[i] = v;
    }
    const w0 = 1 - ap;
    O[3] += yo.lado * w0; O[4] += lerp(yo.prep, yo.baja, cal) * w0 * (1 - co); O[5] += yo.alabeo;
    const gs = this.gesto;
    if (gs?.arma) for (let i = 0; i < 7; i++) O[i] = lerp(O[i], O[i] + gs.arma[i], gs.w);
    if (rec) { const k = suave(0, 0.1, u) * (1 - suave(0.86, 0.98, u)); for (let i = 0; i < 7; i++) O[i] = lerp(O[i], POSTURA.recarga[i], k); }
    if (gra) { const k = suave(0, 0.12, u) * (1 - suave(0.8, 0.98, u)); for (let i = 0; i < 7; i++) O[i] = lerp(O[i], POSTURA.granada[i], k); }
    m.paso(dt, 9 + ap * 6, 0.84);
    const X = m.x;
    // ---- inercia del arma: llega tarde a los giros y a los botes
    const pa = this.pesoArma, sg = clamp(s.wy || 0, -7, 7), rl = (1 - ap * 0.72);
    const dM = dt > 0 ? clamp(envuelve(s.aimYaw - this.yAnt) / dt, -8, 8) : 0; this.yAnt = s.aimYaw;
    pa.obj[0] = -sg * 0.006 * rl; pa.obj[1] = clamp(-(s.ay || 0) * 0.0011, -0.03, 0.03) * rl; pa.obj[2] = 0;
    pa.obj[3] = -dM * 0.03 * lerp(1, 0.3, ap); pa.obj[4] = clamp(-(s.ay || 0) * 0.003, -0.09, 0.09) * rl;
    // andando o trotando sin apuntar, el arma cuelga de los brazos: va por detrás del vaivén de la cadera y del bote de cada paso
    {
      const V = this.vaiven, kv = 1 - Math.exp(-dt * 2.2), an = (1 - ap) * suave(0.5, 1.4, s.rapidez) * (corto ? 0.5 : 1);
      V[0] += (c.p[0] - V[0]) * kv; V[1] += (c.p[1] - V[1]) * kv;
      const l = clamp(c.p[0] - V[0], -0.06, 0.06), a = clamp(c.p[1] - V[1], -0.07, 0.07);
      pa.obj[0] -= l * 1.1 * an; pa.obj[1] -= a * lerp(0.75, 0.45, co) * an; pa.obj[3] += l * 1.3 * an; pa.obj[4] -= a * 0.9 * an; pa.obj[5] = l * 2.4 * an;
    }
    // zancada: con la pierna izquierda delante se adelanta el hombro derecho, y al revés; el arma cruzada va y viene con los brazos
    // (y a cada pisada cae un poco), y baja andando la mano derecha la empuja de un lado a otro
    {
      const F = this.fase, w = clamp(F[0] + F[1] * 0.07, -1.2, 1.2), z = (1 - ap) * (corto ? 0.6 : 1), an = z * suave(0.4, 1.4, s.rapidez) * (1 - co), ca = z * co, b = Math.abs(w) - 0.5;
      pa.obj[0] += w * (0.02 * ca + 0.007 * an); pa.obj[1] -= b * (0.02 * ca + 0.01 * an);
      pa.obj[3] += w * (0.1 * ca + 0.045 * an); pa.obj[4] += b * (-0.05 * ca - 0.03 * an); pa.obj[5] += w * (0.08 * ca + 0.05 * an);
    }
    pa.paso(dt);
    const g = this.golpe, D = this.dano;
    // ---- hueco del hombro, solidario con el pecho
    const hr = H.upperarm_r * 3;
    _v[0] = (corto ? 0.17 : AJ.hueco[0]) * E; _v[1] = (corto ? 0.06 : AJ.hueco[1]) * E; _v[2] = (corto ? 0.16 : AJ.hueco[2]) * E;
    qRot(_v, 0, _dc, 0, _v, 0);
    let bx = P[hr] + _v[0], by = P[hr + 1] + _v[1], bz = P[hr + 2] + _v[2];
    // ---- orientación
    const yF = lerp(py - this.perf, mir, lerp(0.35 * (1 - co), 1, ap)); // cruzada va con el pecho, mire a donde mire
    const giro = yF + X[3] * G2R + pa.x[3] + vy * lerp(0.45, 0.85, co) * (1 - ap) + g.x[3];
    const cab = clamp(s.aimPitch, -1.2, 1.2) * X[6] + X[4] * G2R + pa.x[4] - vp * 0.5 * (1 - ap) + g.x[1] - D.x[3] + resp * 0.008 * (1 - ap * 0.6)
      + ruido(this.t * 1.3, this.s) * 0.004 * ap;
    compone(_q, giro + ruido(this.t * 1.1, this.s + 5) * 0.004 * ap, -cab, -X[5] * G2R - pa.x[5]);
    qMul(W.q, 0, _q, 0, ARMA0, 0);
    // desplazamiento de la postura en el marco del pecho (solo giro)
    const sy = Math.sin(py), cy = Math.cos(py);
    const ox = X[0] + pa.x[0], oy = X[1] + pa.x[1] + resp * 0.006 - D.x[3] * 0.1, oz = X[2] - g.x[0] + (corto ? 0.045 * ap : 0);
    bx += (cy * ox + sy * oz) * E; by += oy * E; bz += (-sy * ox + cy * oz) * E;
    // posición: la culata en su sitio
    _r[0] = ag.culata[0]; _r[1] = ag.culata[1]; _r[2] = ag.culata[2];
    qRot(_r, 0, W.q, 0, _r, 0);
    W.p[0] = bx - _r[0]; W.p[1] = by - _r[1]; W.p[2] = bz - _r[2];
    // el arma no se mete en el chaleco: se aparta hacia delante lo que haga falta (corriendo, dos dedos más)
    if (!corto && ag.cuerpo) {
      const n = ap > 0.98 ? 0 : this._separa(co) * (1 - ap); this.sep += (n - this.sep) * (1 - Math.exp(-dt * (n > this.sep ? 14 : 6)));
      if (this.sep > 1e-4) { _v[0] = _v[1] = 0; _v[2] = this.sep; qRot(_v, 0, _dc, 0, _v, 0); W.p[0] += _v[0]; W.p[1] += _v[1]; W.p[2] += _v[2]; }
    }
    // encarada: la línea de mira sube a buscar el ojo
    if (this.enc > 0.01) {
      const O2 = this.ojo;
      _v[0] = O2[0] * E; _v[1] = O2[1] * E; _v[2] = O2[2] * E; qRot(_v, 0, _dh, 0, _v, 0);
      const ex = P[H.Head * 3] + _v[0], ey = P[H.Head * 3 + 1] + _v[1], ez = P[H.Head * 3 + 2] + _v[2];
      // punto de la línea de mira más cercano al ojo
      _r[0] = 0; _r[1] = ag.mira; _r[2] = 0; qRot(_r, 0, W.q, 0, _r, 0);
      _w[0] = 0; _w[1] = 0; _w[2] = -1; qRot(_w, 0, W.q, 0, _w, 0);
      const mx = W.p[0] + _r[0], my = W.p[1] + _r[1], mz = W.p[2] + _r[2];
      const t = (ex - mx) * _w[0] + (ey - my) * _w[1] + (ez - mz) * _w[2];
      const dy = ey - (my + _w[1] * t), dx = ex - (mx + _w[0] * t), dz = ez - (mz + _w[2] * t);
      const k = this.enc, l = corto ? 0.3 : AJ.alza, sx = clamp(dx, corto ? -0.3 : -0.01, corto ? 0.3 : 0.012), sy2 = clamp(dy, -0.03, l);
      W.p[1] += sy2 * k; W.p[0] += sx * k;
      this.error[0] = suelo0(dx - sx - (corto ? 0 : AJ.holgura), 0.004); this.error[1] = dy - sy2; this.error[2] = dz;
    }
    // ---- manos
    const Dm = this.mD, I = this.mI;
    this.libre[0] = this.libre[1] = this.alza[0] = this.alza[1] = 0;
    this._mano(0, ag.izda, I);
    this._mano(1, ag.dcha, Dm);
    // si la mano de apoyo no llega ni adelantando el hombro, el arma se arrima: una mano nunca se queda en el aire.
    // Con la pistola van los dos brazos casi estirados y se mira también el derecho, que es el que la lleva
    if (corto) for (let n = 0; n < 2; n++) { this._arrima(0, I, 0.012, 1); this._arrima(1, Dm, 0.012, 1); }
    else this._arrima(0, I, 0.045, 1 - this.enc * 0.2);
    let dI = ag.izda.dedos || 'guarda', dD = this.tiro > 0 ? 'gatillo' : 'empuna';
    if (this.tiro > 0) this.tiro -= dt;
    if (acc) {
      if (rec) {
        if (acc.estilo === 'shells') dI = this._cartuchos(acc, u, I, dI);
        else dI = this._cargador(acc, u, I, Dm, dI);
        if (acc.palanca && ag.palanca) { const r = this._palanca(acc, u, Dm); if (r) dD = r; }
      } else if (gra) dD = this._lanza(acc, u, Dm, dD);
      else if (acc.tipo === 'corredera') {
        const k = Math.sin(Math.PI * clamp(u / 0.8, 0, 1)); _v[0] = 0; _v[1] = 0; _v[2] = ag.corredera * k; qRot(_v, 0, W.q, 0, _v, 0);
        I.p[0] += _v[0]; I.p[1] += _v[1]; I.p[2] += _v[2];
      } else if (acc.tipo === 'palanca') { const r = this._ciclo(u, Dm); if (r) dD = r; }
    } else if (gs?.mano) dI = this._sena(gs, I, dI);
    this._dedos(0, dI, 1 - Math.exp(-dt * 16)); this._dedos(1, dD, 1 - Math.exp(-dt * 20));
    this._empalma(0, I, dt); this._empalma(1, Dm, dt); this.corte = false;
    // ---- hombros que acompañan a la mano y brazos con los codos abajo
    this.apu = ap;
    this._brazo(1, Dm, dt); this._brazo(0, I, dt);
    if (this._agarraMag) { // cargador solidario con la mano izquierda
      const h = H.hand_l; qMul(this.mag.q, 0, c.G, h * 4, this._agarraMag.q, 0);
      qRot(_v, 0, c.G, h * 4, this._agarraMag.p, 0);
      for (let i = 0; i < 3; i++) this.mag.p[i] = P[h * 3 + i] + _v[i];
    }
  }

  /** Cuánto hay que adelantar el arma (ejes del pecho) para que ningún punto de su costado quede a menos de la holgura del chaleco. Se pide algo de más: al arrimarla para que llegue la mano izquierda se pierde parte. */
  _separa(co) {
    const c = this.c, P = c.P, E = c.e, W = this.arma, A = this.ag.cuerpo, hol = lerp(AJ.roce[0], AJ.roce[1], co);
    let n = 0;
    for (let i = 0; i < A.length; i += 3) {
      _v[0] = A[i]; _v[1] = A[i + 1]; _v[2] = A[i + 2]; qRot(_v, 0, W.q, 0, _v, 0);
      _v[0] += W.p[0] - P[9]; _v[1] += W.p[1] - P[10]; _v[2] += W.p[2] - P[11]; qRotInv(_v, 0, _dc, 0, _v, 0);
      const x = Math.abs(_v[0]) / (0.2 * E), y = _v[1] / E; if (x >= 1 || y < -0.24 || y > 0.22) continue;
      const f = (0.275 - 0.075 * suave(0.1, 0.2, Math.abs(y + 0.02))) * Math.sqrt(1 - x ** 6) * E; // frente del chaleco con sus bolsillos
      if (f + hol - _v[2] > n) n = f + hol - _v[2];
    }
    return Math.min(n, 0.2);
  }

  /** Acerca el arma al hombro de una mano que no llega; `hol`, lo que ya pone el hombro al adelantarse (m). */
  _arrima(lado, m, hol, f) {
    const c = this.c, P = c.P, h = (lado ? H.upperarm_r : H.upperarm_l) * 3, dx = P[h] - m.p[0], dy = P[h + 1] - m.p[1], dz = P[h + 2] - m.p[2], L = hip(dx, dy, dz);
    const k = suelo0(L - (c.r.brazo + c.r.antebrazo) * c.e * 0.965 - hol, 0.012) / L * f;
    if (k <= 0) return;
    const w = this.arma.p, i = this.mI.p, d = this.mD.p;
    w[0] += dx * k; w[1] += dy * k; w[2] += dz * k; i[0] += dx * k; i[1] += dy * k; i[2] += dz * k; d[0] += dx * k; d[1] += dy * k; d[2] += dz * k;
  }

  /** Tras un corte, la mano sigue desde donde estaba (en ejes del pecho) y llega a su sitio nuevo en ~0,25 s. */
  _empalma(lado, m, dt) {
    const S = this.resto[lado], P = this.c.P, s = H.spine_03 * 3;
    if (this.corte && S.hay) {
      for (let i = 0; i < 3; i++) S.v[i] = S.p[i] - (m.p[i] - P[s + i]);
      qMulInv(_q2, 0, S.q, 0, m.q, 0); if (_q2[3] < 0) for (let i = 0; i < 4; i++) _q2[i] = -_q2[i];
      qLog(S.v, 3, _q2, 0);
      S.t = hip(S.v[0], S.v[1], S.v[2]) + 0.1 * hip(S.v[3], S.v[4], S.v[5]) > 0.004 ? 0 : 9;
    }
    if (S.t < 0.5) {
      const k = Math.exp(-S.t * 18) * (1 + S.t * 18); S.t += dt;
      for (let i = 0; i < 3; i++) { m.p[i] += S.v[i] * k; _v[i] = S.v[3 + i] * k; }
      qExp(_q2, 0, _v, 0); qMul(m.q, 0, _q2, 0, m.q, 0);
    }
    for (let i = 0; i < 3; i++) S.p[i] = m.p[i] - P[s + i];
    S.q.set(m.q); S.hay = true;
  }

  /**
   * Cuánto estorba el chaleco a un codo: C trae (ejes del pecho) el hombro, la línea a la muñeca, el polo y el costado; el codo cae en
   * h·línea + k·polo + s·costado. Se miran el codo y el antebrazo a un tercio, contra un torso de esquinas redondas con el grueso del brazo ya sumado,
   * del que solo se sale por su costado o por delante (cruzando al otro lado o por la espalda no vale: habría dos salidas y el codo dudaría).
   */
  _chaleco(C, g, h, k, s, L, E) {
    let n = 0;
    for (let j = 0; j < 2; j++) {
      const q = j * 0.36, a = h + (L - h) * q, b = k * (1 - q), d = s * (1 - q);
      const x = Math.max(0, g * (C[0] + C[3] * a + C[6] * b + C[9] * d) / (AJ.torso[0] * E)), y = (C[1] + C[4] * a + C[7] * b + C[10] * d) / E, z = Math.max(0, ((C[2] + C[5] * a + C[8] * b + C[11] * d) / E - 0.03) / AJ.torso[1]);
      if (y > 0.24 || y < -0.28) continue;
      const r = 1 - Math.sqrt(Math.sqrt(x ** 4 + z ** 4)); // 0 en la superficie, 1 en el eje
      if (r > 0) n += (r * suave(-0.28, -0.2, y) * (1 - suave(0.14, 0.24, y))) ** 2;
    }
    return n * AJ.torso[2];
  }

  /** Orientación global del hueso de la mano y muñeca para un agarre {y, n, p} en ejes del arma. */
  _mano(lado, a, out) {
    ejesMano(_q, a.y, a.n);
    qMul(_q, 0, this.arma.q, 0, _q, 0);
    this._pon(lado, _q, a.p, out, true);
  }

  /** Con la orientación anatómica q y la palma en p (arma o cuerpo) → muñeca y giro del hueso. */
  _pon(lado, q, p, out, enArma) {
    const M = this.manos[lado], E = this.c.e;
    qMulInv(out.q, 0, q, 0, M.q, 0);
    _v[0] = p[0]; _v[1] = p[1]; _v[2] = p[2];
    if (enArma) { qRot(_v, 0, this.arma.q, 0, _v, 0); _v[0] += this.arma.p[0]; _v[1] += this.arma.p[1]; _v[2] += this.arma.p[2]; }
    _w[0] = M.palma[0] * E; _w[1] = M.palma[1] * E; _w[2] = M.palma[2] * E; qRot(_w, 0, out.q, 0, _w, 0);
    out.p[0] = _v[0] - _w[0]; out.p[1] = _v[1] - _w[1]; out.p[2] = _v[2] - _w[2];
  }

  /** Hacia dónde cae el codo (ejes del pecho): abajo y un poco afuera; corriendo, el derecho también atrás. */
  polo(lado) {
    const co = this.corre, k = this.yo.codo, z = this.alza[lado], w = clamp(this.fase[0] + this.fase[1] * 0.03, -1.2, 1.2) * (1 - this.apu) * (0.12 + 0.3 * co); // el codo va y viene con la zancada
    return lado ? [-0.36 - k - co * 0.3, -0.86, -0.32 - co * 0.35 + w] : [lerp(0.34, 0.12, this.apu) + k + co * 0.1 + z * 0.9, -0.95 + z * 0.6, -0.12];
  }

  _brazo(lado, m, dt) {
    const c = this.c, P = c.P, ua = lado ? H.upperarm_r : H.upperarm_l, cl = lado ? H.clavicle_r : H.clavicle_l;
    const alc = (c.r.brazo + c.r.antebrazo) * c.e;
    let dx = m.p[0] - P[ua * 3], dy = m.p[1] - P[ua * 3 + 1], dz = m.p[2] - P[ua * 3 + 2];
    const L = hip(dx, dy, dz);
    // el hombro se adelanta cuando el brazo va a quedar estirado
    const falta = L - alc * 0.9;
    if (falta > 0) {
      const ax = P[ua * 3] - P[cl * 3], ay = P[ua * 3 + 1] - P[cl * 3 + 1], az = P[ua * 3 + 2] - P[cl * 3 + 2];
      dx /= L; dy /= L; dz /= L;
      let nx = ay * dz - az * dy, ny = az * dx - ax * dz, nz = ax * dy - ay * dx;
      const n = hip(nx, ny, nz);
      if (n > 1e-4) { nx /= n; ny /= n; nz /= n; c.gira(cl, nx, ny, nz, Math.min(0.42, falta / 0.17)); c.pos(ua); }
    }
    // polo en ejes del pecho
    const [px, py, pz] = this.polo(lado);
    _v[0] = px; _v[1] = py; _v[2] = pz; qRot(_v, 0, _dc, 0, _v, 0);
    this._alivia(lado, m, dt);
    { // la mano suelta gira a paso humano (hasta 13 rad/s), aunque el sitio al que va esté del revés
      const Q = this.qMano[lado], b = H.spine_03 * 4;
      qInvMul(_q2, 0, c.G, b, m.q, 0);
      if (Q.hay && this.libre[lado] > 0.01 && dt > 0) {
        const d = Math.abs(Q.q[0] * _q2[0] + Q.q[1] * _q2[1] + Q.q[2] * _q2[2] + Q.q[3] * _q2[3]), a = 2 * Math.acos(Math.min(1, d)), t = 13 * dt;
        if (a > t) { qMezcla(_q2, 0, Q.q, 0, _q2, 0, t / a); qMul(m.q, 0, c.G, b, _q2, 0); }
      }
      Q.q.set(_q2); Q.hay = true;
    }
    this.fallo[lado] = c.brazoIK(lado, m.p[0], m.p[1], m.p[2], _v[0], _v[1], _v[2], m.q, 0.45);
  }

  /**
   * El codo se abre o se cierra alrededor de la línea hombro-muñeca para no forzar la muñeca, como en una persona: de unos
   * cuantos giros del polo (_v) se queda con la media ponderada por lo cómoda que deja la mano. Sin ramas: no puede saltar.
   */
  _alivia(lado, m, dt) {
    const c = this.c, P = c.P, u = (lado ? H.upperarm_r : H.upperarm_l) * 3, l1 = c.r.brazo * c.e, l2 = c.r.antebrazo * c.e;
    let dx = m.p[0] - P[u], dy = m.p[1] - P[u + 1], dz = m.p[2] - P[u + 2];
    const L0 = hip(dx, dy, dz) || 1e-6; dx /= L0; dy /= L0; dz /= L0;
    const L = clamp(L0, Math.abs(l1 - l2) + 0.03, (l1 + l2) * 0.998), co = clamp((l1 * l1 + L * L - l2 * l2) / (2 * l1 * L), -1, 1), si = Math.sqrt(1 - co * co);
    // polo perpendicular al brazo y su costado hacia fuera
    let ax = _v[0], ay = _v[1], az = _v[2]; const p = ax * dx + ay * dy + az * dz; ax -= dx * p; ay -= dy * p; az -= dz * p;
    const la = 1 / (hip(ax, ay, az) || 1); ax *= la; ay *= la; az *= la;
    const g = lado ? 1 : -1, bx = (dy * az - dz * ay) * g, by = (dz * ax - dx * az) * g, bz = (dx * ay - dy * ax) * g;
    // ejes de la mano (nudillos, costado del índice, palma) en el cuerpo
    qMul(_q2, 0, m.q, 0, this.manos[lado].q, 0);
    _w[0] = lado ? 1 : -1; _w[1] = 0; _w[2] = 0; qRot(_w, 0, _q2, 0, _w, 0); const ix = _w[0], iy = _w[1], iz = _w[2];
    _w[0] = 0; _w[1] = 1; qRot(_w, 0, _q2, 0, _w, 0); const yx = _w[0], yy = _w[1], yz = _w[2];
    _w[0] = 0; _w[1] = 0; _w[2] = 1; qRot(_w, 0, _q2, 0, _w, 0); const nx = _w[0], ny = _w[1], nz = _w[2];
    // hombro, línea a la muñeca, polo y costado, en ejes del pecho: para saber qué codos caen dentro del chaleco
    const C = _c;
    C[0] = P[u] - P[9]; C[1] = P[u + 1] - P[10]; C[2] = P[u + 2] - P[11]; C[3] = dx; C[4] = dy; C[5] = dz; C[6] = ax; C[7] = ay; C[8] = az; C[9] = bx; C[10] = by; C[11] = bz;
    for (let i = 0; i < 12; i += 3) qRotInv(C, i, _dc, 0, C, i);
    let W = 0, T = 0, m0 = 1e9;
    for (let i = -4; i <= 4; i++) {
      const t = i * 0.2, s = Math.sin(t) * l1 * si, k = Math.cos(t) * l1 * si;
      const fx = (dx * (L - l1 * co) - ax * k - bx * s) / l2, fy = (dy * (L - l1 * co) - ay * k - by * s) / l2, fz = (dz * (L - l1 * co) - az * k - bz * s) / l2;
      const flex = Math.atan2(-(fx * nx + fy * ny + fz * nz), fx * yx + fy * yy + fz * yz) + 0.15, desv = fx * ix + fy * iy + fz * iz + (lado ? -0.22 : 0);
      // supinación: la palma respecto al plano del codo (0 = pulgar arriba); por encima de unos 80° ya no da más
      const cs = Math.cos(t), sn = Math.sin(t), hx = ax * cs + bx * sn, hy = ay * cs + by * sn, hz = az * cs + bz * sn;
      const ex = hy * dz - hz * dy, ey = hz * dx - hx * dz, ez = hx * dy - hy * dx; // eje del codo
      const sup = Math.atan2(-(nx * (fy * ez - fz * ey) + ny * (fz * ex - fx * ez) + nz * (fx * ey - fy * ex)), -(nx * ex + ny * ey + nz * ez) * g), de = Math.max(0, Math.abs(sup - 0.15) - 1.2), af = Math.max(0, t - (lado ? 0.2 : 0.5)); // el codo no se levanta como un ala
      _e[i + 4] = flex * flex * 7 + desv * desv * 34 + t * t * 5 + af * af * 90 + de * de * 14 + this._chaleco(C, -g, l1 * co, k, s, L, c.e); // σ: 22° de flexión, 10° de desvío, 26° de codo
      if (_e[i + 4] < m0) m0 = _e[i + 4];
    }
    for (let i = -4; i <= 4; i++) { const e = Math.exp(-0.5 * (_e[i + 4] - m0)); W += e; T += e * i * 0.2; } // respecto al menos malo: por mal que esté todo, siempre hay uno
    const obj = T / W;
    this.codo[lado] += (obj - this.codo[lado]) * (dt > 0 ? 1 - Math.exp(-dt * 10) : 0);
    const cs = Math.cos(this.codo[lado]), sn = Math.sin(this.codo[lado]);
    _v[0] = ax * cs + bx * sn; _v[1] = ay * cs + by * sn; _v[2] = az * cs + bz * sn;
    // la mano que no sujeta nada fijo cede: lo que pase de 30° de flexión o 14° de desvío lo pone el giro de la propia mano
    const q = this.libre[lado];
    if (q > 0.01) {
      const s = l1 * si, fx = (dx * (L - l1 * co) - _v[0] * s) / l2, fy = (dy * (L - l1 * co) - _v[1] * s) / l2, fz = (dz * (L - l1 * co) - _v[2] * s) / l2;
      const flex = Math.atan2(-(fx * nx + fy * ny + fz * nz), fx * yx + fy * yy + fz * yz), desv = Math.asin(clamp(fx * ix + fy * iy + fz * iz, -1, 1));
      const ef = pasa(flex, 0.52) * q * (1 - suave(2.1, 2.9, Math.abs(flex))), ed = pasa(desv, 0.24) * q;
      // flexionar es girar alrededor del costado del índice (la izquierda, al revés); desviar, alrededor de la palma
      _r[0] = -g * (ix * ef + nx * ed); _r[1] = -g * (iy * ef + ny * ed); _r[2] = -g * (iz * ef + nz * ed);
      // gira alrededor de la palma, que se queda en su sitio
      const M = this.manos[lado].palma, E = c.e;
      for (let i = 0; i < 2; i++) {
        _w[0] = M[0] * E; _w[1] = M[1] * E; _w[2] = M[2] * E; qRot(_w, 0, m.q, 0, _w, 0);
        const h = i ? -1 : 1; m.p[0] += _w[0] * h; m.p[1] += _w[1] * h; m.p[2] += _w[2] * h;
        if (!i) { qExp(_q2, 0, _r, 0); qMul(m.q, 0, _q2, 0, m.q, 0); }
      }
    }
  }

  _dedos(lado, nombre, k) {
    const F = this.ag?.dedos?.[nombre], D = F?.flex || DEDOS[nombre] || DEDOS.suelta, X = this.dedos[lado];
    for (let f = 0; f < 5; f++) X[15 + f] += ((F?.abre?.[f] || 0) * G2R - X[15 + f]) * k;
    for (let f = 0; f < 5; f++) for (let j = 0; j < 3; j++) X[f * 3 + j] += (D[f][j] * G2R - X[f * 3 + j]) * k;
  }

  // ------------------------------------------------------------------ sitios de la mano izquierda
  /** Punto del pecho (marco del tronco, relativo a spine_03) → cuerpo. */
  _pecho(x, y, z, o) {
    _v[0] = x * this.c.e; _v[1] = y * this.c.e; _v[2] = z * this.c.e; qRot(_v, 0, _dc, 0, _v, 0);
    const p = this.c.P; o[0] = p[9] + _v[0]; o[1] = p[10] + _v[1]; o[2] = p[11] + _v[2];
  }

  /** Coloca la mano `out` a medio camino entre dos sitios. */
  _viaje(lado, a, b, k, arco, out) {
    const A = this._sitio(lado, a, TA), B = this._sitio(lado, b, TB);
    const s = Math.sin(Math.PI * k) * arco;
    for (let i = 0; i < 3; i++) out.p[i] = lerp(A.p[i], B.p[i], k);
    // arco hacia fuera del cuerpo: la mano no atraviesa el arma
    _v[0] = lado ? -0.6 : 0.6; _v[1] = -0.35; _v[2] = 0.5; qRot(_v, 0, _dc, 0, _v, 0);
    out.p[0] += _v[0] * s; out.p[1] += _v[1] * s; out.p[2] += _v[2] * s;
    qMezcla(out.q, 0, A.q, 0, B.q, 0, k);
    this.libre[lado] = lerp(LIBRE[a] ?? 1, LIBRE[b] ?? 1, k); this.alza[lado] = lerp(ALZA[a] || 0, ALZA[b] || 0, k);
  }

  _sitio(lado, n, out) {
    const ag = this.ag, C = ag.cargador;
    if (n === 'arma') { this._mano(lado, lado ? ag.dcha : ag.izda, out); return out; }
    if (C && (n === 'cargador' || n === 'fuera')) {
      const f = n === 'fuera' ? Math.min(C.fuera, 0.115) : 0, K = ag.manoCargador;
      if (K) { for (let i = 0; i < 3; i++) { SITIO.p[i] = K.p[i] + C.eje[i] * f; SITIO.y[i] = K.y[i]; SITIO.n[i] = K.n[i]; } this._mano(0, SITIO, out); return out; }
      SITIO.p[0] = C.mano[0] - 0.018 + C.eje[0] * f; SITIO.p[1] = C.mano[1] + C.eje[1] * f; SITIO.p[2] = C.mano[2] + C.eje[2] * f;
      SITIO.y[0] = 0.12; SITIO.y[1] = 0.42; SITIO.y[2] = -0.9; SITIO.n[0] = 0.98; SITIO.n[1] = 0.1; SITIO.n[2] = 0.16;
      this._mano(0, SITIO, out); return out;
    }
    if (n === 'cerrojo') {
      const K = ag.cerrojo; SITIO.p[0] = K[0] - 0.02; SITIO.p[1] = K[1] + 0.012; SITIO.p[2] = K[2];
      SITIO.y[0] = 0.75; SITIO.y[1] = 0.12; SITIO.y[2] = -0.6; SITIO.n[0] = 0.3; SITIO.n[1] = -0.92; SITIO.n[2] = 0.2;
      this._mano(0, SITIO, out); return out;
    }
    if (n === 'atras') {
      const K = ag.cerrojo; SITIO.p[0] = K[0] - 0.02; SITIO.p[1] = K[1] + 0.012; SITIO.p[2] = K[2] + 0.07;
      SITIO.y[0] = 0.75; SITIO.y[1] = 0.12; SITIO.y[2] = -0.6; SITIO.n[0] = 0.3; SITIO.n[1] = -0.92; SITIO.n[2] = 0.2;
      this._mano(0, SITIO, out); return out;
    }
    if (n === 'cartucho') {
      const K = ag.cartucho; SITIO.p[0] = K[0] - 0.01; SITIO.p[1] = K[1] - 0.035; SITIO.p[2] = K[2];
      SITIO.y[0] = 0.2; SITIO.y[1] = 0.5; SITIO.y[2] = -0.84; SITIO.n[0] = 0.55; SITIO.n[1] = 0.75; SITIO.n[2] = 0.35;
      this._mano(0, SITIO, out); return out;
    }
    if (n === 'palanca' || n === 'palancaArriba' || n === 'palancaAtras') {
      const K = ag.palanca, a = n === 'palanca' ? 0 : 1, z = n === 'palancaAtras' ? 0.1 : 0;
      SITIO.p[0] = K[0] + 0.012 - a * 0.012; SITIO.p[1] = K[1] + a * 0.045; SITIO.p[2] = K[2] + z;
      SITIO.y[0] = -0.35; SITIO.y[1] = 0.25; SITIO.y[2] = -0.9; SITIO.n[0] = -0.75; SITIO.n[1] = -0.6; SITIO.n[2] = 0.1;
      this._mano(1, SITIO, out); return out;
    }
    // --- sitios del cuerpo: [x, y, z respecto a spine_03, eje de la mano, palma] en el marco del pecho
    const S = CUERPO[n];
    if (!S) return this._sitio(lado, 'arma', out);
    this._pecho(S[0], S[1], S[2], _r);
    const px = _r[0], py = _r[1], pz = _r[2];
    ejesMano(_q2, S[3], S[4]);
    qMul(_q2, 0, _dc, 0, _q2, 0);
    _r[0] = px; _r[1] = py; _r[2] = pz;
    this._pon(lado, _q2, _r, out, false);
    return out;
  }

  _pista(lado, P, u, out) {
    let i = 0;
    while (i < P.length - 1 && u >= P[i + 1][0]) i++;
    if (i >= P.length - 1) { this._viaje(lado, P[i][1], P[i][1], 0, 0, out); return P[i]; }
    const a = P[i], b = P[i + 1], k = suave(0, 1, (u - a[0]) / (b[0] - a[0] || 1));
    this._viaje(lado, a[1], b[1], k, a[1] === b[1] ? 0 : b[3] ?? 0.05, out);
    return k > 0.55 ? b : a;
  }

  _cargador(A, u, I, D, dI) {
    const ag = this.ag;
    if (!ag.cargador) return this._cartuchos(A, u, I, dI);
    if (!A.pista) {
      const o = A.sale, e = A.entra, ha = e - o; // ha: lo que dura el cambio
      A.pista = [[0, 'arma', dI], [Math.max(0.05, o - 0.09), 'cargador', 'cargador', 0.05], [o, 'cargador', 'cargador'], [o + ha * 0.16, 'fuera', 'cargador', 0.01],
        [o + ha * 0.4, 'bolsa', 'cargador', 0.05], [o + ha * 0.52, 'bolsa', 'cargador'], [o + ha * 0.84, 'fuera', 'cargador', 0.05], [e, 'cargador', 'cargador', 0], [e + 0.05, 'cargador', 'cargador']];
      if (A.cierra && ag.cerrojo) A.pista.push([A.cierra - 0.06, 'cerrojo', 'suelta', 0.06], [A.cierra - 0.02, 'cerrojo', 'puno'], [A.cierra + 0.02, 'atras', 'puno', 0]);
      A.pista.push([Math.min(0.97, Math.max(e + 0.2, (A.cierra || 0) + 0.12)), 'arma', dI, 0.05]);
      A.toque = 0;
    }
    const r = this._pista(0, A.pista, u, I);
    const o = A.sale, e = A.entra, ha = e - o;
    const est = u < o ? 0 : u < o + ha * 0.42 ? 1 : u < o + ha * 0.5 ? 2 : u < e ? 1 : 0;
    if (est === 1 && !this._agarraMag) {
      // el cargador se va con la mano: se guarda su sitio respecto a ella (con la mano en el cargador)
      const S = this._sitio(0, 'cargador', TB), W = this.arma;
      const q = new Float64Array(4), p = new Float64Array(3);
      qMezcla(q, 0, S.q, 0, S.q, 0, 0);
      _q[0] = -q[0]; _q[1] = -q[1]; _q[2] = -q[2]; _q[3] = q[3];
      const mq = new Float64Array(4); qMul(mq, 0, _q, 0, W.q, 0);
      for (let i = 0; i < 3; i++) p[i] = W.p[i] - S.p[i];
      qRot(p, 0, _q, 0, p, 0);
      this._agarraMag = { q: mq, p };
    }
    if (est === 0) this._agarraMag = null;
    this.cargador = est;
    // golpe seco al sacar y al encajar
    if (A.toque === 0 && u >= o) { A.toque = 1; this.pesoArma.v[1] -= 0.18; this.pesoArma.v[4] -= 0.5; }
    if (A.toque === 1 && u >= e) { A.toque = 2; this.pesoArma.v[1] += 0.3; this.pesoArma.v[4] += 0.9; }
    void D;
    return r[2] || dI;
  }

  _cartuchos(A, u, I, dI) {
    if (!this.ag.cartucho) return dI;
    const ini = A.ini ?? 0.12, fin = A.fin ?? 0.9, cic = A.ciclo || 0.2, met = A.mete || cic * 0.6;
    if (u < ini) { this._viaje(0, 'arma', 'bolsa', suave(0, 1, u / ini), 0.05, I); return 'suelta'; }
    if (u > fin) { this._viaje(0, 'cartucho', 'arma', suave(0, 1, (u - fin) / Math.max(0.03, 1 - fin) * 1.5), 0.03, I); return 'suelta'; }
    const n = Math.floor((u - ini) / cic), k = (u - ini) / cic - n, m = met / cic, tot = Math.max(1, Math.round((fin - ini) / cic));
    if (n < tot && k < m) { this.enMano = 2; this._viaje(0, 'bolsa', 'cartucho', suave(0, 1, k / m), 0.03, I); } else if (n >= tot - 1) this._viaje(0, 'cartucho', 'cartucho', 1, 0, I); // el último: de ahí, al guardamanos
    else this._viaje(0, 'cartucho', 'bolsa', suave(0, 1, (k - m) / (1 - m)), 0.04, I);
    if (A.nT !== n && n < tot && k >= m) { A.nT = n; this.pesoArma.v[1] += 0.14; }
    return 'granada';
  }

  _palanca(A, u, D) {
    const [a, b] = A.palanca;
    if (u < a - 0.08 || u > b + 0.1) return null;
    if (u < a) this._viaje(1, 'arma', 'palanca', suave(a - 0.08, a, u), 0.03, D);
    else if (u < a + 0.05) this._viaje(1, 'palanca', 'palancaArriba', (u - a) / 0.05, 0, D);
    else if (u < a + 0.1) this._viaje(1, 'palancaArriba', 'palancaAtras', (u - a - 0.05) / 0.05, 0, D);
    else if (u < a + 0.18) this._viaje(1, 'palancaAtras', 'arma', suave(a + 0.1, a + 0.18, u), 0.03, D);
    else if (u < b - 0.2) return null;
    else if (u < b - 0.12) this._viaje(1, 'arma', 'palancaAtras', suave(b - 0.2, b - 0.12, u), 0.03, D);
    else if (u < b - 0.05) this._viaje(1, 'palancaAtras', 'palancaArriba', suave(b - 0.12, b - 0.05, u), 0, D);
    else if (u < b) this._viaje(1, 'palancaArriba', 'palanca', (u - b + 0.05) / 0.05, 0, D);
    else this._viaje(1, 'palanca', 'arma', suave(b, b + 0.1, u), 0.03, D);
    return 'suelta';
  }

  _ciclo(u, D) {
    const K = [[0, 'arma'], [0.18, 'palanca'], [0.28, 'palancaArriba'], [0.42, 'palancaAtras'], [0.5, 'palancaAtras'], [0.64, 'palancaArriba'], [0.74, 'palanca'], [0.95, 'arma']];
    this._pista(1, K, u, D);
    return u > 0.12 && u < 0.85 ? 'suelta' : 'empuna';
  }

  _lanza(A, u, D, dD) {
    // coge del pecho, quita la anilla junto a la mano izquierda, carga atrás, lanza por encima del hombro y acompaña
    const K = [[0, 'arma'], [0.1, 'granadaPecho', '', 0.04], [0.14, 'granadaPecho'], [0.22, 'anilla', '', 0.02], [0.27, 'anilla'], [0.42, 'atrasAlto', '', 0.08], [0.48, 'atrasAlto2'],
      [0.6, 'suelta', '', -0.06], [0.7, 'sigue', '', 0], [0.78, 'sigue'], [0.97, 'arma', '', 0.04]];
    this._pista(1, K, u, D);
    this.enMano = u > 0.12 && u < 0.6 ? 1 : 0;
    return u > 0.08 && u < 0.585 ? 'granada' : u < 0.8 && u > 0.5 ? 'abierta' : dD;
  }

  // ------------------------------------------------------------------ vida en calma
  _gestos(dt, s, acc) {
    const g = this.gesto;
    // de pie sin hacer nada nadie es una estatua: el peso va de una pierna a otra y la vista pasea
    if (!this.paseo) this.paseo = { t: 0, a: 0, b: 0 };
    const calma = !acc && s.apunta <= 0.42 && s.rapidez < 0.4 && !s.lejos;
    if (g) {
      g.t += dt;
      const f = g.t / g.dur;
      // si solo se pone a andar, la mano baja con calma mientras echa el paso; para apuntar o recargar se deja de golpe
      const urge = acc || s.apunta > 0.42 || s.lejos;
      if (!urge && (!calma || g.sale)) g.sale = (g.sale || 0) + dt;
      if (f >= 1 || urge || g.sale >= 0.55) { this.corte = true; this.gesto = null; this.gT = 1.5 + Math.random() * 5; return; }
      g.w = suave(0, 0.2, f) * (1 - suave(0.8, 1, f)) * (1 - suave(0, 0.55, g.sale || 0));
      if (g.tipo === 'mira') { const k = f < 0.5 ? 1 : -0.8; g.mira = [g.a * k * g.w, g.b * g.w]; }
      if (g.tipo === 'revisa') g.mira = [0.1 * g.w, -0.5 * g.w];
      return;
    }
    if (!calma) { this.gT = Math.max(this.gT, 2); return; }
    this.gT -= dt;
    if (this.gT > 0 || s.saldra > 0.4) return; // a punto de echar a andar no empieza nada
    const r = Math.random();
    if (r < 0.62) this.gesto = { tipo: 'mira', t: 0, dur: 2.4 + Math.random() * 2, a: (Math.random() < 0.5 ? -1 : 1) * (0.5 + Math.random() * 0.6), b: Math.random() * 0.25 - 0.1, w: 0 };
    else if (r < 0.8 && this.ag?.cargador) this.gesto = { tipo: 'revisa', t: 0, dur: 2.3, w: 0, arma: [0, 0.06, 0.06, 14, 34, -34, 0], mano: 'cargador' };
    else if (r < 0.92) this.gesto = { tipo: 'sena', t: 0, dur: 1.9, w: 0, mano: Math.random() < 0.5 ? 'alto' : 'avanza' };
    else this.gesto = { tipo: 'casco', t: 0, dur: 1.8, w: 0, mano: 'casco' };
  }

  _sena(g, I, dI) {
    const f = g.t / g.dur, k = g.w;
    if (g.mano === 'cargador') { this._viaje(0, 'arma', 'cargador', k, 0.04, I); return k > 0.4 ? 'cargador' : dI; }
    if (g.mano === 'alto') { this._viaje(0, 'arma', 'puno', k, 0.06, I); return k > 0.3 ? 'puno' : dI; }
    if (g.mano === 'casco') { this._viaje(0, 'arma', 'casco', k, 0.08, I); return k > 0.3 ? 'abierta' : dI; }
    // avanza: brazo atrás y adelante dos veces
    const v = suave(0.2, 0.36, f) - suave(0.44, 0.56, f) + suave(0.62, 0.76, f);
    this._viaje(0, 'senaA', 'senaB', clamp(v, 0, 1), 0, I);
    const B = { p: Float64Array.from(I.p), q: Float64Array.from(I.q) };
    this._sitio(0, 'arma', TA);
    for (let i = 0; i < 3; i++) I.p[i] = lerp(TA.p[i], B.p[i], k);
    qMezcla(I.q, 0, TA.q, 0, B.q, 0, k);
    return k > 0.3 ? 'abierta' : dI;
  }
}

// cuánto puede ceder la orientación de la mano a la muñeca en cada sitio (0 = agarra algo fijo) y cuánto se levanta el codo
const LIBRE = { arma: 0, cargador: 0, cerrojo: 0.7, atras: 0.7, palanca: 0, palancaArriba: 0, palancaAtras: 0, cartucho: 0.4, fuera: 0.85 };
const ALZA = { cerrojo: 1, atras: 1, casco: 0.35, puno: 0.3, senaA: 0.2, senaB: 0.15 };
const TA = { p: new Float64Array(3), q: new Float64Array(4) }, TB = { p: new Float64Array(3), q: new Float64Array(4) };
const SITIO = { y: [0, 0, 0], n: [0, 0, 0], p: [0, 0, 0] };
// sitios sobre el cuerpo: x izquierda, y arriba, z adelante desde spine_03; eje de la mano; palma
const CUERPO = {
  bolsa: [0.1, -0.1, 0.2, [-0.75, -0.55, 0.35], [-0.2, -0.3, -0.93]],
  granadaPecho: [-0.11, -0.06, 0.2, [0.75, -0.5, 0.35], [0.2, -0.25, -0.94]],
  anilla: [0.0, 0.1, 0.27, [0.8, 0.45, 0.3], [0.1, 0.3, -0.94]],
  atrasAlto: [-0.36, 0.36, -0.14, [-0.1, 0.9, -0.42], [0.2, 0.42, 0.88]],
  atrasAlto2: [-0.34, 0.42, -0.18, [-0.05, 0.8, -0.6], [0.2, 0.6, 0.78]],
  suelta: [-0.2, 0.52, 0.42, [0.05, 0.72, 0.68], [0.1, -0.68, 0.72]],
  sigue: [0.02, 0.06, 0.52, [0.3, -0.5, 0.8], [0.25, -0.8, -0.55]],
  puno: [0.27, 0.42, 0.22, [0.05, 0.99, 0.06], [-0.62, -0.05, 0.78]],
  casco: [0.13, 0.52, 0.12, [-0.5, 0.75, -0.3], [-0.85, -0.45, -0.2]],
  senaA: [0.27, 0.3, 0.2, [0.05, 0.96, -0.12], [-0.95, 0.05, -0.2]], // de canto junto a la cara, palma hacia dentro
  senaB: [0.17, 0.2, 0.5, [-0.04, 0.3, 0.95], [-0.97, 0, -0.05]],       // y cae hacia delante, como un hacha
};

/** Base anatómica: X = y × n (el índice de la derecha mira a +X; el de la izquierda, a -X), Y = eje de la mano, Z = palma. */
function ejesMano(o, y, n) {
  let [yx, yy, yz] = y, [nx, ny, nz] = n;
  let l = 1 / (hip(yx, yy, yz) || 1); yx *= l; yy *= l; yz *= l;
  const d = nx * yx + ny * yy + nz * yz; nx -= yx * d; ny -= yy * d; nz -= yz * d;
  l = 1 / (hip(nx, ny, nz) || 1); nx *= l; ny *= l; nz *= l;
  qBase(o, 0, yy * nz - yz * ny, yz * nx - yx * nz, yx * ny - yy * nx, yx, yy, yz, nx, ny, nz);
}

/** Ejes anatómicos de una mano a partir de sus nudillos (posiciones en el espacio del hueso). lado: 0 izquierda, 1 derecha. */
export function manoAnatomica(lado, indice, corazon, menique) {
  const y = corazon, x = [0, 1, 2].map((i) => (indice[i] - menique[i]) * (lado ? 1 : -1));
  const ly = hip(...y), Y = y.map((v) => v / ly);
  const n = [x[1] * Y[2] - x[2] * Y[1], x[2] * Y[0] - x[0] * Y[2], x[0] * Y[1] - x[1] * Y[0]];
  const q = new Float64Array(4);
  ejesMano(q, Y, n);
  const ln = hip(...n), N = n.map((v) => v / ln);
  return { q, palma: Float64Array.from([0, 1, 2].map((i) => Y[i] * 0.078 + N[i] * 0.021)) };
}

/** Lo que x pasa de ±t. */
const pasa = (x, t) => (x > t ? x - t : x < -t ? x + t : 0);
/** max(0, x) redondeado: por debajo de -a es 0 y por encima de a es x. */
const suelo0 = (x, a) => (x <= -a ? 0 : x >= a ? x : ((x + a) * (x + a)) / (4 * a));

function curva(u, K) {
  let i = 0;
  while (i < K.length - 1 && u >= K[i + 1][0]) i++;
  if (i >= K.length - 1) return K[K.length - 1][1];
  return lerp(K[i][1], K[i + 1][1], suave(K[i][0], K[i + 1][0], u));
}
void qRotInv;
