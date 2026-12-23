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
  collision.addGeometry(mergePositions(invis), { surface: 'concrete', solid: true, shootable: false });

  for (const [key, geos] of groups) {
    const [surface, solid, shoot] = key.split('|');
    collision.addGeometry(mergePositions(geos), { surface, solid: solid === 'true', shootable: shoot === 'true' });
  }

  // fuentes del navmesh: suelo transitable del GLB + proxies sólidos
  const navMeshSources = [];
  root.traverse((o) => {
    if (o.isMesh && o.userData.ground) navMeshSources.push(o);
  });
  if (navGeos.length) {
    const m = new THREE.Mesh(mergePositions(navGeos), new THREE.MeshBasicNodeMaterial());
    m.name = 'nav:colliders';
    m.updateMatrixWorld(true);
    navMeshSources.push(m);
  }

  // spawns
  const sp = (s) => ({ position: new THREE.Vector3(s.p[0], s.p[1] + 0.05, s.p[2]), yaw: s.yaw });
  const S = data.spawns || { A: [], B: [], FFA: [] };
  const spawnPoints = { A: S.A.map(sp), B: S.B.map(sp), FFA: S.FFA.map(sp) };

  // coberturas
  const coverPoints = (data.cover || []).map((c) => ({
    position: new THREE.Vector3(c.p[0], c.p[1], c.p[2]),
    normal: new THREE.Vector3(c.n[0], 0, c.n[2]).normalize(),
    height: c.h ?? 1.0,
  }));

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
    spawnPoints, coverPoints, navMeshSources, bounds: bbox, minimap,
    surfaceAt(point) {
      if (!collision.solidBVH) return 'concrete';
      _o.set(point.x, point.y + 0.5, point.z);
      const hit = collision.raycast(_o, _d, 3, { solid: true });
      return hit ? hit.surface : 'concrete';
    },
  };
}
