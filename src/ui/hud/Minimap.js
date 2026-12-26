// Minimapa táctico (canvas 2D): gira con la vista del jugador. Usa world.minimap.image si existe; si no,
// genera una planta del barrio a partir de la geometría del mundo (tejados = edificios), una sola vez.
import * as THREE from 'three/webgpu';
import { el } from '../dom.js';
import { CARGA } from '../../core/Carga.js';
import { descarga } from '../../core/descarga.js';

const _cache = new Map(); // world.id → { canvas, bounds }
const _v = new THREE.Vector3();
const _a = new THREE.Vector3();
const _b = new THREE.Vector3();
const _c = new THREE.Vector3();

/** Planta del mapa generada desde la geometría (cacheada por world.id). */
export function buildFootprint(world) {
  const key = world?.id || 'world';
  if (_cache.has(key)) return _cache.get(key);
  const bounds = (world?.minimap?.bounds || world?.bounds || new THREE.Box3(new THREE.Vector3(-60, 0, -60), new THREE.Vector3(60, 20, 60))).clone();
  const W = Math.round((bounds.max.x - bounds.min.x) * 3);
  const H = Math.round((bounds.max.z - bounds.min.z) * 3);
  const cv = document.createElement('canvas');
  cv.width = Math.min(1024, Math.max(64, W));
  cv.height = Math.min(1024, Math.max(64, H));
  const sx = cv.width / (bounds.max.x - bounds.min.x);
  const sz = cv.height / (bounds.max.z - bounds.min.z);
  const ctx = cv.getContext('2d');
  ctx.fillStyle = '#26292b';
  ctx.fillRect(0, 0, cv.width, cv.height);
  const ground = bounds.min.y + 2;
  const buckets = [[], [], [], []]; // aceras/obstáculos, bajos, edificios, altos
  const t0 = performance.now();
  if (world?.root) {
    world.root.updateMatrixWorld(true);
    world.root.traverse((o) => {
      if (!o.isMesh || o.isInstancedMesh || !o.visible || !o.geometry?.attributes?.position) return;
      const pos = o.geometry.attributes.position;
      const idx = o.geometry.index;
      const n = idx ? idx.count : pos.count;
      if (n > 600000) return;
      const m = o.matrixWorld;
      // espejo (determinante negativo) invierte el orden de los vértices
      const flip = m.determinant() < 0 ? -1 : 1;
      const twoSided = o.material?.side === THREE.DoubleSide;
      for (let i = 0; i < n; i += 3) {
        const i0 = idx ? idx.getX(i) : i, i1 = idx ? idx.getX(i + 1) : i + 1, i2 = idx ? idx.getX(i + 2) : i + 2;
        _a.fromBufferAttribute(pos, i0).applyMatrix4(m);
        _b.fromBufferAttribute(pos, i1).applyMatrix4(m);
        _c.fromBufferAttribute(pos, i2).applyMatrix4(m);
        // normal geométrica: solo caras que miran hacia arriba (tejados, suelos de terraza, tapas)
        const ux = _b.x - _a.x, uy = _b.y - _a.y, uz = _b.z - _a.z;
        const vx = _c.x - _a.x, vy = _c.y - _a.y, vz = _c.z - _a.z;
        const nx = uy * vz - uz * vy, ny = (uz * vx - ux * vz) * flip, nz = ux * vy - uy * vx;
        const len = Math.hypot(nx, ny, nz);
        if (len < 0.02) continue; // área diminuta
        if ((twoSided ? Math.abs(ny) : ny) / len < 0.5) continue;
        const h = (_a.y + _b.y + _c.y) / 3 - ground;
        let k = -1;
        if (h > 6) k = 3;
        else if (h > 2.6) k = 2;
        else if (h > 0.9) k = 1;
        else if (h > 0.12) k = 0;
        if (k < 0) continue;
        buckets[k].push(
          (_a.x - bounds.min.x) * sx, (_a.z - bounds.min.z) * sz,
          (_b.x - bounds.min.x) * sx, (_b.z - bounds.min.z) * sz,
          (_c.x - bounds.min.x) * sx, (_c.z - bounds.min.z) * sz,
        );
      }
    });
  }
  const colors = ['#34383a', '#4a4e4f', '#7b7d78', '#9a9b94'];
  ctx.lineJoin = 'round';
  for (let k = 0; k < 4; k++) {
    const b = buckets[k];
    if (!b.length) continue;
    ctx.fillStyle = colors[k];
    ctx.strokeStyle = colors[k];
    ctx.lineWidth = 0.6;
    if (k >= 2) {
      ctx.shadowColor = 'rgba(0,0,0,0.55)';
      ctx.shadowBlur = 5;
      ctx.shadowOffsetX = 1.5;
      ctx.shadowOffsetY = 1.5;
    } else {
      ctx.shadowColor = 'transparent';
      ctx.shadowBlur = 0;
    }
    ctx.beginPath();
    for (let i = 0; i < b.length; i += 6) {
      // mismo sentido de giro para todos los triángulos → la regla nonzero los une sin agujeros
      const area = (b[i + 2] - b[i]) * (b[i + 5] - b[i + 1]) - (b[i + 4] - b[i]) * (b[i + 3] - b[i + 1]);
      ctx.moveTo(b[i], b[i + 1]);
      if (area >= 0) {
        ctx.lineTo(b[i + 2], b[i + 3]);
        ctx.lineTo(b[i + 4], b[i + 5]);
      } else {
        ctx.lineTo(b[i + 4], b[i + 5]);
        ctx.lineTo(b[i + 2], b[i + 3]);
      }
      ctx.closePath();
    }
    ctx.fill();
    ctx.stroke();
  }
  ctx.shadowColor = 'transparent';
  const res = { canvas: cv, bounds, ms: performance.now() - t0 };
  _cache.set(key, res);
  return res;
}

export class Minimap {
  constructor({ engine, world, player, match, bus }) {
    this.engine = engine;
    this.world = world;
    this.player = player;
    this.match = match;
    this.bus = bus;
    this.range = 46; // metros visibles de borde a borde / 2
    this.el = el('div.h-mini');
    this.canvas = el('canvas');
    this.el.append(this.canvas, el('div.mm-frame'), el('div.mm-n', { text: 'N' }));
    this.radarTag = el('div.mm-radar', { text: 'CHIVATO' });
    this.el.append(this.radarTag);
    this.loc = el('div.mm-loc', { text: world?.name || 'Calle del Sol' });
    this.el.append(this.loc);
    this.nTag = this.el.querySelector('.mm-n');
    this.ctx = this.canvas.getContext('2d');
    this.map = null;
    this.bounds = null;
    this.pings = []; // { entity, x, z, t }
    this._acc = 0;
    this._fwd = new THREE.Vector3();
    this._sized = 0;
    // el tamaño lo avisa el navegador: preguntarlo en cada dibujo le obliga a recolocar la página en mitad del fotograma
    this._ancho = 0;
    if (typeof ResizeObserver === 'function') new ResizeObserver(() => { this._ancho = 0; }).observe(this.el);
    this._loadMap();
  }

  _loadMap() {
    const mm = this.world?.minimap;
    const fallback = () => {
      // generar en el siguiente hueco libre para no bloquear el arranque
      const run = () => {
        try {
          const r = buildFootprint(this.world);
          this.map = r.canvas;
          this.bounds = r.bounds;
        } catch (e) {
          console.warn('[hud] minimapa: no se pudo generar la planta', e);
        }
      };
      if (typeof requestIdleCallback === 'function') requestIdleCallback(run, { timeout: 1500 });
      else setTimeout(run, 200);
    };
    if (mm?.image && typeof mm.image === 'string') {
      const img = new Image();
      img.onload = () => {
        URL.revokeObjectURL(img.src);
        this.map = img;
        this.bounds = mm.bounds;
      };
      img.onerror = fallback;
      descarga(mm.image, 'blob').then((b) => { img.src = URL.createObjectURL(b); }, fallback);
    } else if (mm?.image && (mm.image instanceof HTMLCanvasElement || mm.image instanceof HTMLImageElement)) {
      this.map = mm.image;
      this.bounds = mm.bounds;
    } else {
      fallback();
    }
  }

  ping(entity, position) {
    if (!position) return;
    let p = this.pings.find((q) => q.entity === entity);
    if (!p) {
      if (this.pings.length > 24) this.pings.shift();
      p = { entity, x: 0, z: 0, t: 0 };
      this.pings.push(p);
    }
    p.x = position.x;
    p.z = position.z;
    p.t = 2.4;
  }

  _size() {
    if (!this._ancho) {
      this._ancho = this.el.clientWidth;
      this._medioN = this.nTag.offsetWidth / 2;
    }
    const dpr = Math.min(2, window.devicePixelRatio || 1);
    const w = Math.round(this._ancho * dpr) || 416;
    if (w !== this._sized) {
      this._cono = null;
      this.canvas.width = w;
      this.canvas.height = w;
      this._sized = w;
    }
    return w;
  }

  update(dt) {
    for (let i = this.pings.length - 1; i >= 0; i--) {
      this.pings[i].t -= dt;
      if (this.pings[i].t <= 0) this.pings.splice(i, 1);
    }
    this._acc += dt;
    if (this._acc < 1 / CARGA.minimapa) return;
    this._acc = 0;
    const W = this._size();
    const ctx = this.ctx;
    const p = this.player;
    const cam = this.engine.camera;
    cam.getWorldDirection(this._fwd);
    const ang = -Math.PI / 2 - Math.atan2(this._fwd.z, this._fwd.x);
    const ppm = W / 2 / this.range; // píxeles por metro
    const px = p.position.x, pz = p.position.z;

    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, W, W);
    ctx.fillStyle = 'rgba(16,18,20,0.78)';
    ctx.fillRect(0, 0, W, W);

    ctx.save();
    ctx.translate(W / 2, W / 2);
    ctx.rotate(ang);
    ctx.scale(ppm, ppm);
    ctx.translate(-px, -pz);
    if (this.map && this.bounds) {
      const b = this.bounds;
      ctx.globalAlpha = 0.92;
      ctx.drawImage(this.map, b.min.x, b.min.z, b.max.x - b.min.x, b.max.z - b.min.z);
      ctx.globalAlpha = 1;
    }
    // rejilla fina
    ctx.strokeStyle = 'rgba(255,255,255,0.05)';
    ctx.lineWidth = 1 / ppm;
    ctx.beginPath();
    const g0x = Math.floor((px - this.range * 1.5) / 10) * 10, g1x = px + this.range * 1.5;
    const g0z = Math.floor((pz - this.range * 1.5) / 10) * 10, g1z = pz + this.range * 1.5;
    for (let x = g0x; x < g1x; x += 10) { ctx.moveTo(x, g0z); ctx.lineTo(x, g1z); }
    for (let z = g0z; z < g1z; z += 10) { ctx.moveTo(g0x, z); ctx.lineTo(g1x, z); }
    ctx.stroke();

    // entidades
    const m = this.match;
    const teams = !!m?.mode?.teams;
    const radar = !!(m?.radarActive && (teams ? m.radarActive(p.team) : m.radarActive(p)));
    this.radarTag.classList.toggle('on', radar);
    const r = 4.2 / ppm * (W / 416) * 2;
    const list = m?.participants || [];
    for (const e of list) {
      if (e === p || !e.alive || !e.position) continue;
      const ally = teams && e.team === p.team;
      if (ally) {
        ctx.fillStyle = '#5b8cff';
        ctx.beginPath();
        ctx.arc(e.position.x, e.position.z, r, 0, Math.PI * 2);
        ctx.fill();
      } else if (radar) {
        ctx.fillStyle = '#ff4a3a';
        ctx.beginPath();
        ctx.arc(e.position.x, e.position.z, r, 0, Math.PI * 2);
        ctx.fill();
      }
    }
    // disparos enemigos (se desvanecen)
    for (const q of this.pings) {
      const a = Math.min(1, q.t / 1.2);
      ctx.fillStyle = `rgba(255,74,58,${a.toFixed(3)})`;
      ctx.beginPath();
      ctx.arc(q.x, q.z, r * 1.05, 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = `rgba(255,74,58,${(a * 0.5).toFixed(3)})`;
      ctx.lineWidth = 1.2 / ppm * 2;
      ctx.beginPath();
      ctx.arc(q.x, q.z, r * (1.6 + (2.4 - q.t) * 1.2), 0, Math.PI * 2);
      ctx.stroke();
    }
    ctx.restore();

    // barrido de radar
    if (radar) {
      const t = performance.now() / 1000;
      const sw = (t * 2.2) % (Math.PI * 2);
      const gr = ctx.createConicGradient ? ctx.createConicGradient(sw, W / 2, W / 2) : null;
      if (gr) {
        gr.addColorStop(0, 'rgba(255,90,70,0.22)');
        gr.addColorStop(0.12, 'rgba(255,90,70,0)');
        gr.addColorStop(1, 'rgba(255,90,70,0)');
        ctx.fillStyle = gr;
        ctx.fillRect(0, 0, W, W);
      }
    }
    // cono de visión + jugador
    const cx = W / 2, cy = W / 2;
    const fovH = Math.atan(Math.tan((cam.fov * Math.PI) / 360) * cam.aspect);
    if (!this._cono) {
      this._cono = ctx.createRadialGradient(cx, cy, 0, cx, cy, W * 0.42);
      this._cono.addColorStop(0, 'rgba(236,231,220,0.16)');
      this._cono.addColorStop(1, 'rgba(236,231,220,0)');
    }
    ctx.fillStyle = this._cono;
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.arc(cx, cy, W * 0.42, -Math.PI / 2 - fovH, -Math.PI / 2 + fovH);
    ctx.closePath();
    ctx.fill();
    const s = W / 416;
    ctx.fillStyle = '#f6f2e8';
    ctx.strokeStyle = 'rgba(0,0,0,0.6)';
    ctx.lineWidth = 2 * s;
    ctx.beginPath();
    ctx.moveTo(cx, cy - 13 * s);
    ctx.lineTo(cx + 9 * s, cy + 9 * s);
    ctx.lineTo(cx, cy + 4 * s);
    ctx.lineTo(cx - 9 * s, cy + 9 * s);
    ctx.closePath();
    ctx.stroke();
    ctx.fill();

    // marca del norte en el borde (el mapa gira)
    const nAng = ang - Math.PI / 2 + ((this.world?.look?.norte || 0) * Math.PI) / 180; // dirección del norte en pantalla (−Z si el mapa no dice otra)
    const C = this._ancho / 2, R = C - 2;
    const nx = Math.cos(nAng), ny = Math.sin(nAng);
    const k = 1 / Math.max(Math.abs(nx), Math.abs(ny));
    // con transform no hay que recolocar nada; con left y top, sí
    const t = `translate(${Math.round(C + nx * R * k - this._medioN)}px, ${Math.round(C + ny * R * k - 8)}px)`;
    if (t !== this._tN) this.nTag.style.transform = this._tN = t;
  }
}
