// Marca de los compañeros en pantalla: una punta con el azul del equipo sobre la cabeza y su nombre. Solo en modos por equipos y solo
// sobre los que se ven de verdad: el rayo sale de la cámara y lo paran las paredes, los toldos y la planta cerrada. A los enemigos, nunca.
//   const m = new TeamMarks({ engine, player, match, weapons, world }); m.update(dt, activa); m.bajoLaMira(origen, dir); m.dispose();
// Coste: los rótulos se dibujan una vez y en cada imagen solo se copian en un lienzo. Con un elemento por marca, mover aunque sea uno le
// cuesta al navegador 0,2 ms por imagen (vuelve a repasar la página); el lienzo, nada medible. Se comprueba la vista de un soldado por imagen.
import * as THREE from 'three/webgpu';
import { el, TEAM_UI } from '../dom.js';
import { RayTests } from '../../combat/Combat.js';
import { Follaje } from './Follaje.js';

const LEJOS = 140; // m: más allá no se marca a nadie
const GRACIA = 0.3; // s que aguanta la marca desde la última vez que se le vio: al pasar tras un poste no parpadea
const ALTO = 25; // px de la marca entera, con el nombre
const SEPARA = 6; // px entre la cabeza y la punta
const _p = new THREE.Vector3();
const _vp = new THREE.Matrix4();
const _s = { x: 0, y: 0, w: 0 };

const suave = (a, b, x) => { const t = Math.min(1, Math.max(0, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const mezcla = (a, b, k) => a + (b - a) * k;

export class TeamMarks {
  constructor({ engine, player, match, weapons = null, world = null }) {
    this.engine = engine;
    this.player = player;
    this.match = match;
    this.weapons = weapons;
    this.follaje = new Follaje(match?.mode?.teams ? world : null);
    this.telas = world?.telas || null; // toldos, lonas y carteles: las balas los atraviesan y la vista no
    this.el = el('canvas.h-mates', { style: 'display:none' });
    this._ctx = this.el.getContext('2d');
    this._color = (TEAM_UI[player.team] || TEAM_UI.A).color;
    this._top = this._encoge = 0; // franja de la pantalla que ocupa el lienzo
    this._puesto = false; // hay algo dibujado
    this.marcas = []; // una por compañero
    this.rivales = []; // { e, t, visto, tapa, y su hueco en la pantalla }: para no taparlos con una marca ni que parezca suya
    this.mirado = null; // la marca que está bajo la mira
    this.hueco = 0; // px del centro al final de la cruceta (lo pone el HUD)
    this._mirando = -1;
    this._cuantos = 0;
    this._t = 0;
    this._activa = false;
    this._offs = [engine.bus.on('engine:resize', (t) => this._mide(t.width, t.height))];
    this._mide(window.innerWidth, window.innerHeight);
    document.fonts?.ready?.then(() => this._rotula());
  }

  /** Tamaño de la ventana y de la letra: al empezar y cuando cambia la ventana. */
  _mide(W, H) {
    const f = window.devicePixelRatio || 1;
    if (W === this._W && H === this._H && f === this._ppp) return;
    this._W = W;
    this._H = H;
    this._ppp = f;
    this._letra = Math.min(17, Math.max(12.5, H * 0.0125));
    this.el.width = Math.round(W * f);
    this.el.height = 0;
    this.el.style.width = `${this.el.width / f}px`;
    this._rotula();
  }

  /** Los rótulos ya dibujados, aparte: la punta y el nombre de cada uno. */
  _rotula() {
    const f = this._ppp, letra = this._letra;
    const lienzo = (w, h) => {
      const c = document.createElement('canvas');
      c.width = Math.ceil(w * f);
      c.height = Math.ceil(h * f);
      const x = c.getContext('2d');
      x.scale(f, f);
      return x;
    };
    const p = lienzo(12, 11), casita = (x, y, w, h, color) => {
      p.fillStyle = color;
      p.beginPath();
      p.moveTo(x, y); p.lineTo(x + w, y); p.lineTo(x + w, y + h * 0.48); p.lineTo(x + w / 2, y + h); p.lineTo(x, y + h * 0.48);
      p.fill();
    };
    casita(0, 0, 12, 11, 'rgba(7,11,20,.8)');
    casita(1.5, 1.5, 9, 7.5, this._color);
    this._punta = p.canvas;
    const pon = (x) => { x.font = `600 ${letra}px 'Barlow Condensed', 'Arial Narrow', sans-serif`; x.letterSpacing = `${(letra * 0.06).toFixed(2)}px`; };
    pon(p);
    for (const m of this.marcas) {
      const w = p.measureText(m.nombre).width, x = lienzo(w + 10, letra + 8), y = 4 + letra * 0.9;
      pon(x);
      x.lineJoin = 'round';
      x.lineWidth = 2;
      x.strokeStyle = 'rgba(11,30,86,.9)';
      x.shadowColor = 'rgba(5,10,28,.9)';
      x.shadowBlur = 3 * f;
      x.strokeText(m.nombre, 5, y);
      x.shadowColor = 'transparent';
      x.fillStyle = '#e3ecff';
      x.fillText(m.nombre, 5, y);
      m.rotulo = x.canvas;
      m.w = w + 6;
      m.oP = -1; // que se vuelva a dibujar
    }
  }

  /** Una marca por compañero. Los participantes no cambian durante la partida, pero se mira por si entra alguno. */
  _reparte() {
    const lista = this.match.participants;
    this._cuantos = lista.length;
    for (const e of lista) {
      if (e === this.player) continue;
      if (e.team !== this.player.team) {
        if (!this.rivales.some((r) => r.e === e)) this.rivales.push({ e, t: -1, visto: false, tapa: false, x: 0, medio: 0, y0: 0, y1: 0, z: 0 });
        continue;
      }
      if (this.marcas.some((m) => m.e === e)) continue;
      this.marcas.push({
        e, nombre: String(e.name || 'Soldado').slice(0, 16).toUpperCase(), rotulo: null, w: 60,
        off: new THREE.Vector3(), nueva: true, // de los pies a la cabeza, sin el vaivén de la carrera
        x: 0, y: 0, z: 0, d: 0, dentro: false, // sitio en la pantalla (px), fondo y distancia (m) y si cae dentro de ella
        turno: -1, hasta: -1, // última vez que se comprobó y hasta cuándo se da por visto
        aP: 0, aN: 0, sube: 0, // opacidad de la punta y del nombre, y px que se aparta de la mira
        vaP: 0, vaN: 0, vaS: 0, // adonde van las tres
        oP: 0, oN: 0, px: 0, py: 0, // lo que hay dibujado: opacidades y sitio (en píxeles de la pantalla)
      });
    }
    this._rotula();
  }

  /** Punto de la pantalla (px) de uno del mundo, `sobre` metros por encima, en _s. false si queda detrás. */
  _pantalla(p, sobre) {
    const m = _vp.elements, x = p.x, y = p.y + sobre, z = p.z;
    const w = m[3] * x + m[7] * y + m[11] * z + m[15];
    if (w < 0.2) return false;
    _s.x = ((m[0] * x + m[4] * y + m[8] * z + m[12]) / w + 1) * 0.5 * this._W;
    _s.y = (1 - (m[1] * x + m[5] * y + m[9] * z + m[13]) / w) * 0.5 * this._H;
    _s.w = w;
    return true;
  }

  /** ¿Se le ve desde la cámara? La cabeza o, si no, el pecho. */
  _seVe(e) {
    return this._libre(e.eyePosition, e) || this._libre(_p.copy(e.boundsCenter).setY(e.boundsCenter.y + 0.25), e);
  }

  _libre(p, e) {
    const ojo = this.engine.camera.position;
    return !this._detras(p, e) && this.engine.collision.lineOfSight(ojo, p) && !this._velado(ojo, p);
  }

  /** ¿Hay otro soldado delante de ese punto de `e`? Si no se mirara, la marca de uno saldría sobre la cabeza del que lo tapa. */
  _detras(p, e) {
    const o = this.engine.camera.position, dx = p.x - o.x, dz = p.z - o.z, h2 = dx * dx + dz * dz + 1e-6;
    for (const q of this.match.participants) {
      if (q === e || q === this.player || !q.alive) continue;
      // por donde le cruza, de los pies a la cabeza: al apuntar va echado hacia delante
      const c = q.visualPos || q.position, a = q.eyePosition, t = ((a.x - o.x) * dx + (a.z - o.z) * dz) / h2, y = o.y + (p.y - o.y) * t;
      if (t <= 0 || t >= 0.98 || y < c.y || y > a.y + 0.18) continue;
      const k = Math.min(1, (y - c.y) / (a.y - c.y));
      if ((o.x + dx * t - mezcla(c.x, a.x, k)) ** 2 + (o.z + dz * t - mezcla(c.z, a.z, k)) ** 2 < (y > a.y - 0.25 ? 0.034 : 0.06)) return true;
    }
    return false;
  }

  /** ¿Hay entre medias algo que para la vista y no las balas? */
  _velado(a, b) {
    return !!(this.telas && !this.telas.lineOfSight(a, b)) || this.follaje.tapa(a, b);
  }

  /** ¿Cae la marca sobre ese enemigo? Si él está más cerca, tampoco vale justo encima: parecería la suya. */
  _pisa(r, m) {
    return Math.abs(m.x - r.x) < r.medio + m.w / 2 && m.y > r.y0 - (r.z < m.z ? 40 : 0) && m.y - ALTO < r.y1;
  }

  /** Compañero al que toca un rayo → { m, t } (su marca y a qué distancia) o null. De lo que haya delante solo mira lo que dejaría pasar la bala: las
   *  paredes las comprueba quien llama. Vale también con las marcas quitadas. */
  bajoLaMira(origen, dir) {
    if (!this.match?.mode?.teams) return null;
    if (this.match.participants.length !== this._cuantos) this._reparte();
    let m = null, t = LEJOS;
    for (const q of this.marcas) {
      if (!q.e.alive) continue;
      _p.subVectors(q.e.boundsCenter, origen);
      const k = _p.dot(dir);
      if (k < 0 || _p.lengthSq() - k * k > 2.6) continue;
      const margen = 0.03 + k * 0.0035; // de lejos cuesta clavarla
      for (const h of q.e.getHitboxes()) {
        const u = h.type === 'sphere' ? RayTests.raySphere(origen, dir, h.center, h.radius + margen) : RayTests.rayCapsule(origen, dir, h.a, h.b, h.radius + margen);
        if (u >= 0 && u < t) { t = u; m = q; }
      }
    }
    if (!m || this._velado(origen, _p.copy(dir).multiplyScalar(t).add(origen))) return null;
    return { m, t };
  }

  /** Marca del que está bajo la mira, o null. Aguanta un momento: la mira se cuela entre las piernas y los brazos. */
  mira(m) {
    if (!m || !this._activa) return;
    this.mirado = m;
    this._mirando = this._t + 0.25;
    m.hasta = this._t + GRACIA; // si la mira le llega, se le ve
  }

  /** activa: hay que enseñarlas (por equipos, vivo, sin acabar y con el ajuste puesto). */
  update(dt, activa) {
    if (!activa) { if (this._activa) this._apaga(); return; }
    this._activa = true;
    if (this.engine.paused) return;
    if (this.match.participants.length !== this._cuantos) this._reparte();
    if (!this.marcas.length) return;
    const t = (this._t += dt), cam = this.engine.camera, ws = this.weapons?.state;
    if (t > this._mirando) this.mirado = null;
    cam.updateMatrixWorld();
    _vp.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse);
    const cx = this._W / 2, cy = this._H / 2;
    const tubo = ws?.scoped ? Math.min(this._W, this._H) * 0.42 : Infinity; // por la mira telescópica solo se ve su círculo

    // ---- dónde está cada uno y a quién le toca comprobación
    let toca = null;
    for (const m of this.marcas) {
      const e = m.e;
      m.dentro = false;
      if (!e.alive) { m.hasta = -1; m.nueva = true; continue; }
      const pies = e.visualPos || e.position;
      _p.subVectors(e.eyePosition, pies);
      if (m.nueva) { m.nueva = false; m.hasta = m.turno = -1; m.off.copy(_p); }
      _p.copy(m.off.lerp(_p, 1 - Math.exp(-9 * dt))).add(pies);
      m.d = _p.distanceTo(cam.position);
      if (m.d > LEJOS || !this._pantalla(_p, 0.24)) continue;
      m.x = _s.x;
      m.y = _s.y - SEPARA;
      m.z = _s.w;
      if (m.x < 0 || m.x > this._W || m.y < ALTO || m.y > this._H || Math.hypot(m.x - cx, m.y - cy) > tubo) continue;
      m.dentro = true;
      if (!toca || m.turno < toca.turno) toca = m;
    }
    // ---- enemigos que caen justo detrás de una marca o debajo de ella: si se les ve, la marca se quita (si no, no se hace nada: los delataría)
    let rival = null;
    for (const r of this.rivales) {
      r.tapa = false;
      if (!r.e.alive || !this._pantalla(r.e.position, 0)) continue;
      r.y1 = _s.y;
      r.z = _s.w;
      r.medio = (0.4 * cam.projectionMatrix.elements[5] * cy) / _s.w;
      if (!this._pantalla(r.e.eyePosition, 0.25)) continue;
      r.x = _s.x;
      r.y0 = _s.y;
      r.tapa = this.marcas.some((m) => m.dentro && m.hasta >= t && this._pisa(r, m));
      if (r.tapa && t - r.t > 0.15 && (!rival || r.t < rival.t)) rival = r;
    }
    if (rival) { rival.t = t; rival.visto = this._seVe(rival.e); }
    else if (toca) { toca.turno = t; if (this._seVe(toca.e)) toca.hasta = t + GRACIA; }

    // ---- cuánto se ve cada marca
    const ads = ws?.ads || 0, libre = Math.max(20, ads < 0.5 ? this.hueco + 7 : 0); // px alrededor del centro que no se tapan
    for (const m of this.marcas) {
      m.vaP = m.vaN = m.vaS = 0;
      if (!m.dentro || m.hasta < t) continue;
      if (m === this.mirado) {
        m.vaP = m.vaN = 1;
        if (Math.abs(m.x - cx) < m.w / 2 + libre) m.vaS = Math.max(0, m.y - (cy - libre));
      } else {
        // cerca del centro se aparta: del centro de la pantalla al borde de la marca
        const k = Math.hypot(Math.max(0, Math.abs(m.x - cx) - m.w / 2), Math.max(0, m.y - ALTO - cy, cy - m.y));
        m.vaP = mezcla(1, 0.6, suave(12, 70, m.d)) * mezcla(1, 0.35, ads) * mezcla(0.45, 1, suave(libre * 0.4, libre, k));
        m.vaN = mezcla(0.95, 0, suave(14, 58, m.d)) * mezcla(1, 0.12, ads) * mezcla(0.08, 1, suave(libre * 0.6, libre + 30, k));
      }
      for (const r of this.rivales) if (r.tapa && r.visto && this._pisa(r, m)) { m.vaP *= r.z < m.z ? 0 : 0.25; m.vaN = 0; }
    }
    const ritmo = 1 - Math.exp(-15 * dt);
    for (const m of this.marcas) {
      let aP = m.vaP, aN = m.vaN;
      if (aP && m !== this.mirado) {
        for (const q of this.marcas) { // montadas una en otra: se queda la del más cercano, y de los nombres también
          if (q === m || !q.vaP || (q.d >= m.d && q !== this.mirado)) continue;
          const dx = Math.abs(q.x - m.x), dy = Math.abs(q.y - q.sube - m.y);
          if (dx < 10 && dy < 9) aP = aN = 0;
          else if (q.vaN > 0.03 && dx < (q.w + m.w) / 2 && dy < 13) aN = 0;
        }
      }
      m.aP += (aP - m.aP) * ritmo;
      m.aN += (aN - m.aN) * ritmo;
      m.sube += (m.vaS - m.sube) * ritmo;
    }
    this._dibuja();
  }

  /** Copia los rótulos en el lienzo, si algo ha cambiado. En píxeles enteros: letra nítida. */
  _dibuja() {
    const f = this._ppp;
    let cambia = false, arriba = Infinity, abajo = -Infinity;
    for (const m of this.marcas) {
      const oP = Math.round(m.aP * 50) / 50, oN = Math.round(m.aN * 50) / 50, px = Math.round(m.x * f), py = Math.round((m.y - m.sube) * f);
      if (oP !== m.oP || oN !== m.oN || ((oP || oN) && (px !== m.px || py !== m.py))) { cambia = true; m.oP = oP; m.oN = oN; m.px = px; m.py = py; }
      if (oP || oN) { arriba = Math.min(arriba, py); abajo = Math.max(abajo, py); }
    }
    if (!cambia) return;
    if (abajo < arriba) { this._quita(); return; }
    this._franja(arriba - Math.ceil((ALTO + 8) * f), abajo + 1);
    const c = this.el, x = this._ctx, p = this._punta;
    x.clearRect(0, 0, c.width, c.height);
    for (const m of this.marcas) {
      const y = m.py - this._top;
      if (m.oN) { x.globalAlpha = m.oN; x.drawImage(m.rotulo, m.px - (m.rotulo.width >> 1), y - Math.round(9 * f) - m.rotulo.height); }
      if (m.oP) { x.globalAlpha = m.oP; x.drawImage(p, m.px - (p.width >> 1), y - p.height); }
    }
    if (!this._puesto) { this._puesto = true; c.style.display = ''; }
  }

  /** El lienzo ocupa solo la franja de pantalla con marcas (un cuarto, media o entera): mezclar una capa entera se nota en gráficas modestas. */
  _franja(a, b) {
    const H = Math.round(this._H * this._ppp), c = this.el, h = b - a;
    const alto = h < H * 0.17 ? Math.ceil(H / 4) : h < H * 0.36 ? Math.ceil(H / 2) : H;
    if (alto >= c.height) this._encoge = this._t + 2;
    if (Math.max(0, a) >= this._top && Math.min(H, b) <= this._top + c.height && this._t < this._encoge) return;
    this._encoge = this._t + 2;
    this._top = Math.min(H - alto, Math.max(0, Math.round((a + b - alto) / 2)));
    if (c.height !== alto) { c.height = alto; c.style.height = `${alto / this._ppp}px`; }
    c.style.top = `${this._top / this._ppp}px`;
  }

  _quita() {
    if (!this._puesto) return;
    this._puesto = false;
    this.el.style.display = 'none';
  }

  _apaga() {
    this._activa = false;
    this.mirado = null;
    for (const m of this.marcas) {
      m.aP = m.aN = m.sube = m.oP = m.oN = 0;
      m.dentro = false;
      m.nueva = true;
    }
    this._quita();
  }

  dispose() {
    for (const off of this._offs) off();
    this._offs = [];
    this.marcas = [];
    this.rivales = [];
    this.mirado = null;
    this.el.remove();
    this.el.width = this.el.height = 0; // suelta la memoria del lienzo
  }
}
