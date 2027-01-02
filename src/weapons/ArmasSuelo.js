// Armas en el suelo: la de cada soldado que cae y la que suelta el jugador al cambiarla.
//   const suelo = new ArmasSuelo({ engine, bus, player }); await suelo.prepara([ids]); suelo.update(dt)
//   suelo.cerca → la que se puede coger ahora, o null   suelo.quita(a)   suelo.deja({ id, balas, reserva, origen, vel, yaw })
// Mientras el cuerpo está en el suelo, el arma es la suya: la mueve la física de la caída (Ragdoll.js) y aquí solo se sabe dónde está. Cuando ese
// soldado reaparece, su cuerpo desaparece y el arma se queda, ya con una malla propia, en el mismo sitio y la misma postura.
// Si nadie la recoge, desaparece a los VIDA segundos.
// Las mallas se hacen durante la carga y se reutilizan: en plena partida no se crea nada. Si no quedan libres de una clase, se usa la más olvidada.
import * as THREE from 'three/webgpu';
import { WeaponVisual, weaponTemplate } from '../ai/character/WeaponVisuals.js';
import { applyAmbient } from '../ai/character/ambient.js';
import { cajaArma } from '../ai/character/Ragdoll.js';
import { WEAPONS } from './WeaponDefs.js';
import { CARGA } from '../core/Carga.js';
import { clamp } from './anim.js';

const RESERVA = { toro_ar: 4, chispa_smg: 3, trueno_sg: 2, halcon_sr: 2, bravo_pistol: 2 }; // mallas de cada una
const VIDA = 20; // s en el suelo si nadie la recoge
const HUNDE = 0.8; // s que tarda en irse: se mete en el suelo
const ALCANCE = 1.75; // m, de los pies al arma
const PISA = 1.05; // m: a esta distancia se recoge la munición de un arma como la que se lleva
const LEJOS = 60; // m a los que deja de dibujarse
const GRAVEDAD = 9.8;
const GRUESO = 0.032; // m: medio cajón de mecanismos. Lo que sobresale más (el cerrojo) queda debajo, contra el suelo
const ABAJO = new THREE.Vector3(0, -1, 0), UNO = new THREE.Vector3(1, 1, 1);

const _p = new THREE.Vector3(), _d = new THREE.Vector3(), _n = new THREE.Vector3(), _f = new THREE.Vector3(), _x = new THREE.Vector3(), _y = new THREE.Vector3(), _z = new THREE.Vector3();
const _c = new THREE.Vector3(), _cam = new THREE.Vector3(), _q = new THREE.Quaternion(), _m = new THREE.Matrix4(), _e = new THREE.Euler();

export class ArmasSuelo {
  constructor({ engine, bus, player }) {
    Object.assign(this, { engine, bus, player });
    this.lista = []; // { id, balas, reserva, bot | malla, c (centro), q, … }
    this.libres = {}; // id → mallas sin usar
    this.tpl = {};
    this.cerca = null;
    this.vale = () => true; // cuáles puede coger el jugador (lo pone WeaponSystem)
    this.t = 0;
    this._n = 0;
    this._offs = [
      bus.on('bot:death', (e) => this._cae(e.bot)),
      bus.on('bot:levanta', (e) => this._separa(e.bot)),
    ];
  }

  get col() { return this.engine.collision; }

  /** Hace las mallas de estas armas. Con la pantalla de carga delante: así se compilan con todo lo demás. */
  async prepara(ids) {
    for (const id of ids) {
      if (this.libres[id] || !WEAPONS[id]) continue;
      const tpl = (this.tpl[id] = await weaponTemplate(this.engine, id));
      if (this.fuera) return;
      this.libres[id] = Array.from({ length: RESERVA[id] || 2 }, () => {
        const v = new WeaponVisual(tpl, { scene: this.engine.scene });
        v.root.visible = false;
        this.engine.scene.add(v.root);
        return v;
      });
    }
  }

  // ------------------------------------------------------------------ entran y salen
  _cae(bot) {
    const w = bot?.avatar?.weapon, id = w?.tpl.id;
    if (!this.libres[id]) return;
    const { magSize } = WEAPONS[id];
    const balas = Math.max(bot.weapon?.ammo ?? magSize, Math.ceil(magSize * 0.3));
    this.lista.push(this._nueva({ id, bot, balas, reserva: Math.round(magSize * (1 + Math.random())) }));
  }

  _nueva(o) {
    return {
      malla: null, bot: null, caja: cajaArma(this.tpl[o.id]), c: new THREE.Vector3(), q: new THREE.Quaternion(), v: new THREE.Vector3(), w: new THREE.Vector3(),
      quieta: false, bote: false, posa: 0, qFin: new THREE.Quaternion(), cFin: new THREE.Vector3(), desde: this.t, hasta: this.t + VIDA, amb: -1, ...o,
    };
  }

  /** El soldado va a reaparecer: su arma se queda donde está. */
  _separa(bot) {
    const a = this.lista.find((x) => x.bot === bot);
    if (!a) return;
    a.bot = null;
    this._lee(a, bot.avatar.weapon.root.matrix);
    if (!this._malla(a)) { this.quita(a); return; }
    // si estaba encima del cuerpo, de pie contra algo o aún cayendo, acaba de caer ella sola
    const aire = this._aire(a);
    if (bot.muneco?.quieto && aire > -0.06 && aire < 0.035 && Math.abs(_f.set(0, 0, -1).applyQuaternion(a.q).y) < 0.5) a.quieta = true;
    else this._suelta(a);
    this._pinta(a);
  }

  /** Suelta un arma en el aire: la que el jugador cambia por otra, o la que se le cae al morir. */
  deja({ id, balas, reserva, origen, vel, yaw }) {
    if (!this.libres[id]) return null;
    const a = this._nueva({ id, balas, reserva });
    if (!this._malla(a)) return null;
    a.c.copy(origen);
    a.q.setFromEuler(_e.set(-0.25, yaw + (Math.random() - 0.5) * 0.7, Math.random() < 0.5 ? 0.9 : -0.9, 'YXZ'));
    a.v.copy(vel);
    a.w.set(Math.random() - 0.5, (Math.random() - 0.5) * 3, Math.random() - 0.5).multiplyScalar(2);
    this.lista.push(a);
    this._pinta(a);
    return a;
  }

  quita(a) {
    const i = this.lista.indexOf(a);
    if (i >= 0) this.lista.splice(i, 1);
    if (this.cerca === a) this.cerca = null;
    if (a.malla) {
      a.malla.root.visible = false;
      this.libres[a.id].push(a.malla);
      a.malla = null;
    } else if (a.bot?.avatar) a.bot.avatar.quitaArma(); // se la lleva del cuerpo
  }

  /** El jugador la está cogiendo: que no se vaya a medio camino. */
  espera(a) { a.hasta = Math.max(a.hasta, this.t + 2); }

  /** Una malla libre de esa clase o, si no hay, la del arma que menos falta hace. */
  _malla(a) {
    const l = this.libres[a.id];
    if (!l.length) {
      const pies = this.player.position;
      let peor = null, k = -Infinity;
      for (const o of this.lista) {
        if (o.id !== a.id || !o.malla) continue;
        const v = this.t - o.desde + (o.c.distanceTo(pies) > 25 ? 1000 : 0);
        if (v > k) { k = v; peor = o; }
      }
      if (peor) this.quita(peor);
    }
    a.malla = l.pop() || null;
    return !!a.malla;
  }

  // ------------------------------------------------------------------ dónde está
  _lee(a, matriz) {
    matriz.decompose(_p, a.q, _d);
    a.c.copy(a.caja.com).applyQuaternion(a.q).add(_p);
  }

  _pinta(a) {
    const r = a.malla.root;
    _p.copy(a.caja.com).applyQuaternion(a.q).negate().add(a.c);
    r.matrix.compose(_p, a.q, UNO);
    r.matrixWorld.copy(r.matrix);
  }

  /** Cuánto le falta para tocar el suelo: de sus cuatro puntos de apoyo, el que esté más cerca. */
  _aire(a) {
    let k = Infinity;
    for (const [x, y, z, r] of a.caja.esf) {
      _p.set(x, y, z).sub(a.caja.com).applyQuaternion(a.q).add(a.c);
      _p.y += 0.3;
      const h = this.col.raycast(_p, ABAJO, 4, { solid: true });
      if (h) k = Math.min(k, h.distance - 0.3 - r);
    }
    return k;
  }

  _suelta(a) { a.quieta = a.bote = false; a.posa = 0; a.v.set(0, 0, 0); a.w.set(0, 0, 0); }

  /** Cae, rebota en lo que encuentra y, al llegar al suelo, se tumba de lado. */
  _vuela(a, dt) {
    if (a.posa > 0) { // ya toca: acaba de tumbarse
      a.posa = Math.min(1, a.posa + dt / 0.25);
      const k = a.posa >= 1 ? 1 : 1 - Math.exp(-dt * 16);
      a.q.slerp(a.qFin, k);
      a.c.lerp(a.cFin, k);
      a.quieta = a.posa >= 1;
      return;
    }
    const pasos = clamp(Math.ceil((a.v.length() * dt) / 0.1), 1, 6), h = dt / pasos;
    for (let i = 0; i < pasos; i++) {
      const agua = this.col.agua, moja = agua ? agua.hondo(a.c.x, a.c.y, a.c.z) > 0 : false;
      if (moja && !a.moja) this.bus.emit('agua', { position: a.c.clone().setY(agua.cota), fuerza: 1.3 });
      a.moja = moja;
      a.v.y -= GRAVEDAD * h * (moja ? 0.6 : 1);
      if (moja) a.v.multiplyScalar(1 / (1 + 3.5 * h));
      const v = a.v.length();
      if (v < 1e-4) continue;
      const g = this.col.raycast(a.c, _d.copy(a.v).divideScalar(v), v * h + 0.07, { solid: true });
      if (!g) { a.c.addScaledVector(a.v, h); continue; }
      _n.copy(g.normal);
      const contra = -a.v.dot(_n), suelo = _n.y > 0.55;
      a.c.copy(g.point).addScaledVector(_n, 0.07);
      a.v.addScaledVector(_n, contra).multiplyScalar(0.55); // lo que iba a lo largo de lo que ha tocado
      if (contra > 0.8) this.bus.emit('arma:cae', { arma: a, position: a.c.clone(), fuerza: contra, surface: g.surface, weaponId: a.id });
      if (suelo && (contra < 2.4 || a.bote)) { this._tumba(a, _n); return; }
      a.v.addScaledVector(_n, contra * 0.24);
      if (suelo) a.bote = true;
      a.w.multiplyScalar(0.5);
    }
    const w = a.w.length();
    if (w > 1e-3) a.q.premultiply(_q.setFromAxisAngle(_d.copy(a.w).divideScalar(w), w * dt)).normalize();
    if (a.c.y < (this.engine.world?.bounds?.min.y ?? -30) - 10) this.quita(a); // se ha salido del mapa
  }

  /** Postura final: de lado y con el cañón a lo largo del suelo que tiene debajo, también en cuestas y escalones. */
  _tumba(a, n) {
    const r = a.caja.largo * 0.42;
    _f.set(0, 0, -1).applyQuaternion(a.q).setY(0);
    if (_f.lengthSq() < 1e-4) _f.set(1, 0, 0);
    _f.normalize();
    const alto = (s) => {
      _c.copy(a.c).addScaledVector(_f, s * r);
      _c.y += 0.35;
      return this.col.raycast(_c, ABAJO, 1.2, { solid: true })?.point.y ?? null;
    };
    const g0 = alto(0) ?? a.c.y - 0.07, g1 = alto(1) ?? g0, g2 = alto(-1) ?? g0;
    const lado = Math.sign(_x.set(1, 0, 0).applyQuaternion(a.q).dot(n)) || 1;
    _z.copy(_f).setY(clamp((g1 - g2) / (2 * r), -0.65, 0.65)).normalize().negate(); // el +Z del arma, hacia la culata
    _x.copy(n).addScaledVector(_z, -n.dot(_z)).normalize().multiplyScalar(lado);
    _y.crossVectors(_z, _x);
    a.qFin.setFromRotationMatrix(_m.makeBasis(_x, _y, _z));
    const bb = this._medidas(a.id), costado = Math.min(GRUESO, lado > 0 ? -bb.min.x : bb.max.x);
    a.cFin.set(a.c.x, Math.max(g0, (g1 + g2) / 2), a.c.z).addScaledVector(n, costado + 0.002);
    a.posa = 1e-3;
    a.bote = false;
  }

  _medidas(id) {
    const t = this.tpl[id];
    if (!t.medidas) {
      t.medidas = new THREE.Box3();
      for (const { geometry: g } of t.lods[0]) { if (!g.boundingBox) g.computeBoundingBox(); t.medidas.union(g.boundingBox); }
    }
    return t.medidas;
  }

  // ------------------------------------------------------------------ bucle
  update(dt) {
    if (!(dt > 0)) return;
    this.t += dt;
    this._n++;
    const { engine, lista } = this, cam = engine.camera.getWorldPosition(_cam), sonda = engine.world?.ambientProbe;
    const lejos = LEJOS * (CARGA.piezas ?? 1);
    for (let i = lista.length - 1; i >= 0; i--) {
      const a = lista[i];
      if (a.bot) { this._lee(a, a.bot.avatar.weapon.root.matrix); continue; }
      const movida = !a.quieta;
      if (movida) { this._vuela(a, dt); if (!a.malla) continue; this._pinta(a); }
      if (this.t > a.hasta) {
        if (this.t > a.hasta + HUNDE) { this.quita(a); continue; }
        a.c.y -= (0.1 / HUNDE) * dt;
        this._pinta(a);
      }
      const d = a.c.distanceTo(cam), r = a.malla.root;
      r.visible = d < lejos;
      if (!r.visible) continue;
      a.malla.setLod(d < 6 ? 0 : d < 18 ? 1 : 2);
      a.malla.setShadow(d < CARGA.sombraArma);
      if (a.amb < 0 || (movida && a.quieta)) { // la luz del sitio donde está
        a.amb = sonda?.factor(_p.copy(a.c).setY(a.c.y + 0.6)) ?? 1;
        applyAmbient(a.malla.mats, a.amb);
      }
    }
    if (this._n % 12 === 0 && lista.length) { // de una en una: si lo que tenía debajo (una mesa, una silla) ya no está, acaba de caer
      const a = lista[(this._n / 12) % lista.length];
      if (a.malla && a.quieta && this.t < a.hasta && a.c.distanceToSquared(cam) < 900 && this._aire(a) > 0.09) this._suelta(a);
    }
    if (this._n % 4 === 0) this._mira();
  }

  /** La que se puede coger: a mano, más o menos delante y sin una pared en medio. */
  _mira() {
    const p = this.player, pies = p.position;
    this.cerca = null;
    if (!p.alive) return;
    let mejor = null, k = Infinity;
    const fx = -Math.sin(p.yaw), fz = -Math.cos(p.yaw);
    for (const a of this.lista) {
      const dx = a.c.x - pies.x, dz = a.c.z - pies.z, dy = a.c.y - pies.y, d = Math.hypot(dx, dz);
      if (d > ALCANCE || dy > 1.6 || dy < -1 || (a.bot && this.t - a.desde < 0.6) || this.t > a.hasta || !this.vale(a)) continue;
      const frente = d > 0.05 ? (dx * fx + dz * fz) / d : 1;
      if (frente < 0.15 && d > 0.8) continue;
      const v = d - frente * 0.6;
      if (v < k) { k = v; mejor = a; }
    }
    if (mejor && this.col.lineOfSight(p.eyePosition, _p.copy(mejor.c).setY(mejor.c.y + 0.12))) this.cerca = mejor;
  }

  /** ¿La tiene el jugador a los pies? */
  pisada(a) {
    const pies = this.player.position;
    return Math.abs(a.c.y - pies.y) < 1 && Math.hypot(a.c.x - pies.x, a.c.z - pies.z) < PISA;
  }

  dispose() {
    this.fuera = true;
    for (const off of this._offs) off();
    for (const a of this.lista) a.malla?.dispose();
    for (const l of Object.values(this.libres)) for (const v of l) v.dispose();
    this.lista.length = 0;
    this.libres = {};
    this.cerca = null;
  }
}
