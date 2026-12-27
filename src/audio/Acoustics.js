// Acústica del entorno del oyente: dónde está (interior / calle estrecha / plaza), cómo de ancha es la calle y
// las primeras reflexiones geométricas (rebotes en las fachadas + eco aleteante entre fachadas paralelas).
//
//  · Zonas del mapa (world.rooms / world.zones / world.data.rooms|zones): cajas AABB con kind 'interior' | 'street'
//    | 'plaza' (se aceptan sinónimos y varios formatos de caja). Si el punto cae en dos, gana la primera.
//    Mandan sobre el tipo de espacio; sin zonas se usa world.indoorVolumes y, si tampoco hay, rayos.
//  · Sonda: 8 rayos horizontales (40 m) + 1 hacia arriba, repartidos en varios fotogramas (≤ 2 rayos/fotograma,
//    ciclo completo cada 5 fotogramas). De ahí salen el ancho de la calle, las distancias y direcciones de las
//    fachadas y, sin zonas, si es interior.
//  · Red de reflexiones (WebAudio, ~14 nodos): entra lo mismo que la reverberación (envíos por voz) y produce
//    un rebote por fachada (retardo 2d/c, filtrado, panoramizado hacia la fachada) con realimentación cruzada
//    izquierda ↔ derecha: el tren de ecos aleteantes de periodo 2w/c de una calle estrecha. En una plaza las
//    fachadas lejanas dan rebotes sueltos (slapback). En interiores se apaga (manda la IR de sala).
//  · Pesos suavizados { interior, street, plaza } que usan AudioSystem (ganancias de las tres convoluciones) y
//    EventRouter (qué cola de disparo suena).
//  · Preajustes por mapa (world.id / world.data.id): IR de calle y plaza, cola de disparo de calle, brillo de las
//    reflexiones.
//
// Coste medido en partida (Calle del Sol, 11 bots): ~0,1 ms/fotograma de media (2 rayos BVH por fotograma y unas
// pocas operaciones); nada por voz.

const clamp = (x, a, b) => (x < a ? a : x > b ? b : x);
const C = 343;
const RAY_MAX = 40;
const DIRS = [];
for (let i = 0; i < 8; i++) {
  const a = (i / 8) * Math.PI * 2;
  DIRS.push({ x: Math.cos(a), y: 0, z: Math.sin(a) });
}
const UP = { x: 0, y: 1, z: 0 };

const KIND = {
  interior: 'interior', room: 'interior', sala: 'interior', indoor: 'interior', inside: 'interior', interiorroom: 'interior',
  street: 'street', calle: 'street', tramo: 'street', alley: 'street', callejon: 'street', 'callejón': 'street', lane: 'street',
  patio: 'street', pasaje: 'street', arco: 'street',
  plaza: 'plaza', square: 'plaza', plazuela: 'plaza', solar: 'plaza', aparcamiento: 'plaza', parking: 'plaza', open: 'plaza',
  exterior: 'plaza',
  barranco: 'barranco', // open like a square, with its own reverb if the preset brings one
};

/** Acoustic presets per map: reverb IR names (ReverbIR.js) and early-reflection colour. */
export const MAP_ACOUSTICS = {
  calle_del_sol: { street: 'street', plaza: 'plaza', room: 'room', tail: 'tail', erLp: 5200, erFb: 0.5, erGain: 1 },
  // pueblo de montaña: calles muy estrechas encaladas (paredes de cal duras y lisas) → reflexiones brillantes,
  // aleteo marcado y cola corta (también en la cola grabada del disparo: <arma>.tail_cal)
  albanchez: { street: 'street_cal', plaza: 'plaza_cal', room: 'room', tail: 'tail_cal', erLp: 8500, erFb: 0.56, erGain: 1.15 },
  // casas bajas, tapias y mucho hueco: poco aleteo. `barrancos`: zonas del mapa que lo son aunque vengan como plaza
  mp_plaza: { street: 'street_mp', plaza: 'plaza_mp', barranco: 'barranco', barrancos: ['barranco'], room: 'room', tail: 'tail', erLp: 5600, erFb: 0.4, erGain: 0.9 },
};
export const DEFAULT_ACOUSTICS = MAP_ACOUSTICS.calle_del_sol;

export function mapIdOf(world) {
  return world?.id ?? world?.data?.id ?? world?.mapId ?? null;
}

function v3(a) {
  if (!a) return null;
  if (Array.isArray(a)) return a.length >= 3 && a.slice(0, 3).every(Number.isFinite) ? { x: +a[0], y: +a[1], z: +a[2] } : null;
  if (Number.isFinite(a.x) && Number.isFinite(a.y) && Number.isFinite(a.z)) return { x: a.x, y: a.y, z: a.z };
  return null;
}

function boxOf(z) {
  const b = z.box ?? z.aabb ?? z.bounds ?? z;
  let mn = null, mx = null;
  if (Array.isArray(b) && b.length >= 6) {
    mn = { x: b[0], y: b[1], z: b[2] };
    mx = { x: b[3], y: b[4], z: b[5] };
  } else if (b) {
    mn = v3(b.min);
    mx = v3(b.max);
    if ((!mn || !mx) && b.size && (b.center || b.c)) {
      const c = v3(b.center ?? b.c), s = v3(b.size);
      if (c && s) {
        mn = { x: c.x - s.x / 2, y: c.y - s.y / 2, z: c.z - s.z / 2 };
        mx = { x: c.x + s.x / 2, y: c.y + s.y / 2, z: c.z + s.z / 2 };
      }
    }
  }
  if (!mn || !mx || ![mn.x, mn.y, mn.z, mx.x, mx.y, mx.z].every(Number.isFinite)) return null;
  return {
    min: { x: Math.min(mn.x, mx.x), y: Math.min(mn.y, mx.y), z: Math.min(mn.z, mx.z) },
    max: { x: Math.max(mn.x, mx.x), y: Math.max(mn.y, mx.y), z: Math.max(mn.z, mx.z) },
  };
}

/** Optional openings (doors / arches) of a zone: points or boxes → centre points. */
function openingsOf(z) {
  const list = z.openings ?? z.doors ?? z.portals;
  if (!Array.isArray(list)) return [];
  const out = [];
  for (const o of list) {
    const p = v3(o) || v3(o?.p) || v3(o?.position) || v3(o?.center);
    if (p) out.push(p);
    else {
      const b = o && boxOf(o);
      if (b) out.push({ x: (b.min.x + b.max.x) / 2, y: (b.min.y + b.max.y) / 2, z: (b.min.z + b.max.z) / 2 });
    }
  }
  return out;
}

/** Tolerant parser for the map's acoustic zones. */
export function parseZones(world) {
  const src = world?.rooms ?? world?.zones ?? world?.data?.rooms ?? world?.data?.zones ?? world?.audio?.zones;
  if (!Array.isArray(src)) return [];
  const out = [];
  for (const z of src) {
    if (!z) continue;
    const kind = KIND[String(z.kind ?? z.type ?? '').toLowerCase()];
    const b = boxOf(z);
    if (!kind || !b) continue;
    out.push({ id: z.id ?? `z${out.length}`, kind, min: b.min, max: b.max, openings: openingsOf(z) });
  }
  return out.sort((a, b) => (b.kind === 'interior') - (a.kind === 'interior')); // rooms first: a square's box may cover the room inside it
}

export class Acoustics {
  constructor(sys) {
    this.sys = sys;
    this.world = null;
    this.mapId = null;
    this.preset = DEFAULT_ACOUSTICS;
    this.zones = [];
    this.zone = null;
    this.w = { interior: 0, street: 1, plaza: 0 };
    this.target = { interior: 0, street: 1, plaza: 0 };
    this.width = Infinity; // street width (m) from the narrowest pair of opposite rays
    this.dist = new Array(8).fill(Infinity);
    this.up = Infinity;
    this.source = 'none';
    this._d = new Array(8).fill(Infinity);
    this._up = Infinity;
    this._ray = 0;
    this._t = 0;
    this._o = { x: 0, y: 0, z: 0 };
    this.er = null;
    this.onMapChange = null;
    this.onOpen = null; // (impulse name): the listener goes in or out of a ravine
  }

  // ------------------------------------------------------------------ map / zones
  _checkWorld() {
    const world = this.sys.engine?.world || null;
    if (world === this.world) return;
    this.world = world;
    this.zones = parseZones(world);
    const id = mapIdOf(world);
    if (id !== this.mapId) {
      this.mapId = id;
      this.preset = MAP_ACOUSTICS[id] || DEFAULT_ACOUSTICS;
      this.onMapChange?.(id, this.preset);
    }
  }

  zoneAt(p) {
    for (const z of this.zones) {
      if (p.x >= z.min.x && p.x <= z.max.x && p.y >= z.min.y && p.y <= z.max.y && p.z >= z.min.z && p.z <= z.max.z) return z;
    }
    return null;
  }

  // ------------------------------------------------------------------ probe
  _cast(col, o, d, max) {
    try {
      const h = col.raycast(o, d, max, { solid: true });
      return h ? h.distance : Infinity;
    } catch {
      return Infinity;
    }
  }

  _probeStep(col) {
    const L = this.sys.listenerPos;
    const o = this._o;
    o.x = L.x;
    o.y = L.y;
    o.z = L.z;
    for (let k = 0; k < 2; k++) {
      const i = this._ray;
      if (i < 8) this._d[i] = this._cast(col, o, DIRS[i], RAY_MAX);
      else this._up = this._cast(col, o, UP, 30);
      this._ray = (i + 1) % 9;
      if (this._ray === 0) {
        for (let j = 0; j < 8; j++) this.dist[j] = this._d[j];
        this.up = this._up;
        this._classify();
        return;
      }
    }
  }

  _classify() {
    const d = this.dist;
    let best = Infinity, axis = -1;
    for (let k = 0; k < 4; k++) {
      const s = d[k] + d[k + 4];
      if (s < best) {
        best = s;
        axis = k;
      }
    }
    this.width = best;
    this.axis = axis;
    const L = this.sys.listenerPos;
    const z = this.zones.length ? this.zoneAt(L) : null;
    this.zone = z;
    let interior;
    let kind = null;
    if (z) {
      kind = z.kind;
      this.source = 'zones';
    } else if (Array.isArray(this.world?.indoorVolumes) && this.world.indoorVolumes.length) {
      interior = false;
      for (const b of this.world.indoorVolumes) {
        const mn = b?.min, mx = b?.max;
        if (mn && mx && L.x >= mn.x && L.x <= mx.x && L.y >= mn.y && L.y <= mx.y && L.z >= mn.z && L.z <= mx.z) {
          interior = true;
          break;
        }
      }
      kind = interior ? 'interior' : null;
      this.source = 'indoorVolumes';
    } else {
      let near = 0;
      for (const x of d) if (x < 12) near++;
      if (this.up < 12 && near >= 6) kind = 'interior';
      this.source = 'rays';
    }
    const T = this.target, P = this.preset;
    if (P.barranco && kind !== 'interior') this.onOpen?.(kind === 'barranco' || P.barrancos?.includes(z?.id) ? P.barranco : P.plaza);
    if (kind === 'interior') {
      T.interior = 1;
      T.street = 0;
      T.plaza = 0;
      return;
    }
    // outdoors: geometry decides how "street" it sounds; a zone kind pulls it towards its type
    const geo = Number.isFinite(best) ? clamp((26 - best) / 12, 0, 1) : 0;
    let st = geo;
    if (kind === 'street') st = Math.max(0.7, geo);
    else if (kind === 'plaza' || kind === 'barranco') st = Math.min(0.3, geo);
    T.interior = 0;
    T.street = st;
    T.plaza = 1 - st;
  }

  // ------------------------------------------------------------------ early reflections network
  /** Builds the reflection network: input → … → output (both AudioNodes owned by the caller). */
  build(ctx, input, output) {
    const g = (v) => {
      const n = ctx.createGain();
      n.gain.value = v;
      return n;
    };
    const lpf = (f) => {
      const n = ctx.createBiquadFilter();
      n.type = 'lowpass';
      n.frequency.value = f;
      n.Q.value = 0.5;
      return n;
    };
    const pan = () => (ctx.createStereoPanner ? ctx.createStereoPanner() : null);
    const inHp = ctx.createBiquadFilter();
    inHp.type = 'highpass';
    inHp.frequency.value = 180;
    const level = g(0);
    input.connect(inHp);
    const side = () => {
      const d = ctx.createDelay(0.5);
      d.delayTime.value = 0.03;
      const f = lpf(this.preset.erLp);
      const gg = g(0);
      const p = pan();
      const fb = g(0);
      d.connect(f);
      f.connect(gg);
      if (p) {
        gg.connect(p);
        p.connect(level);
      } else gg.connect(level);
      f.connect(fb);
      return { d, f, g: gg, p, fb };
    };
    const A = side(), B = side(), X = side(), Y = side();
    inHp.connect(A.d);
    inHp.connect(B.d);
    inHp.connect(X.d);
    inHp.connect(Y.d);
    // cross feedback: left echo → right facade → left …  (flutter between the two facades)
    A.fb.connect(B.d);
    B.fb.connect(A.d);
    level.connect(output);
    this.er = { ctx, A, B, X, Y, level };
    return this.er;
  }

  _relPan(dir) {
    const s = this.sys;
    const f = s.listenerFwd, u = s.listenerUp;
    const rx = f.y * u.z - f.z * u.y, ry = f.z * u.x - f.x * u.z, rz = f.x * u.y - f.y * u.x;
    const rl = Math.hypot(rx, ry, rz) || 1;
    return clamp((dir.x * rx + dir.y * ry + dir.z * rz) / rl, -1, 1) * 0.85;
  }

  _updateER() {
    const er = this.er;
    if (!er) return;
    const now = er.ctx.currentTime;
    const P = this.preset;
    const d = this.dist;
    const set = (param, v, tc = 0.15) => param.setTargetAtTime(v, now, tc);
    const tap = (S, dist, dir, gain, fb) => {
      const ok = Number.isFinite(dist) && dist > 0.6;
      const t = ok ? clamp((2 * dist) / C, 0.004, 0.45) : 0.1;
      set(S.d.delayTime, t, 0.2);
      set(S.g.gain, ok ? gain / (1 + dist / 6) : 0);
      set(S.fb.gain, ok ? fb : 0);
      if (!ok) return;
      set(S.f.frequency, P.erLp / (1 + dist / 60));
      if (S.p && dir) set(S.p.pan, this._relPan(dir), 0.08);
    };
    const ax = this.axis >= 0 ? this.axis : 0;
    const w = this.width;
    // flutter only between near parallel facades (narrow street); plaza → single slapbacks
    const fb = Number.isFinite(w) ? P.erFb * clamp((30 - w) / 20, 0, 1) : 0;
    tap(er.A, d[ax], DIRS[ax], 1.0, fb);
    tap(er.B, d[ax + 4], DIRS[ax + 4], 1.0, fb);
    // the two nearest of the remaining directions (street ends, corners, a wall behind)
    let i1 = -1, i2 = -1;
    for (let i = 0; i < 8; i++) {
      if (i === ax || i === ax + 4) continue;
      if (i1 < 0 || d[i] < d[i1]) {
        i2 = i1;
        i1 = i;
      } else if (i2 < 0 || d[i] < d[i2]) i2 = i;
    }
    tap(er.X, d[i1], DIRS[i1], 0.7, 0);
    tap(er.Y, d[i2], DIRS[i2], 0.55, 0);
    const W = this.w;
    set(er.level.gain, P.erGain * (0.55 * W.street + 0.3 * W.plaza) * (1 - W.interior), 0.25);
  }

  // ------------------------------------------------------------------ per frame
  update(dt) {
    this._checkWorld();
    const col = this.sys.engine?.collision;
    if (col?.raycast) this._probeStep(col);
    else if (this.zones.length) {
      // no collision: zones alone
      if ((this._t -= dt) <= 0) {
        this._t = 0.25;
        this._classify();
      }
    }
    const T = this.target, W = this.w;
    const kIn = 1 - Math.exp(-dt / 0.25);
    const kOut = 1 - Math.exp(-dt / 0.6);
    W.interior += (T.interior - W.interior) * kIn;
    W.street += (T.street - W.street) * kOut;
    W.plaza += (T.plaza - W.plaza) * kOut;
    const s = W.street + W.plaza;
    if (s > 1e-6) {
      const k = (1 - W.interior) / s;
      W.street *= k;
      W.plaza *= k;
    }
    if ((this._erT = (this._erT ?? 0) - dt) <= 0) {
      this._erT = 0.1;
      this._updateER();
    }
  }

  stats() {
    const r = (x) => (Number.isFinite(x) ? +x.toFixed(1) : null);
    return {
      map: this.mapId,
      zones: this.zones.length,
      zone: this.zone ? `${this.zone.id}:${this.zone.kind}` : null,
      from: this.source,
      env: { interior: +this.w.interior.toFixed(2), street: +this.w.street.toFixed(2), plaza: +this.w.plaza.toFixed(2) },
      width: r(this.width),
      up: r(this.up),
    };
  }
}
