// Lo que se cae, se empuja y se rompe del escenario: sillas, mesas, bombonas, bidones, cajas y macetas.
//
// Junta las piezas de ello, que por separado no saben nada del juego:
//   physics/Sueltos.js    el cálculo de lo que se mueve entero
//   sueltos/fichas.js     qué hace cada modelo: se rompe, se mueve o ni una cosa ni la otra
//   sueltos/Moviles.js    el dibujo de lo que se está moviendo · sueltos/Trozos.js el de lo roto · sueltos/Cascos.js cómo caen los trozos
//   props.js              las piezas quietas: esconde(i), coloca(i, matriz)
//
// Un objeto es su número `i` en `lugares`. Mientras nadie lo toque es una pieza más del mapa: ni cuerpo, ni dibujo, ni cuentas. Al tocarlo, sus
// triángulos se apagan en la malla de colisión, deja de estar entre las quietas (dibujo y sombra) y aparece en el mismo sitio entre lo que se
// mueve. Al quedarse quieto vuelve con las quietas, ahora ahí, y las balas y las personas lo encuentran donde está (Sueltos.rayo y choca).
//
// Con partidas en red, manda uno: los demás no llaman a bala() ni a granada(), y repiten con rompe(i) lo que diga (el aviso `suelto:rompe`
// lleva el número). `estado()` y `ponEstado()` cuentan y ponen todo lo que haya cambiado, para quien entra a mitad.
//
// Avisos por el bus: suelto:golpe, suelto:rueda, suelto:tiro, suelto:rompe y suelto:chorro (los oyen audio/sueltos.js y fx/roturas.js).
import * as THREE from 'three/webgpu';
import { Sueltos } from '../physics/Sueltos.js';
import { FORMAS } from '../physics/formasSueltas.js';
import { EMPUJE_BALA, FICHAS, ROMPE_GRANADA } from './sueltos/fichas.js';
import { Cascos } from './sueltos/Cascos.js';

const TOPE = 40; // despiertos a la vez, como mucho: el sitio se reserva al cargar
const CABEN = { low: 14, medium: 24, high: 40, ultra: 40 };
const ROTAS = { low: 4, medium: 8, high: 16, ultra: 20 }; // cuántas cosas rotas pueden estar cayendo a la vez; las demás salen ya caídas
const LEJOS = { low: 25, medium: 40, high: 60, ultra: 80 }; // m: más allá, lo que se rompe sale ya caído
const POR_FOTOGRAMA = 3; // cosas que se rompen en un fotograma: una granada las va cogiendo según le llega la onda
const MACIZO = 60; // kg: las macetas que pesan más no se mueven enteras, solo se rompen
const PIEL = { aluminio: 'metal', madera: 'wood', bombona: 'metal', bidon: 'metal', plastico: 'plastic' };
const ABAJO = new THREE.Vector3(0, -1, 0);
const _m = new THREE.Matrix4(), _a = new Float32Array(16), _o = new THREE.Vector3(), _p = new THREE.Vector3(), _q = new THREE.Vector3(), _c = new THREE.Color();

export class ObjetosSueltos {
  /**
   * Antes de loadKitProps: apunta qué piezas del mapa son objetos sueltos (la malla de colisión tiene que saber de quién es cada triángulo).
   * @param {object[]} piezas  campo `props` del mapa
   */
  constructor(engine, piezas) {
    this.engine = engine;
    this.colision = engine.collision;
    this.bus = engine.bus;
    this.tope = TOPE;
    this.lugares = [];
    this.de = []; // número → índice en `props` del mapa
    piezas.forEach((p, k) => { if (p.kind === 'kit' && !p.burned && FORMAS[p.id] && FICHAS[p.id]?.que !== 'fijo' && !p.noshoot) { this.lugares.push(p); this.de.push(k); } });
    this.numero = new Map(this.de.map((k, i) => [k, i]));
    const f = (this.fisica = new Sueltos(this.colision, { tope: TOPE }));
    f.registra(this.lugares);
    this.orden = f.orden;
    this.fichas = this.lugares.map((p) => FICHAS[p.id]);
    this.lugares.forEach((p, i) => { f.fino[i] = p.nocol ? 1 : 0; f.clavado[i] = this.fichas[i].cuelga || (this.fichas[i].que === 'rompe' && 1 / f.im[i] > MACIZO) ? 1 : 0; });
    this.lugares.forEach((p, i) => { if (f.fino[i]) f.piel[i] = PIEL[this.fichas[i].son] ?? 'concrete'; }); // a los demás se la pone la malla de colisión
    this.hayFinos = f.fino.includes(1);
    this.colision.sueltos = f;
    this.colision.objetos = this;
    this.tiros = new Uint8Array(this.lugares.length);
    this.rotos = new Map(); // número → su Trozos.rompe
    this.cola = []; // lo que ha de romperse: { i, d (m que le faltan a la onda), ... }
    this.nuevos = []; // despiertos desde el último fotograma: aún hay que quitarlos de las quietas
    this.recien = new Set(); // de esos, los que han despertado dentro del cálculo
    this.kit = null;
    this.activo = false;
    this.dentro = false; // en mitad del cálculo
    f.alDespertar = (i) => this._despierta(i);
    f.alDormir = (i) => this._duerme(i);
    f.alGolpear = () => this._golpes();
    const on = (e, g) => { this.bus.on(e, g); return () => this.bus.off(e, g); };
    this._bajas = [on('match:start', () => this.recoge()), on('ui:menu', (e) => { if (e?.open) this.recoge(); }), on('engine:quality', () => this._calidad())];
    this._calidad();
  }

  /** ¿Hay que tener listo el dibujo de este modelo moviéndose? */
  entero(id) { return !FICHAS[id].cuelga; }

  _calidad() {
    const q = this.engine.settings?.quality ?? 'high';
    this.fisica.caben = CABEN[q] ?? TOPE;
    this.maxRotas = ROTAS[q] ?? 16;
    this.lejos = LEJOS[q] ?? 60;
  }

  /** Con la malla de colisión ya hecha, tras la pantalla de carga: mira en qué se apoya cada cosa y ensaya. */
  prepara(kit) {
    const t0 = performance.now(), f = this.fisica;
    this.kit = kit;
    this.cascos = kit.trozos && new Cascos(this.colision, kit.trozos, (clave, son, p, vel, masa) => this._suena(clave, son, p, vel, masa));
    this.lugares.forEach((p, i) => {
      if (f.clavado[i]) return;
      // Si lo que lo sujeta no está en la malla sólida (losas de balcón de la Calle del Sol, barandas) caería a través: ahí se queda; si se rompe, solo eso
      const o = i * 3, y0 = f.cj[i * 6 + 1];
      let hay = !!this.colision.rayoMapa(_o.set(f.P[o], y0 + 0.1, f.P[o + 2]), ABAJO, 0.22, true);
      if (!hay) for (let j = 0; j < f.n && !hay; j++) { const c = j * 6; hay = j !== i && !f.clavado[j] && this.fichas[j].son !== 'tiesto' && Math.abs(f.cj[c + 4] - y0) < 0.06 && f.P[o] > f.cj[c] && f.P[o] < f.cj[c + 3] && f.P[o + 2] > f.cj[c + 2] && f.P[o + 2] < f.cj[c + 5]; } // sobre una mesa o una caja
      // El mapa tiene algo suyo metido en el mismo sitio (la caja de choque de una mesa puesta, con los vasos fundidos en el nivel): tampoco se mueve
      const alto = f.cj[i * 6 + 4] - y0;
      if (!hay || this.colision.rayoMapa(_o.set(f.P[o], y0 + alto + 0.05, f.P[o + 2]), ABAJO, 0.05 + alto * 0.35, true)) f.clavado[i] = 1;
    });
    this.activo = this.lugares.length > 0;
    if (this.activo) this._ensaya();
    console.info(`[sueltos] ${this.lugares.length} objetos (${f.clavado.reduce((a, b) => a + b, 0)} solo se rompen) en ${(performance.now() - t0).toFixed(0)} ms`);
  }

  /**
   * Un ensayo general a puerta cerrada: dos granadas donde más cosas hay, tiros y una de cada cosa que se rompe. El navegador traduce el código la
   * primera vez que lo ve correr en serio, y sin esto la primera granada de la partida se comía 15 ms.
   */
  _ensaya() {
    const F = this.fisica, L = this.lugares, c = new THREE.Vector3(), d = new THREE.Vector3(0.6, -0.3, 0.74).normalize(), v = { x: 4, y: 0, z: 3 };
    F.calienta();
    this.ensayo = true;
    const cerca = (i) => L.reduce((n, p, j) => n + (!F.clavado[j] && Math.hypot(p.pos[0] - L[i].pos[0], p.pos[1] - L[i].pos[1], p.pos[2] - L[i].pos[2]) < 4), 0);
    const mas = L.map((p, i) => [F.clavado[i] ? 0 : cerca(i), i]).sort((a, b) => b[0] - a[0]);
    const sitios = [mas[0], mas.find(([, i]) => Math.hypot(L[i].pos[0] - L[mas[0][1]].pos[0], L[i].pos[2] - L[mas[0][1]].pos[2]) > 12)].filter((s) => s?.[0]);
    const vistos = new Set(), fragiles = L.map((p, i) => i).filter((i) => this.fichas[i].que === 'rompe' && !vistos.has(L[i].id) && vistos.add(L[i].id));
    for (let k = 0; k < 3; k++) {
      const s = sitios[k % sitios.length];
      if (s) { c.fromArray(L[s[1]].pos); c.x += 0.4; c.y += 0.15; this.granada(c, 7); }
      for (const i of fragiles) this._encola({ i, d: 0, bala: { dir: d, empuje: 3 } });
      for (let t = 0; t < 100; t++) {
        if (s && t % 12 === 0) { const i = mas[(t / 12) % mas.length][1]; _q.set(F.P[i * 3], F.P[i * 3 + 1], F.P[i * 3 + 2]); this._da(i, _q, d, 3); F.rayo(_o.copy(_q).addScaledVector(d, -2), d, 4); }
        if (s) { c.x += 0.02; F.pasa(c, v, 0.34, 1.78); F.choca(c, 0.34, 1.78); }
        this.update(1 / 60);
        this.kit.moviles.update();
      }
      this.recoge();
    }
    this.ensayo = false;
  }

  /** En el ensayo no se entera nadie. */
  _avisa(que, datos) { if (!this.ensayo) this.bus.emit(que, datos); }

  // ---------------------------------------------------------------------------------------------- lo que los toca
  /**
   * Una bala (o un perdigón) que sale de `o` hacia `d` y ha dado en `hit` (Combat.hitscan) o en nada.
   * Las sillas de lamas no la paran: les da y sigue.
   */
  bala(o, d, hit, def, lejos, tirador = null) {
    if (!this.activo) return;
    const J = EMPUJE_BALA[def.id] ?? 3, fin = hit ? hit.distance : lejos, f = this.fisica;
    if (this.hayFinos) {
      _o.copy(o);
      let queda = fin;
      for (let k = 0; k < 3; k++) {
        const h = f.rayo(_o, d, queda, false, true);
        if (!h) break;
        const i = h.i, x = h.distance;
        _q.copy(h.point);
        if (k === 0) this._avisa('impact', { point: _q.clone(), normal: _p.copy(h.normal).clone(), surface: f.piel[i], weaponId: def.id, shooter: tirador, object: null, dir: d });
        this._da(i, _q, d, J);
        _o.copy(_q).addScaledVector(d, 0.5);
        queda -= x + 0.5;
      }
    }
    if (hit?.kind !== 'world') return;
    if (hit.suelto >= 0) this._da(hit.suelto, hit.point, d, J);
    else if (FICHAS[hit.object?.userData.id]?.chorro) this._perfora(hit);
    this._alDia();
  }

  _da(i, p, d, J) {
    const f = this.fichas[i], F = this.fisica;
    if (f.que === 'rompe' && ++this.tiros[i] >= f.tiros) { this._encola({ i, d: 0, bala: { dir: { x: d.x, y: d.y, z: d.z }, empuje: J } }); return; }
    F.tiro(i, p, d, J * f.cede);
    this._avisa('suelto:tiro', { son: f.son, position: p, masa: 1 / F.im[i] });
  }

  _perfora(hit) {
    const { object: { userData: { id } }, point: p, normal } = hit, c = FICHAS[id].chorro;
    if (Math.abs(normal.y) > 0.5) return;
    let y = Infinity, m = 4; // la pieza de ese modelo más cercana
    for (const q of this.engine.world?.depositos ?? []) { const l = Math.hypot(q.pos[0] - p.x, q.pos[2] - p.z); if (q.id === id && l < m) { m = l; y = p.y - q.pos[1]; } }
    if (y > c.alto[0] && y < c.alto[1]) this._avisa('suelto:chorro', { position: p, normal, fuerza: c.fuerza });
  }

  /** Una explosión de `radio` metros en `c`: parte lo frágil que tenga cerca y a la vista, y tira lo demás. */
  granada(c, radio = 7) {
    if (!this.activo) return;
    const F = this.fisica, k = Math.min(2, radio / 7), R = ROMPE_GRANADA * k, fuerza = 115 * k * k, caen = new Set();
    for (let i = 0; i < F.n; i++) {
      if (this.fichas[i].que !== 'rompe' || F.E[i] === 3) continue;
      const a = i * 6, dx = Math.max(F.cj[a] - c.x, 0, c.x - F.cj[a + 3]), dy = Math.max(F.cj[a + 1] - c.y, 0, c.y - F.cj[a + 4]), dz = Math.max(F.cj[a + 2] - c.z, 0, c.z - F.cj[a + 5]), d = Math.hypot(dx, dy, dz);
      if (d < R && !this._tapado(c, i)) { caen.add(i); this._encola({ i, d, onda: { x: c.x, y: c.y, z: c.z, fuerza } }); }
    }
    F.onda(c, { radio, fuerza, tapado: (a, b) => this.colision.tapaMapa(a, b), salvo: (i) => caen.has(i) });
    this._alDia();
  }

  /** ¿Hay mapa entre la explosión y el objeto? Vale con que se le vea el centro o lo alto. */
  _tapado(c, i) {
    const F = this.fisica, a = i * 3;
    _o.set(c.x, c.y + 0.25, c.z);
    return this.colision.tapaMapa(_o, _p.set(F.P[a], F.P[a + 1], F.P[a + 2])) && this.colision.tapaMapa(_o, _p.set(F.P[a], F.cj[i * 6 + 4], F.P[a + 2]));
  }

  _encola(x) {
    if (this.cola.some((y) => y.i === x.i)) return;
    this.cola.push(x);
    if (this.cola.length > 1) this.cola.sort((a, b) => a.d - b.d); // primero, lo de más cerca
  }

  /**
   * Rompe el objeto i, esté donde esté. `quieto`: sale ya caído (para lo que otro diga que ya estaba roto).
   * @returns {boolean} false si ya lo estaba o su modelo no se rompe
   */
  rompe(i, { bala = null, onda = null, quieto = false } = {}) {
    const F = this.fisica, f = this.fichas[i], T = this.kit?.trozos, p = this.lugares[i];
    if (!f || f.que !== 'rompe' || this.rotos.has(i) || !T) return false;
    if (F.E[i] === 0) _m.copy(this.kit.matriz(i)); else { F.matriz(i, _a, 0); _m.fromArray(_a); }
    const r = T.rompe(p.id, _m, f.son === 'tiesto' ? this.kit.tinte(i, _c) : null, i);
    if (!r) return false;
    const a = i * 3, v = [F.V[a], F.V[a + 1], F.V[a + 2]], masa = 1 / F.im[i], x = F.P[a], y = F.P[a + 1], z = F.P[a + 2];
    F.quita(i); // y lo que tuviera encima, se cae
    const k = this.nuevos.indexOf(i);
    if (k >= 0) this.nuevos.splice(k, 1);
    this.kit.moviles.sale(i);
    this.kit.esconde(i);
    this.rotos.set(i, r);
    const camara = this.engine.camera;
    if (quieto || !this.cascos || (!this.ensayo && (this.cascos.n >= this.maxRotas || camara.getWorldPosition(_q).distanceToSquared(_p.set(x, y, z)) > this.lejos ** 2))) this._yaCaido(r, x, y, z, i);
    else this.cascos.suelta(r, { v, bala, onda });
    if (!quieto) this._avisa('suelto:rompe', { objeto: i, id: p.id, son: f.son, position: new THREE.Vector3(x, y, z), masa, escala: p.scale || 1, dir: bala?.dir ?? null });
    return true;
  }

  _yaCaido(r, x, y, z, i) {
    const h = this.colision.rayoMapa(_o.set(x, y + 0.05, z), ABAJO, 30) ?? this.colision.rayoMapa(_o, ABAJO, 30, true);
    _p.set(x, h ? h.point.y : y, z);
    _q.copy(h ? h.normal : ABAJO).multiplyScalar(h ? 1 : -1);
    this.kit.trozos.enReposo(r, _p, _q.clone(), i * 2.4, y - _p.y > 1 ? 2 : i % 2, this.colision);
  }

  // ---------------------------------------------------------------------------------------------- avisos de la física
  _despierta(i) {
    if (!this.kit) return;
    const f = this.fichas[i];
    this.nuevos.push(i);
    if (this.dentro) this.recien.add(i);
    this.kit.moviles.entra(i, this.lugares[i].id, this.fisica, f.son === 'tiesto' ? this.kit.tinte(i, _c) : null);
  }

  _duerme(i) {
    if (!this.kit) return;
    const k = this.nuevos.indexOf(i);
    if (k >= 0) this.nuevos.splice(k, 1); // se ha dormido sin llegar a irse
    this.kit.moviles.sale(i);
    this.fisica.matriz(i, _a, 0);
    this.kit.coloca(i, _m.fromArray(_a));
  }

  /** Los choques del último paso: suenan, y parten lo frágil que ha caído con ganas. */
  _golpes() {
    const F = this.fisica, g = F.golpes;
    for (let k = 0; k < F.ng; k++) {
      const o = k * 5, i = g[o], vel = g[o + 4], f = this.fichas[i];
      if (f.que === 'rompe' && vel >= f.vel) this._encola({ i, d: 0 });
      this._suena(i, f.son, _p.set(g[o + 1], g[o + 2], g[o + 3]), vel, 1 / F.im[i]);
    }
  }

  _suena(clave, son, position, vel, masa) {
    if (vel < 0.45) return; // no se oye (audio/sueltos.js)
    this._avisa('suelto:golpe', { clave, son, position, vel, masa, surface: this.colision.surfaceBelow(position, 0.5) ?? 'concrete' }); // en tierra suena a tierra
  }

  /** Lo que ha empezado a moverse a mitad de fotograma se dibuja ya en este. */
  _alDia() { if (!this.dentro) this.kit.moviles.update(); }

  // ---------------------------------------------------------------------------------------------- cada fotograma
  /** Antes de kit.update. Con todo quieto, sale en la primera línea. */
  update(dt) {
    const F = this.fisica;
    F.reloj += dt;
    if (!this.nuevos.length && !F.nd && !F.nq && !this.cola.length && !this.cascos?.n) return;
    // los que despertaron en el fotograma de antes ya se han dibujado una vez en su sitio nuevo: ahora se van del viejo
    for (const i of this.nuevos) if (F.E[i] === 1) this.kit.esconde(i);
    this.nuevos.length = 0;
    this.recien.clear();
    this.dentro = true;
    for (let n = 0; n < POR_FOTOGRAMA && this.cola.length; n++) { const x = this.cola.shift(); this.rompe(x.i, x); }
    if (F.update(dt)) {
      for (let k = 0; k < F.nd; k++) {
        const i = F.lista[k];
        if (this.recien.has(i)) continue; // acaba de despertar: este fotograma, quieto encima del que aún está en su sitio
        this.kit.moviles.pon(i, F);
        this._rueda(i);
      }
    }
    this.cascos?.update(dt);
    this.dentro = false;
  }

  /** Lo que rueda o se arrastra por el suelo suena mientras lo hace. */
  _rueda(i) {
    const F = this.fisica, a = i * 3;
    if (!F.toca[i]) return;
    const v = Math.hypot(F.V[a], F.V[a + 1], F.V[a + 2]);
    if (v < 0.3) return;
    const w = Math.hypot(F.W[a], F.W[a + 1], F.W[a + 2]);
    this._avisa('suelto:rueda', { clave: i, son: this.fichas[i].son, position: _p.set(F.P[a], F.P[a + 1], F.P[a + 2]), vel: v, arrastra: !F.ru[i] || w * F._rueda(i) < v * 0.5, masa: 1 / F.im[i] });
  }

  // ---------------------------------------------------------------------------------------------- principio y fin
  /** Todo a su sitio y nada roto. */
  recoge() {
    if (!this.kit) return;
    const F = this.fisica;
    const fuera = [];
    for (let i = 0; i < F.n; i++) if (F.E[i] !== 0) fuera.push(i);
    this.cola.length = this.nuevos.length = 0;
    this.recien.clear();
    this.tiros.fill(0);
    if (!fuera.length) return;
    this.cascos?.recoge();
    this.kit.trozos?.recoge();
    this.rotos.clear();
    F.vuelve();
    this.kit.moviles.recoge();
    for (const i of fuera) this.kit.coloca(i);
  }

  /** Lo que ya no está como al principio: { rotos: [número…], movidos: [[número, x, y, z, qx, qy, qz, qw]…] } (centro de masas). */
  estado() {
    const F = this.fisica, movidos = [];
    for (let q = 0; q < F.nm; q++) { const i = F.mov[q]; if (F.E[i] === 1 || F.E[i] === 2) movidos.push([i, ...F.P.slice(i * 3, i * 3 + 3), ...F.Q.slice(i * 4, i * 4 + 4)].map((v, k) => (k ? +v.toFixed(4) : v))); }
    return { rotos: [...this.rotos.keys()], movidos };
  }

  /** Pone lo que contó `estado()`. */
  ponEstado({ rotos = [], movidos = [] }) {
    this.recoge();
    for (const i of rotos) this.rompe(i, { quieto: true });
    for (const [i, ...s] of movidos) this.fisica.pon(i, s);
  }

  dispose() {
    for (const f of this._bajas) f();
    this._bajas.length = 0;
    this.activo = false;
    if (this.colision.objetos === this) this.colision.objetos = null;
    this.fisica.alDespertar = this.fisica.alDormir = this.fisica.alGolpear = null;
    this.kit = null;
  }
}
