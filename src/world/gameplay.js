// Datos de juego del mapa: colisión simplificada (proxies), límites invisibles, spawns, coberturas,
// fuentes del navmesh y minimapa. Todo viene de public/assets/env/maps/<id>.json
// (generado por tools/world/blender/build_map.py a partir de tools/world/blender/lvl/layout.py).
import * as THREE from 'three/webgpu';

const BASE = import.meta.env.BASE_URL || '/';

function boxGeometry(min, max) {
  const g = new THREE.BoxGeometry(max[0] - min[0], max[1] - min[1], max[2] - min[2]);
  g.translate((min[0] + max[0]) / 2, (min[1] + max[1]) / 2, (min[2] + max[2]) / 2);
  return g;
}

function oboxGeometry(center, size, yaw) {
  const g = new THREE.BoxGeometry(size[0], size[1], size[2]);
  g.translate(0, size[1] / 2, 0);
  g.rotateY(yaw);
  g.translate(center[0], center[1], center[2]);
  return g;
}

function trisGeometry(tris) {
  const arr = new Float32Array(tris.flat(2));
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(arr, 3));
  return g;
}

/** Une geometrías (solo posición, no indexadas) en una. */
function mergePositions(geos) {
  let n = 0;
  const parts = geos.map((g) => {
    const ng = g.index ? g.toNonIndexed() : g;
    n += ng.attributes.position.count;
    return ng;
  });
  const arr = new Float32Array(n * 3);
  let o = 0;
  for (const g of parts) {
    arr.set(g.attributes.position.array, o);
    o += g.attributes.position.array.length;
  }
  const out = new THREE.BufferGeometry();
  out.setAttribute('position', new THREE.BufferAttribute(arr, 3));
  return out;
}

/** Alturas mínima y máxima del suelo transitable dentro del área jugable. */
function groundRange(root, P, padN) {
  let lo = Infinity, hi = -Infinity;
  const v = new THREE.Vector3();
  root.updateMatrixWorld(true);
  root.traverse((o) => {
    if (!o.isMesh || !o.userData.ground) return;
    const pos = o.geometry.attributes.position;
    for (let i = 0; i < pos.count; i++) {
      v.fromBufferAttribute(pos, i).applyMatrix4(o.matrixWorld);
      if (v.x < P.x0 || v.x > P.x1 || v.z < P.z0 - padN || v.z > P.z1) continue;
      if (v.y < lo) lo = v.y;
      if (v.y > hi) hi = v.y;
    }
  });
  return hi >= lo ? [lo, hi] : [0, 0];
}

/** ¿Está (x, z) dentro del polígono [[x, z], …]? */
export function dentroDe(poly, x, z) {
  let si = false;
  for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
    const [xi, zi] = poly[i], [xj, zj] = poly[j];
    if ((zi > z) !== (zj > z) && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) si = !si;
  }
  return si;
}

/**
 * Muro cerrado por fuera de un polígono: cara interior justo en su borde y `grueso` m hacia fuera, con las esquinas a inglete.
 * Devuelve triángulos sueltos (solo posición).
 */
export function muroPoligono(poly, y0, y1, grueso = 1) {
  const q = poly.filter(([x, z], i) => { const [a, b] = poly[(i + 1) % poly.length]; return Math.hypot(a - x, b - z) > 1e-3; });
  const n = q.length;
  if (n < 3) throw new Error('límite del mapa: el polígono necesita al menos tres puntos');
  const area = q.reduce((s, [x, z], i) => { const [a, b] = q[(i + 1) % n]; return s + x * b - a * z; }, 0);
  if (area < 0) q.reverse(); // siempre en el mismo sentido: la normal (dz, −dx) mira hacia fuera
  const lado = q.map(([x, z], i) => { const [a, b] = q[(i + 1) % n], l = Math.hypot(a - x, b - z); return [(b - z) / l, -(a - x) / l]; });
  const fuera = q.map(([x, z], i) => {
    const [ax, az] = lado[(i + n - 1) % n], [bx, bz] = lado[i];
    const k = grueso / Math.max(1 + ax * bx + az * bz, 0.35); // en puntas muy agudas el inglete no se dispara
    return [x + (ax + bx) * k, z + (az + bz) * k];
  });
  const v = [];
  const pared = (a, b) => v.push([a[0], y0, a[1]], [b[0], y0, b[1]], [b[0], y1, b[1]], [a[0], y0, a[1]], [b[0], y1, b[1]], [a[0], y1, a[1]]);
  for (let i = 0; i < n; i++) {
    const j = (i + 1) % n;
    pared(q[j], q[i]);
    pared(fuera[i], fuera[j]);
  }
  return trisGeometry(v);
}

/**
 * Lo que una malla tiene dentro de la caja [x0, z0, x1, z1], cortado por el borde, como malla nueva en coordenadas de mundo (o
 * null si no tiene nada). Los mapas con contorno arrastran su terreno cientos de metros más allá del juego: sin este recorte
 * recast rellenaba de teselas 1,7 km² y no acababa en cinco minutos.
 */
export function recortaMalla(mesh, [x0, z0, x1, z1]) {
  const pos = mesh.geometry.attributes.position, ix = mesh.geometry.index, n = ix ? ix.count : pos.count;
  mesh.updateWorldMatrix(true, false);
  const P = new Float32Array(pos.count * 3), v = new THREE.Vector3(), out = [];
  for (let i = 0; i < pos.count; i++) v.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld).toArray(P, i * 3);
  const planos = [[0, x0, 1], [0, x1, -1], [2, z0, 1], [2, z1, -1]]; // eje, valor, lado que se queda
  for (let t = 0; t < n; t += 3) {
    let f = [0, 1, 2].map((q) => { const i = (ix ? ix.getX(t + q) : t + q) * 3; return [P[i], P[i + 1], P[i + 2]]; });
    for (const [e, c, s] of planos) {
      if (f.every((a) => (a[e] - c) * s >= 0)) continue;
      const g = [];
      f.forEach((a, i) => {
        const b = f[(i + 1) % f.length], da = (a[e] - c) * s, db = (b[e] - c) * s;
        if (da >= 0) g.push(a);
        if (da >= 0 !== db >= 0) { const k = da / (da - db); g.push(a.map((x, q) => x + (b[q] - x) * k)); }
      });
      f = g;
      if (f.length < 3) break;
    }
    for (let i = 2; i < f.length; i++) out.push(...f[0], ...f[i - 1], ...f[i]);
  }
  if (!out.length) return null;
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(out), 3));
  const m = new THREE.Mesh(geo, new THREE.MeshBasicNodeMaterial());
  m.name = mesh.name;
  m.updateMatrixWorld(true);
  return m;
}

export function buildGameplay(engine, root, data) {
  const { collision } = engine;
  const groups = new Map();
  const navGeos = [];
  for (const c of data.colliders || []) {
    let g;
    if (c.kind === 'box') g = boxGeometry(c.min, c.max);
    else if (c.kind === 'obox') g = oboxGeometry(c.center, c.size, c.yaw);
    else if (c.kind === 'tris') g = trisGeometry(c.tris);
    else continue;
    const key = `${c.surface}|${c.solid !== false}|${!!c.shoot}`;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(g);
    if (c.solid !== false) navGeos.push(g);
  }

  // límites invisibles del área jugable (solo movimiento; no paran balas). En vertical los da el terreno que hay
  // dentro del área: en un pueblo en cuesta el suelo cambia decenas de metros de una punta a otra.
  const P = data.play || { x0: -44, x1: 42, z0: -56, z1: 68 };
  const padN = P.padN ?? ((data.id || 'calle_del_sol') === 'calle_del_sol' ? 16 : 0); // franja extra al norte (metro)
  const [g0, g1] = groundRange(root, P, padN);
  const Y0 = Math.min(-5, g0 - 5);
  const H = Math.max(60, g1 + 60);
  const T = 2;
  const bounds = [
    [[P.x0 - T, Y0, P.z0 - 20], [P.x0, H, P.z1 + 20]],
    [[P.x1, Y0, P.z0 - 20], [P.x1 + T, H, P.z1 + 20]],
    [[P.x0 - 20, Y0, P.z0 - padN - T], [P.x1 + 20, H, P.z0 - padN]],
    [[P.x0 - 20, Y0, P.z1], [P.x1 + 20, H, P.z1 + T]],
  ];
  const invis = bounds.map(([a, b]) => boxGeometry(a, b));
  // `play.poly` ([[x, z], …]): contorno exacto dentro de la caja, para mapas cuyas calles no van con los ejes. También va a la
  // navegación: los bots no salen de él.
  const poly = P.poly?.length > 2 ? P.poly : null;
  if (poly) {
    const muro = muroPoligono(poly, Y0, H);
    invis.push(muro);
    navGeos.push(muroPoligono(poly, g0 - 1, g1 + 4));
  }
  collision.addGeometry(mergePositions(invis), { surface: 'concrete', solid: true, shootable: false });

  for (const [key, geos] of groups) {
    const [surface, solid, shoot] = key.split('|');
    collision.addGeometry(mergePositions(geos), { surface, solid: solid === 'true', shootable: shoot === 'true' });
  }

  // fuentes del navmesh: suelo transitable del GLB + proxies sólidos
  const navMeshSources = [];
  const ponNav = (m) => {
    const r = m && poly ? recortaMalla(m, [P.x0 - 2, P.z0 - padN - 2, P.x1 + 2, P.z1 + 2]) : m;
    if (r) navMeshSources.push(r);
  };
  root.traverse((o) => {
    if (o.isMesh && o.userData.ground) ponNav(o);
  });
  if (navGeos.length) {
    const m = new THREE.Mesh(mergePositions(navGeos), new THREE.MeshBasicNodeMaterial());
    m.name = 'nav:colliders';
    m.updateMatrixWorld(true);
    ponNav(m);
  }

  const v3 = (a) => new THREE.Vector3(a[0], a[1], a[2]);
  // spawns
  const sp = (s) => ({ position: new THREE.Vector3(s.p[0], s.p[1] + 0.05, s.p[2]), yaw: s.yaw });
  const S = data.spawns || { A: [], B: [], FFA: [] };
  const spawnPoints = { A: S.A.map(sp), B: S.B.map(sp), FFA: S.FFA.map(sp) };

  // coberturas
  const coverPoints = (data.cover || []).map((c) => ({
    position: v3(c.p),
    normal: new THREE.Vector3(c.n[0], 0, c.n[2]).normalize(),
    height: c.h ?? 1.0,
  }));

  // sitios por los que tiene que pasar la partida: "hotspots": [{ "p": [x, y, z], "w": 2 }]; w, cuánto tiran de los soldados (una salida, 1)
  const hotspots = (data.hotspots || []).map((h) => ({ position: v3(h.p || h), w: h.w ?? 2 }));

  const bbox = new THREE.Box3(new THREE.Vector3(P.x0, Math.min(-2, g0 - 2), P.z0 - padN), new THREE.Vector3(P.x1, Math.max(30, g1 + 30), P.z1));
  // minimapa: <id>_minimap.png y sus límites [x0, z0, x1, z1] (tools/world/make_minimap.py); valores de
  // calle_del_sol si el JSON es antiguo
  const mb = data.minimap?.bounds || [-60, -76, 60, 84];
  const minimap = {
    image: BASE + 'assets/env/maps/' + (data.minimap?.file || (data.id || 'calle_del_sol') + '_minimap.png'),
    bounds: new THREE.Box3(new THREE.Vector3(mb[0], 0, mb[1]), new THREE.Vector3(mb[2], 30, mb[3])),
  };

  const _o = new THREE.Vector3();
  const _d = new THREE.Vector3(0, -1, 0);
  return {
    spawnPoints, coverPoints, hotspots, navMeshSources, bounds: bbox, minimap, poly,
    /** Añade una malla a las fuentes de la navegación (con contorno, solo lo que cae en la zona de juego). */
    ponNav,
    /** ¿Cae el punto dentro de la zona de juego (caja y, si lo hay, polígono)? */
    dentro: (p) => p.x > P.x0 && p.x < P.x1 && p.z > P.z0 - padN && p.z < P.z1 && (!poly || dentroDe(poly, p.x, p.z)),
    surfaceAt(point) {
      if (!collision.solidBVH) return 'concrete';
      _o.set(point.x, point.y + 0.5, point.z);
      const hit = collision.raycast(_o, _d, 3, { solid: true });
      return hit ? hit.surface : 'concrete';
    },
  };
}
