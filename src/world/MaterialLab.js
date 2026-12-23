// Banco de materiales (solo desarrollo): una casa de 12 × 7 × 8 m y un suelo de 40 × 40 m con el cielo, el sol, las
// sombras y el post-procesado reales del mapa, para juzgar cada superficie en el motor y no en una imagen plana.
//
//   ?matlab=1&map=albanchez        (sin partida ni interfaz; tools/test/matshots.mjs lo maneja y captura)
//   await __BDB_LAB.show('plaster', { tint: [1, 0.9, 0.8], mode: 'lm' })   muros o suelo según el material
//   __BDB_LAB.look('cerca')        encuadre: ver VIEWS
//   await __BDB_LAB.show('alb_sierra_cerca')   los materiales de horizonte (kind: 'terrain') cambian el banco por la sierra entera:
//                                  la malla de prueba de tools/world/albanchez/scripts/malla_sierra.py --hueco -110 -140 110 140,
//                                  vista desde calles y azoteas del pueblo y desde donde se hicieron las fotos 017 y 018
import * as THREE from 'three/webgpu';
import { MaterialLibrary } from './materials.js';
import { createSky } from './sky.js';
import { mapInfo } from './maps.js';
import { LIGHT, SCENE_SCALE as S } from './World.js';

const BASE = import.meta.env.BASE_URL || '/';
// Irradiancia indirecta de una calle abierta (unidades del horneado): cielo azulado y rebote cálido del suelo
const E_OPEN = [1.15, 1.2, 1.3];
const LM_MIN = -12; const LM_STOPS = 15;

// Con el sol al OSO (acimut 245°) la fachada sur recibe luz rasante, la oeste casi de frente y la este queda en sombra.
// from / to en metros; el origen es la esquina suroeste de la casa.
export const VIEWS = {
  wall: {
    detalle: { from: [2.6, 1.55, 0.75], to: [2.25, 1.35, 0] }, // sur a 75 cm: grano, poros y juntas con luz rasante
    cerca: { from: [3.4, 1.65, 2.4], to: [1.8, 1.5, 0] }, // sur a la distancia de quien pasa por la acera
    esquina: { from: [-5.2, 1.65, 6.2], to: [0.6, 2.4, 0] }, // las dos fachadas al sol
    calle: { from: [-13, 1.65, 17], to: [4.5, 3.0, -1] }, // de lejos: repetición de la textura
    sombra: { from: [15.2, 1.65, -5.4], to: [12, 1.7, -3.2] }, // fachada este, sin sol
  },
  ground: {
    detalle: { from: [-3, 0.75, 4], to: [-2.55, 0, 3.55] },
    pies: { from: [-3, 1.65, 6], to: [-2.2, 0, 4.4] }, // mirándose los pies
    andando: { from: [-4, 1.65, 13], to: [-1.5, 0.35, 2] }, // vista normal al andar, con repetición
    rasante: { from: [-6, 0.45, 12], to: [2, 0.1, 1] }, // cuerpo a tierra, contra el sol
    sombra: { from: [14.2, 1.65, -8.6], to: [13.4, 0, -6.6] }, // en la sombra de la casa
  },
  // metros del mapa (x este, z sur, y sobre el centro). rumbo y alza en grados; campo: vertical, si no es el del juego
  terrain: {
    borde: { from: [112, 6, 60], rumbo: 100, alza: -4 }, // al borde de la zona: ladera desde 15 m
    este: { from: [85, -3.5, 20], rumbo: 95, alza: 3 }, // azotea del este: laderas de 100 a 1000 m
    sur: { from: [-30, 26, 95], rumbo: 160, alza: 4 }, // desde la torre
    oeste: { from: [-85, 8, 40], rumbo: 275, alza: 1 }, // la vega, los bancales y la sierra
    norte: { from: [0, -7, -110], rumbo: 345, alza: 1 },
    cima: { from: [0, 8, 0], rumbo: 200, alza: 6 }, // el cerro del pinar y la sierra de detrás
    lejos: { from: [0, 8, 0], rumbo: 303, alza: 5 },
    f018: { from: [360, 66.7, -800], rumbo: 198.6, alza: -1.2, campo: 47.7 }, // fotos 018 y 017 (cámara ajustada a la línea de cumbres)
    f017: { from: [320, 116.5, -920], rumbo: 200.7, alza: -5.7, campo: 21.3 },
  },
};
// solo existe en desarrollo: no va en public/
const SIERRA = 'tools/world/_cache/build/albanchez/sierra/sierra.glb';

/** Rectángulo a × b con la UV0 en metros, UV1 constante, color (tinte) y luz por vértice. */
function quad(origin, ax, ay, normal, w, h, step = 1) {
  const nx = Math.max(1, Math.round(w / step)); const ny = Math.max(1, Math.round(h / step));
  const pos = []; const nor = []; const uv = []; const uv1 = []; const col = []; const lit = []; const idx = [];
  for (let j = 0; j <= ny; j++) {
    for (let i = 0; i <= nx; i++) {
      const u = (i / nx) * w; const v = (j / ny) * h;
      pos.push(origin[0] + ax[0] * u + ay[0] * v, origin[1] + ax[1] * u + ay[1] * v, origin[2] + ax[2] * u + ay[2] * v);
      nor.push(...normal); uv.push(u, h - v); uv1.push(0.5, 0.5); col.push(1, 1, 1, 1); lit.push(...E_OPEN);
      if (i < nx && j < ny) { const a = j * (nx + 1) + i; idx.push(a, a + 1, a + nx + 2, a, a + nx + 2, a + nx + 1); }
    }
  }
  const g = new THREE.BufferGeometry();
  const f = (n, a, s) => g.setAttribute(n, new THREE.Float32BufferAttribute(a, s));
  f('position', pos, 3); f('normal', nor, 3); f('uv', uv, 2); f('uv1', uv1, 2); f('color', col, 4); f('_light', lit, 3);
  g.setIndex(idx);
  return g;
}

export async function createMaterialLab(engine, { mapId = 'calle_del_sol' } = {}) {
  const { scene, assets, collision } = engine;
  const look = mapInfo(mapId).look || {};
  const root = new THREE.Group();
  root.name = 'matlab';
  scene.add(root);
  const [defs, sky] = await Promise.all([
    assets.json(BASE + 'assets/env/textures/materials.json'),
    createSky(engine, root, { scale: S, ...look.sky, mapId }),
  ]);
  // luz horneada de mentira: un lightmap constante, para que los materiales pasen por el mismo camino que en un mapa
  const lib = new MaterialLibrary(engine, defs, { bake: { lmEncoding: 'log2', vcScale: 1 } });
  lib.flatGround = true;
  const code = (e) => (Math.log2(e) - LM_MIN) / LM_STOPS;
  const lmap = new THREE.DataTexture(new Float32Array([...E_OPEN.map(code), 1]), 1, 1, THREE.RGBAFormat, THREE.FloatType);
  lmap.channel = 1;
  lmap.needsUpdate = true;
  const u = lib.u;
  u.lmLogMin.value = LM_MIN; u.lmLogStops.value = LM_STOPS;
  u.giGain.value = LIGHT.giGain * S; u.giRef.value = LIGHT.giRef; u.giGamma.value = LIGHT.giGamma;
  u.giFloor.value.setRGB(...LIGHT.giFloor.map((c) => c * S));
  u.soRef.value = LIGHT.soRef; u.interiorGain.value = S;

  const W = 12; const H = 7; const D = 8;
  const walls = [
    quad([0, 0, 0], [1, 0, 0], [0, 1, 0], [0, 0, 1], W, H), // sur
    quad([0, 0, -D], [0, 0, 1], [0, 1, 0], [-1, 0, 0], D, H), // oeste
    quad([W, 0, 0], [0, 0, -1], [0, 1, 0], [1, 0, 0], D, H), // este
    quad([W, 0, -D], [-1, 0, 0], [0, 1, 0], [0, 0, -1], W, H), // norte
    quad([0, H, 0], [1, 0, 0], [0, 0, -1], [0, 1, 0], W, D), // tapa
  ];
  const add = (g, ground) => {
    const m = new THREE.Mesh(g, new THREE.MeshStandardNodeMaterial());
    m.castShadow = !ground;
    m.receiveShadow = true;
    m.userData = { surface: 'concrete', ground };
    root.add(m);
    return m;
  };
  const wallMeshes = walls.map((g) => add(g, false));
  const floor = add(quad([-16, 0, 20], [1, 0, 0], [0, 0, -1], [0, 1, 0], 40, 40), true);
  collision.addMesh(floor, { surface: 'concrete' });

  const isGround = (mat) => defs[mat]?.ground === true || ['terrace'].includes(defs[mat]?.like || mat);
  const setTint = (m, c) => { const a = m.geometry.attributes.color; for (let i = 0; i < a.count; i++) a.setXYZW(i, c[0], c[1], c[2], 1); a.needsUpdate = true; };
  let sierra = null;
  const verSierra = async (si) => {
    if (si && !sierra) {
      const gltf = await assets.gltf(BASE + SIERRA);
      sierra = gltf.scene;
      const mallas = [];
      sierra.traverse((o) => { if (o.isMesh) mallas.push(o); });
      for (const o of mallas) {
        o.material = await lib.get(o.material.name);
        o.castShadow = false;
        o.receiveShadow = true;
      }
      root.add(sierra);
    }
    if (sierra) sierra.visible = si;
    for (const w of [...wallMeshes, floor]) w.visible = !si;
  };
  const campo0 = engine.camera.fov;
  const lab = {
    defs,
    current: null,
    kind: 'wall',
    async show(mat, { tint = [1, 1, 1], mode = 'lm' } = {}) {
      if (!defs[mat]) throw new Error(`material desconocido: ${mat}. Hay: ${Object.keys(defs).join(', ')}`);
      const terrain = defs[mat].kind === 'terrain';
      await verSierra(terrain);
      lab.current = mat;
      if (terrain) {
        lab.kind = 'terrain';
        return { mat, kind: 'terrain', views: Object.keys(VIEWS.terrain), def: defs[mat] };
      }
      const m = await lib.get(`${mat}.${mode}`, mode === 'lm' ? lmap : null);
      lab.kind = isGround(mat) ? 'ground' : 'wall';
      for (const w of lab.kind === 'ground' ? [floor] : wallMeshes) { w.material = m; setTint(w, tint); }
      return { mat, kind: lab.kind, views: Object.keys(VIEWS[lab.kind]), def: defs[mat] };
    },
    look(view) {
      const v = VIEWS[lab.kind][view];
      if (!v) throw new Error(`encuadre desconocido: ${view}`);
      engine.camera.position.set(...v.from);
      const [a, b] = [v.rumbo, v.alza].map((g) => ((g || 0) * Math.PI) / 180);
      engine.camera.lookAt(...(v.to || [v.from[0] + Math.sin(a) * Math.cos(b), v.from[1] + Math.sin(b), v.from[2] - Math.cos(a) * Math.cos(b)]));
      if (lab.kind === 'terrain') { engine.camera.fov = v.campo || campo0; engine.camera.updateProjectionMatrix(); }
      engine.camera.updateMatrixWorld();
    },
  };
  await lab.show('concrete_floor');
  await lab.show('plaster');
  lab.look('esquina');
  window.__BDB_LAB = lab;

  const v3 = (a) => new THREE.Vector3(...a);
  const sp = { position: new THREE.Vector3(-4, 0, 8), yaw: 0 };
  return {
    id: 'matlab', name: 'Banco de materiales', look, root, sun: sky.sun, environment: scene.environment, materials: lib, sky, sceneScale: S,
    spawnPoints: { A: [sp], B: [sp], FFA: [sp] }, navMeshSources: [floor], coverPoints: [], rooms: [], minimap: null,
    bounds: new THREE.Box3(v3([-20, -2, -20]), v3([24, 20, 20])),
    menuCameras: [{ from: v3(VIEWS.wall.esquina.from), to: v3(VIEWS.wall.esquina.from), target: v3(VIEWS.wall.esquina.to) }],
    postFX: {
      bakedGI: true, toneMapping: 'aces', exposure: 0.85, contrast: 1.08, saturation: 1.08, vignette: 0, grain: 0, aoStrength: 1,
      autoExposure: { refLum: 0.22, strength: 0.42, min: 0.65, max: 1.7 },
      shadowTint: [0.92, 0.97, 1.08], highlightTint: [1.06, 1.0, 0.92], bloom: { strength: 0.07, radius: 0.45, threshold: 1.6 * S },
      ...look.postFX,
    },
    surfaceAt: () => 'concrete',
    update() {},
    dispose() { sky.dispose(); root.removeFromParent(); lib.dispose(); lmap.dispose(); for (const m of [...wallMeshes, floor]) m.geometry.dispose(); },
  };
}
