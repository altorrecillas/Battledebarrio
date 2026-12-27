// Ayuda a la puntería con mando, como en los juegos de consola. Con ratón no hace nada.
//   Freno     la mirada va más despacio al pasar por encima de un enemigo. No al seguir a uno que se mueve: ahí costaría más que sin ayuda
//   Compañía  si el enemigo (o el jugador) se mueve, la mirada le sigue en parte mientras se toque la palanca de mirar; solo andando, apenas; corriendo, nada
//   Tirón     al empezar a apuntar cerca de uno, un empujón corto hacia él
// Nunca con compañeros ni con quien no se ve: la línea de visión se comprueba unas pocas veces por segundo.
import * as THREE from 'three/webgpu';

const G = Math.PI / 180;
const NIVEL = { normal: { freno: 0.5, sigue: 0.5, tiron: 0.65 }, suave: { freno: 0.3, sigue: 0.25, tiron: 0.35 } };
const LEJOS = 75; // m
const MIRA = 0.07; // s entre dos comprobaciones de visión
const OLVIDO = 0.25; // s sin confirmar que se le ve para dejar de ayudar
const TIRON = 0.17; // s que dura el tirón
const ANCHO = 0.42; // m, medio cuerpo
const _p = new THREE.Vector3();
const giro = (a) => { a %= Math.PI * 2; return a > Math.PI ? a - Math.PI * 2 : a < -Math.PI ? a + Math.PI * 2 : a; };

export class AyudaPunteria {
  constructor({ player, combat, collision, mando }) {
    Object.assign(this, { player, combat, collision, mando });
    this.freno = 1; // por cuánto se multiplica la velocidad de la mirada
    this.yaw = this.pitch = 0; // lo que se suma a la mirada en este fotograma
    this.blanco = null;
    this._visto = -Infinity;
    this._otra = 0;
    this._t = 0;
    this._dy = this._dp = 0; // dirección al blanco en el fotograma anterior
    this._w = 0; // rad/s a los que se va de lado, suavizado
    this._apuntaba = false;
    this._tiron = 0;
    this._ty = this._tp = 0;
    this.d = { yaw: 0, pitch: 0, eYaw: 0, ePitch: 0, dist: 0, err: 0, radio: 0 };
    this._d2 = { ...this.d };
  }

  olvida() { this.blanco = null; this.freno = 1; this._tiron = 0; this._visto = -Infinity; }

  /** Dónde queda una entidad respecto a la mirada. El cuerpo entero vale: no baja la mira de la cabeza al pecho. */
  _mide(e, o) {
    const p = this.player, ojo = p.eyePosition, c = e.boundsCenter, alto = Math.max(0.5, (e.eyePosition?.y ?? c.y + 0.7) - c.y);
    const dx = c.x - ojo.x, dz = c.z - ojo.z, h = Math.max(0.3, Math.hypot(dx, dz));
    o.dist = Math.hypot(h, c.y - ojo.y);
    o.yaw = Math.atan2(-dx, -dz);
    const abajo = Math.atan2(c.y - alto * 0.3 - ojo.y, h), arriba = Math.atan2(c.y + alto - ojo.y, h);
    o.pitch = Math.min(arriba, Math.max(abajo, p.pitch));
    o.centro = (abajo + arriba) / 2;
    o.eYaw = giro(o.yaw - p.yaw);
    o.ePitch = o.pitch - p.pitch;
    o.err = Math.hypot(o.eYaw * Math.cos(p.pitch), o.ePitch);
    o.radio = Math.min(6 * G, Math.atan(ANCHO / h)); // a dos pasos ocuparía media pantalla
    return o;
  }

  _seVe(e) {
    const ojo = this.player.eyePosition, col = this.collision;
    return col.lineOfSight(ojo, _p.copy(e.boundsCenter).setY(e.boundsCenter.y + 0.25)) || (!!e.eyePosition && col.lineOfSight(ojo, _p.copy(e.eyePosition)));
  }

  /** El enemigo a la vista más cercano a la mira dentro de `cono`. */
  _busca(cono) {
    const { player, combat } = this;
    let mejor = null, nota = Infinity, segundo = null, nota2 = Infinity;
    for (let i = 0; i < combat.entities.length; i++) {
      const e = combat.entities[i];
      if (e === player || !e.alive || !e.boundsCenter || (e.team != null && e.team === player.team)) continue;
      const d = this._mide(e, this._d2);
      if (d.dist > LEJOS || d.err > cono + d.radio) continue;
      const n = d.err + (e === this.blanco ? -1.2 * G : 0) + d.dist * 0.0004;
      if (n < nota) { segundo = mejor; nota2 = nota; mejor = e; nota = n; } else if (n < nota2) { segundo = e; nota2 = n; }
    }
    return mejor && this._seVe(mejor) ? mejor : segundo && this._seVe(segundo) ? segundo : null;
  }

  /** mirando, andando: fuerza de las palancas (0..1) · gira: hacia dónde (el signo, como yaw) · apunta: se está pidiendo apuntar · telescopica: con esa mira */
  update(dt, { mirando, andando, gira, apunta, telescopica }) {
    this.yaw = this.pitch = 0;
    const n = this.mando.activo ? NIVEL[this.mando.ajustes.ayuda] : null, p = this.player;
    if (!n || !p.alive || dt <= 0 || (p.sprinting && !apunta)) { this.olvida(); this._apuntaba = apunta; return; }
    this._t += dt;
    const ads = p.adsFactor, empieza = apunta && !this._apuntaba && ads < 0.5;
    this._apuntaba = apunta;
    if (empieza || (this._otra -= dt) <= 0) {
      this._otra = MIRA;
      const e = this._busca(empieza ? 5 * G : 4 * G);
      if (e) {
        if (e !== this.blanco) { this.blanco = e; const d = this._mide(e, this.d); this._dy = d.yaw; this._dp = d.centro; this._w = 0; }
        this._visto = this._t;
      }
    }
    if (this.blanco && (!this.blanco.alive || this._t - this._visto > OLVIDO)) this.blanco = null;
    let freno = 1;
    if (this.blanco) {
      const d = this._mide(this.blanco, this.d), cerca = d.radio + (ads > 0.5 ? 0.9 : 1.6) * G;
      const dentro = Math.min(1, Math.max(0, 1.6 - d.err / cerca) / 0.6); // 1 encima del cuerpo, 0 a poco más de medio cuerpo de él
      const lejania = telescopica && ads > 0.5 ? 0.5 : 1; // con la mira telescópica se ayuda la mitad
      const va = giro(d.yaw - this._dy), con = mirando > 0.02 ? 1 : andando > 0.05 ? 0.35 * andando : 0;
      this._w += (va / dt - this._w) * (1 - Math.exp(-dt * 15));
      const siguiendo = this._w * gira > 0 ? Math.min(1, Math.abs(this._w) / (6 * G)) : 0; // la palanca va con él
      freno = 1 - n.freno * dentro * lejania * (1 - siguiendo);
      if (con) {
        const k = n.sigue * dentro * lejania * con, tope = 70 * G * dt;
        this.yaw = Math.min(tope, Math.max(-tope, va)) * k;
        this.pitch = Math.min(tope, Math.max(-tope, d.centro - this._dp)) * k * 0.6;
      }
      if (empieza && d.err > d.radio * 0.5 && d.err < 5 * G + d.radio) {
        this._tiron = TIRON;
        this._ty = d.eYaw * n.tiron * lejania;
        this._tp = d.ePitch * n.tiron * lejania;
      }
      this._dy = d.yaw;
      this._dp = d.centro;
    } else this._tiron = 0;
    if (this._tiron > 0) { // sale rápido y acaba suave
      const a = 1 - this._tiron / TIRON, b = Math.min(1, a + dt / TIRON), s = (x) => 1 - (1 - x) ** 2;
      this.yaw += this._ty * (s(b) - s(a));
      this.pitch += this._tp * (s(b) - s(a));
      this._tiron -= dt;
    }
    this.freno += (freno - this.freno) * (1 - Math.exp(-dt * (freno < this.freno ? 22 : 12)));
  }
}
