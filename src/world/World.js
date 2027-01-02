// Mundo "calle_del_sol": barrio mediterráneo a la hora dorada (TDM 3 calles).
// Contrato: docs/ARCHITECTURE.md → createWorld(engine, { mapId, quality }) → World.
// Pipeline de contenido: tools/world (Blender 5 headless como editor de niveles por script) → docs/assets/WORLD.md
import * as THREE from 'three/webgpu';
import { AmbientProbe } from './AmbientProbe.js';
import { MaterialLibrary } from './materials.js';
import { createSky } from './sky.js';
import { mapInfo } from './maps.js';
import { hayCortes } from '../core/descarga.js';
import { buildGameplay } from './gameplay.js';
import { loadKitProps } from './props.js';
import { ObjetosSueltos } from './Sueltos.js';
import { FICHAS } from './sueltos/fichas.js';
import { splitMesh } from './cells.js';
import { CAPA_TAPADO, Descarte } from './Descarte.js';
import { restaura } from './malla.js';
import { splitWater } from './water.js';
import { CollisionWorld } from '../physics/CollisionWorld.js';
import { LightGrid } from '../render/LightGrid.js';
import { ShadowProxies, esSilueta } from '../render/ShadowProxies.js';

const BASE = import.meta.env.BASE_URL || '/';
const MAPS = BASE + 'assets/env/maps/';

// Materiales con colisión de movimiento (suelo transitable). Los nuevos lo declaran en materials.json: "ground": true.
// Una malla con la propiedad `backdrop` (horizonte lejano) solo se ve: ni colisión, ni navmesh, ni sombras.
const GROUND_MATS = new Set(['cobble', 'paving', 'sidewalk', 'asphalt', 'curb', 'gravel', 'dirt', 'tile_checker', 'tile_floor', 'concrete_floor']);
// De los suelos, los que tienen canto (bordillos, peldaños, bordes) sí proyectan sombra; los planos no la necesitan.
const GROUND_CASTS = new Set(['curb', 'tile_floor', 'concrete_floor']);
// Detalles finos que no bloquean balas ni visión (barandillas, cables, tela, plantas...)
const NO_SHOOT = new Set(['flat', 'foliage', 'fabric', 'signs', 'interior', 'decals', 'scrim', 'netting', 'mp_lona']);
const TELAS = new Set(['fabric', 'signs', 'interior', 'scrim', 'mp_lona']); // de esos, los que no dejan ver a quien está detrás
const PIEZAS_TELA = /parasol|sombrilla|fence_panel|market_stall/; // piezas que chocan solo por el mástil o que las balas atraviesan enteras

/** Los triángulos grandes de una malla: de «flat» tapan las hojas de puerta, los cajones y los tableros; lo menudo, no. */
function tableros(mesh, area = 0.12) {
  const p = mesh.geometry.attributes.position, ix = mesh.geometry.index?.array, n = ix ? ix.length : p.count, out = [], min = 4 * area * area;
  const v = p.array instanceof Float32Array && !p.isInterleavedBufferAttribute ? p.array : Float32Array.from({ length: p.count * 3 }, (_, i) => p.getComponent(Math.floor(i / 3), i % 3));
  for (let i = 0; i + 2 < n; i += 3) {
    const a = 3 * (ix ? ix[i] : i), b = 3 * (ix ? ix[i + 1] : i + 1), c = 3 * (ix ? ix[i + 2] : i + 2);
    const x = v[b] - v[a], y = v[b + 1] - v[a + 1], z = v[b + 2] - v[a + 2], X = v[c] - v[a], Y = v[c + 1] - v[a + 1], Z = v[c + 2] - v[a + 2];
    if ((y * Z - z * Y) ** 2 + (z * X - x * Z) ** 2 + (x * Y - y * X) ** 2 < min) continue;
    out.push(v[a], v[a + 1], v[a + 2], v[b], v[b + 1], v[b + 2], v[c], v[c + 1], v[c + 2]);
  }
  return new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(out, 3)).applyMatrix4(mesh.matrixWorld);
}
// Dirección artística de la luz indirecta horneada (lightmaps + luz por vértice):
//  giGain  — multiplicador de la irradiancia indirecta (como IndirectLightingIntensity de Lightmass):
//            la sombra de una calle estrecha a la hora dorada recibe mucho rebote de las fachadas al sol;
//            el bake físico se queda corto frente a la exposición de una cámara, así que se realza.
//  giFloor — irradiancia mínima sumada (los interiores nunca quedan negros, pero más oscuros que la calle).
//  propsEnv — IBL difusa de los props del kit (no horneados) para igualar el suelo horneado.
//  giGamma — <1 comprime la luz indirecta: levanta más la sombra profunda que las zonas abiertas (giRef = E de referencia)
//  soRef  — oclusión especular del IBL desde la irradiancia horneada (sin el cielo azulado reflejado en la sombra)
// Ajuste en caliente: ?gi=1.5&gigamma=0.6&gifloor=0.06&propenv=1.3&soref=1
const LIGHT = { giGain: 1.75, giRef: 1.4, giGamma: 0.56, giFloor: [0.035, 0.04, 0.05], propsEnv: 1.25, soRef: 0.9 };
// Calibración absoluta de la escena (EV): sol, cielo, IBL, niebla, luz horneada y luces del mapa se escalan por
// igual (la luminancia HDR de una calle en sombra ≈ 0.1, plaza al sol ≈ 0.33) y postFX.exposure lo compensa.
const SCENE_EV = 0.68;
const S = 2 ** SCENE_EV;
export { LIGHT, S as SCENE_SCALE }; // los usa también el banco de materiales (MaterialLab.js)
const NO_SHADOW_CAST = new Set(['glass', 'interior', 'cobble', 'paving', 'sidewalk', 'asphalt', 'gravel', 'dirt', 'tile_checker', 'terrace', 'signs', 'decals', 'water', 'shopglass', 'mp_vidrio']);

// Halos y curva de noche (look.luz); con glob, un mapa sin ellos no necesita el archivo
const LUCES = import.meta.glob('./luces.js');
// El mar (campo `mar` del JSON del mapa), igual
const MAR = import.meta.glob('./sea.js');

/** Qué es una malla del nivel según su material: superficie, comportamiento y si se pisa. También la usa tools/world/hornea_nav.mjs. */
export function clasifica(mesh, defs) {
  restaura(mesh); // las de tools/world/recodifica.mjs llegan comprimidas
  const ud = (mesh.userData ??= {});
  // el modelo se queda en la caché con los materiales ya puestos: al volver a este mapa hace falta el nombre que traía, y el de la sierra
  // no lo conserva (farTerrain.js usa uno para sus dos mitades y salía blanca)
  const mname = (ud.material ??= mesh.material?.name || `${ud.mat}.${ud.mode}`);
  const [mat, mode] = mname.split('.');
  const kin = defs[mat]?.like || mat; // material del que hereda el comportamiento (matlib.py)
  ud.surface = ud.surface || defs[mat]?.surface || 'concrete';
  ud.mat = mat;
  ud.kin = kin;
  ud.mode = mode;
  ud.ground = !ud.backdrop && (GROUND_MATS.has(kin) || defs[mat]?.ground === true);
  return mname;
}

/** Carga un mapa. Si falla a medias (se corta la red) suelta lo que ya había puesto: se puede repetir, o seguir en el menú, sin recargar la página. */
export async function createWorld(engine, opciones = {}) {
  const puesto = [];
  try {
    const world = await monta(engine, opciones, puesto);
    if (hayCortes('/env/')) { // cada pieza que no llega se salta con un aviso, pero un mapa sin sus coches o sin su fondo no vale
      puesto.splice(0, puesto.length, () => world.dispose());
      throw Object.assign(new Error('faltan piezas del mapa'), { corte: true });
    }
    return world;
  } catch (e) {
    for (const quita of puesto.reverse()) try { quita(); } catch (e2) { console.warn('[world] al soltar lo que quedó a medias:', e2); }
    engine.collision.clear();
    throw e;
  }
}

async function monta(engine, { mapId = 'calle_del_sol', quality }, puesto) {
  const t0 = performance.now();
  const { scene, assets, collision } = engine;
  // el id del mapa elige public/assets/env/maps/<id>.json / <id>.glb (docs/assets/WORLD.md → mapa nuevo);
  // si no existe se carga calle_del_sol
  let id = /^[a-z0-9_]+$/.test(mapId || '') ? mapId : 'calle_del_sol';
  let data;
  try {
    data = await assets.json(MAPS + id + '.json');
  } catch (e) {
    if (!e.noExiste) throw e; // es la conexión, no el mapa
    console.warn(`[world] mapa "${id}" desconocido (${e.message}); se carga calle_del_sol`);
    id = 'calle_del_sol';
    data = await assets.json(MAPS + id + '.json');
  }
  const look = mapInfo(id).look || {}; // aspecto propio del mapa (src/world/maps.js)
  const LUZ = { ...LIGHT, ...look.luz };
  const root = new THREE.Group();
  root.name = 'world:' + id;
  scene.add(root);
  puesto.push(() => { root.removeFromParent(); scene.backgroundNode = scene.fogNode = null; });

  // Los modelos del kit se piden ya, sin esperar a los materiales: loadKitProps los encuentra descargados y listos
  for (const pieza of new Set((data.props || []).filter((p) => p.kind === 'kit').map((p) => p.id))) {
    assets.gltf(`${BASE}assets/env/props/${pieza}.glb`).catch(() => {}); // si falta alguno, avisa loadKitProps
  }
  const cieloP = createSky(engine, root, { scale: S, ...look.sky, mapId: id });
  // El índice del .glb dice qué materiales lleva el mapa: sus texturas se piden ya, sin esperar a leer toda la geometría
  let conIndice;
  const indiceP = new Promise((r) => { conIndice = r; });
  const gltfP = assets.gltf(MAPS + id + '.glb', { indice: conIndice }).finally(() => conIndice(null));
  for (const p of [cieloP, gltfP]) p.catch(() => {}); // si algo falla antes de esperarlas
  puesto.push(() => cieloP.then((s) => s.dispose(), () => {})); // puede llegar después del fallo
  const defs = await assets.json(BASE + 'assets/env/textures/materials.json');
  const bakeInfo = data.bake || null;
  const lib = new MaterialLibrary(engine, defs, { bake: bakeInfo });
  puesto.push(() => lib.dispose());
  lib.flatGround = look.flatGround ?? true;
  lib.u.noche.value = look.noche ?? 1;
  lib.u.mojado.value = engine._probeSize() > 0 ? look.mojado ?? 0 : 0; // sin sondas el agua reflejaría el cielo entero, y el suelo sale a manchas blancas
  lib.conAgua = lib.u.mojado.value > 0;
  lib.azulCielo = (look.mojado ?? 0) > 0; // el mapa de desgaste viene así aunque esta calidad no lleve agua

  // lightmaps
  const lightmaps = [];
  if (bakeInfo?.lightmaps) {
    // 'log2': códigos lineales (se decodifican en el shader); si no, sRGB legado (E / lmScale)
    const logLm = bakeInfo.lmEncoding === 'log2';
    lightmaps.push(...await Promise.all(bakeInfo.lightmaps.map((lm) => assets.texture(MAPS + lm.file, { srgb: !logLm, flipY: false, wrap: THREE.ClampToEdgeWrapping, raw: true }))));
    for (const t of lightmaps) { t.channel = 1; t.anisotropy = 1; }
    const qs = new URLSearchParams(globalThis.location?.search || '');
    const num = (k, d) => (qs.has(k) && Number.isFinite(Number(qs.get(k))) ? Number(qs.get(k)) : d);
    lib.u.lmScale.value = bakeInfo.lmScale ?? 1;
    lib.u.lmLogMin.value = bakeInfo.lmLogMin ?? -12;
    lib.u.lmLogStops.value = bakeInfo.lmLogStops ?? 15;
    lib.u.vcScale.value = bakeInfo.vcScale ?? 1;
    lib.u.giGain.value = num('gi', LUZ.giGain) * S;
    lib.u.giRef.value = num('giref', LUZ.giRef);
    lib.u.giGamma.value = num('gigamma', LUZ.giGamma);
    const fl = num('gifloor', 0) / 0.04;
    lib.u.giFloor.value.setRGB(...LUZ.giFloor.map((c) => (qs.has('gifloor') ? c * fl : c) * S));
    lib.u.soRef.value = num('soref', LUZ.soRef);
    lib.u.envDiffuseProps.value = num('propenv', LUZ.propsEnv);
    lib.u.interiorGain.value = S * (LUZ.emision ?? 1);
  }
  const indice = await indiceP;
  for (const n of indice?.nodes || []) {
    const ud = { ...indice.meshes[n.mesh]?.extras, ...n.extras };
    const nombre = indice.materials[indice.meshes[n.mesh]?.primitives[0].material]?.name;
    if (nombre) lib.get(nombre, nombre.endsWith('.lm') && ud.lightmap !== undefined ? lightmaps[ud.lightmap] : null).catch(() => {});
  }
  const [gltf, sky] = await Promise.all([gltfP, cieloP]);
  lib.u.sol.value.copy(sky.sunDir);
  // La luz del cielo, comprimida (la octava parte), y fuera lo que se usó para prefiltrarla
  const cieloEnv = await assets.compressor.comprimeCubo(sky.envRT).catch(() => sky.envRT);
  if (cieloEnv !== sky.envRT) {
    if (scene.environment === sky.envRT.texture) scene.environment = cieloEnv.texture;
    sky.envRT.dispose();
    sky.envRT = cieloEnv;
  }
  sky.pmrem.dispose();

  // rejilla de luz indirecta para lo que no va horneado: coches, árboles, soldados y arma (?grid=0 la quita)
  let lightGrid = null;
  const qGrid = new URLSearchParams(globalThis.location?.search || '');
  if (bakeInfo?.grid && qGrid.get('grid') !== '0') {
    try {
      lightGrid = await LightGrid.load(bakeInfo.grid, MAPS + bakeInfo.grid.file, lib.u);
      if (!qGrid.has('propenv')) lib.u.envDiffuseProps.value = 1; // propsEnv igualaba el cielo con el suelo horneado: ya no hace falta
    } catch (e) {
      console.warn('[world] sin rejilla de luz', e);
    }
  }

  // ---------------- geometría del nivel
  const level = gltf.scene;
  level.name = 'level';
  const meshes = [];
  level.traverse((o) => { if (o.isMesh) meshes.push(o); });
  const dbgShadowSide = new URLSearchParams(globalThis.location?.search || '').get('shadowside');
  await Promise.all(meshes.map(async (mesh) => {
    const ud = mesh.userData || {};
    const mname = clasifica(mesh, defs);
    const { kin, mode } = mesh.userData;
    const lm = mode === 'lm' && ud.lightmap !== undefined ? lightmaps[ud.lightmap] : null;
    mesh.material = await lib.get(mname, lm);
    mesh.castShadow = !ud.backdrop && !NO_SHADOW_CAST.has(kin) && (!mesh.userData.ground || GROUND_CASTS.has(kin));
    if (dbgShadowSide === '2' && mesh.material.side === THREE.FrontSide) mesh.material.shadowSide = THREE.DoubleSide;
    mesh.receiveShadow = true;
    mesh.matrixAutoUpdate = false;
    mesh.updateMatrix();
    if (kin === 'water') { // chorros de las fuentes: transparentes, aparte del vaso
      const chorros = splitWater(mesh, await lib.get('water_jet.nb'));
      if (chorros) mesh.parent.add(chorros);
    }
  }));
  root.add(level);
  level.updateMatrixWorld(true);

  // ---------------- colisión
  const telas = new CollisionWorld(); // aparte, lo que las balas atraviesan y la vista no (ui/hud/TeamMarks.js)
  for (const mesh of meshes) {
    if (mesh.userData.backdrop) continue;
    if (mesh.userData.ground) collision.addMesh(mesh, { surface: mesh.userData.surface, solid: true, shootable: true });
    else if (!NO_SHOOT.has(mesh.userData.kin)) collision.addMesh(mesh, { surface: mesh.userData.surface, solid: false, shootable: true });
    else if (TELAS.has(mesh.userData.kin)) telas.addMesh(mesh, { solid: false });
    else if (mesh.userData.kin === 'flat') telas.addGeometry(tableros(mesh), { solid: false });
  }
  // sonda de luz ambiente para soldados y arma (lee el suelo horneado bajo cada uno; ver AmbientProbe.js)
  let ambientProbe = null;
  if (lightmaps.length && new URLSearchParams(globalThis.location?.search || '').get('probe') !== '0') {
    const u = lib.u;
    const fl = u.giFloor.value;
    const floorL = fl.r * 0.2126 + fl.g * 0.7152 + fl.b * 0.0722;
    const curve = (l) => {
      const lc = Math.max(l, 1e-4);
      return lc * u.giGain.value * (lc / u.giRef.value) ** (u.giGamma.value - 1) + floorL;
    };
    try {
      ambientProbe = await AmbientProbe.build({ meshes, lightmaps, bake: bakeInfo, curve, url: (i) => MAPS + bakeInfo.lightmaps[i].file });
      if (ambientProbe) console.info(`[world] sonda de luz ambiente: ${ambientProbe.tris} tris de suelo, ${ambientProbe.buildMs} ms, referencia ${ambientProbe.ref.toFixed(3)} (p10 ${ambientProbe.refP10?.toFixed(3)}, p90 ${ambientProbe.refP90?.toFixed(3)}, ${ambientProbe.samples} muestras)`);
    } catch (e) {
      console.warn('[world] sonda de luz ambiente desactivada', e);
    }
  }
  // luces propias del mapa (interiores: bar, zaguanes, mercado, metro). Sin sombras, ≤ 12.
  const lights = new THREE.Group();
  lights.name = 'map-lights';
  for (const L of (data.lights || []).slice(0, 12)) {
    const pl = new THREE.PointLight(new THREE.Color(L.color[0], L.color[1], L.color[2]), L.intensity * S, L.distance, 2);
    pl.position.set(L.p[0], L.p[1], L.p[2]);
    pl.castShadow = false;
    lights.add(pl);
  }
  // Sin ninguna luz en el mapa, los sombreadores se compilaban sin luces puntuales, y al desplegar, con las de los fogonazos en la
  // escena, había que volver a compilarlos todos. Con una apagada desde el principio salen ya con ellas.
  if (!lights.children.length) lights.add(new THREE.PointLight(0x000000, 0, 1, 2));
  root.add(lights);

  const luces = look.luz && LUCES['./luces.js'] ? (await LUCES['./luces.js']()).creaLuces(engine, root, data, { sky, S, luz: look.luz }) : null;
  const siluetas = sky.csm?.setSiluetas ? new ShadowProxies() : null; // de noche no hay sol
  const sueltos = new ObjetosSueltos(engine, data.props || []); // lo que se cae y se rompe: antes que las piezas
  puesto.push(() => { sueltos.dispose(); engine.antesDeDibujar.delete('descarte'); lightGrid?.dispose(); ambientProbe?.dispose(); });
  const kit = await loadKitProps(engine, root, data.props || [], { envDiffuse: lib.u.envDiffuseProps, arboles: data.arboles, hojasSinAO: look.hojasSinAO, sol: sky.sunDir, zona: data.play, escalaLuz: S, farol: S * (LUZ.emision ?? 1) * (look.noche ?? 0), siluetas, sueltos });
  const gp = buildGameplay(engine, root, data);
  gp.ponNav(kit.navMesh);

  const mar = data.mar && MAR['./sea.js'] ? (await MAR['./sea.js']()).creaMar(engine, data.mar, sky, { play: data.play, escala: S }) : null;
  if (mar) root.add(mar.mesh);

  // lo quieto y opaco, fundido para los mapas de sombra (con la malla entera: después se trocea)
  const vivos = [];
  if (siluetas) {
    for (const mesh of meshes) {
      if (!mesh.castShadow) continue;
      if (mesh.userData.backdrop || !esSilueta(mesh.material)) vivos.push(mesh);
      else siluetas.nivel.anade(mesh.geometry, mesh.material, null);
    }
    siluetas.construye();
    root.add(siluetas.group);
  }

  // mallas grandes, en trozos: la física, la navmesh y la sonda de luz siguen con la malla entera, esto es solo lo que se dibuja
  const troceadas = [];
  for (const mesh of meshes) {
    if (mesh.userData.backdrop || mesh.userData.mode === 'lm') continue;
    const trozos = splitMesh(mesh);
    if (!trozos) continue;
    troceadas.push({ mesh, trozos, parent: mesh.parent });
    mesh.parent.add(...trozos);
    mesh.removeFromParent();
    for (const t of trozos) t.updateMatrixWorld(true);
  }
  if (siluetas) { // las que quedan sueltas, con sus trozos
    const de = new Map(troceadas.map((t) => [t.mesh, t.trozos]));
    siluetas.aparta(level, vivos.flatMap((m) => de.get(m) || [m]));
    sky.csm.setSiluetas(siluetas);
  }
  // lo que no se ve desde donde está la cámara no se manda dibujar
  const descarte = new Descarte(engine), enTrozos = new Map(troceadas.map((t) => [t.mesh, t.trozos]));
  descarte.ponNivel(meshes.flatMap((m) => enTrozos.get(m) || [m]));
  descarte.ponPiezas(kit.tandas);
  if (data.vistas) await descarte.cargaCeldas(MAPS + data.vistas.file, data.props || []).catch((e) => console.warn('[world] sin celdas de visibilidad:', e.message));
  engine.antesDeDibujar.set('descarte', (_r, camara) => descarte.antesDe(camara));
  if (sky.csm?.setCasters) {
    const caja = new THREE.Box3();
    root.traverse((o) => { if (o.isMesh && o.castShadow) caja.expandByObject(o); });
    // una casa suelta a 600 m estiraba la última capa a kilómetro y medio, con puntos de 1,5 m en Baja, y los árboles de las laderas se
    // quedaban sin sombra: a más de 150 m de la zona de juego no se proyecta (los árboles de ahí la llevan tendida, impostors.js)
    const zp = data.play, M = 150;
    if (zp) caja.intersect(new THREE.Box3(new THREE.Vector3(zp.x0 - M, -Infinity, zp.z0 - M), new THREE.Vector3(zp.x1 + M, Infinity, zp.z1 + M)));
    sky.csm.setCasters(caja);
  }

  // Nada de esto se mueve: con matrixAutoUpdate three volvía a componer la matriz de cada pieza en cada fotograma.
  root.updateMatrixWorld(true);
  root.traverse((o) => { if (!o.isLight && !o.isCamera && !o.isBone) o.matrixAutoUpdate = false; });

  // ---------------- cámaras de menú
  const v = (a) => new THREE.Vector3(a[0], a[1], a[2]);
  const menuCameras = (data.menuCameras || []).map((c) => ({ from: v(c.frm), to: v(c.to), target: v(c.target) }));

  // audio posicional (docs/requests/audio.md): emisores en bucle y volúmenes de interior
  const audio = data.audio || {};
  const audioEmitters = (audio.emitters || []).map((e) => ({
    sound: e.sound,
    position: new THREE.Vector3(e.p[0], e.p[1], e.p[2]),
    volume: e.volume ?? 1,
    ...(e.radius ? { radius: e.radius } : {}),
  }));
  const indoorVolumes = (audio.indoor || []).map((b) => new THREE.Box3(v(b.min || b), v(b.max || b.slice(3)))); // [x0, y0, z0, x1, y1, z1] o { min, max }
  // zonas de reflexión (docs/requests/world.md): salas interiores + tramos de calle / plazas, con punto de captura
  const rooms = (data.rooms || []).map((r) => ({
    id: r.id,
    kind: r.kind,
    box: new THREE.Box3(v(r.min), v(r.max)),
    probe: v(r.probe),
    openings: (r.openings || []).map(v), // huecos de paso (puertas, arcos) para el audio: centro a 1,2 m
  }));

  // ajuste en caliente de la exposición (desarrollo): ?expo=1&aeref=0.2&aestr=0.4&aemin=0.7&aemax=1.6
  const qsx = new URLSearchParams(globalThis.location?.search || '');
  const qn = (k, d) => (qsx.has(k) && Number.isFinite(Number(qsx.get(k))) ? Number(qsx.get(k)) : d);
  for (const L of kit.group.userData.plantas) {
    if (!PIEZAS_TELA.test(L.items[0].id)) continue;
    for (const o of L.sets[1]) {
      const m = new THREE.InstancedMesh(o.geometry, undefined, L.matrices.length);
      L.matrices.forEach((q, i) => m.setMatrixAt(i, new THREE.Matrix4().multiplyMatrices(q, o.userData.local)));
      telas.addMesh(m, { solid: false });
      m.dispose();
    }
  }
  telas.finalize();

  const world = {
    id,
    name: mapInfo(id).name || data.name,
    look,
    root,
    sun: sky.sun,
    environment: scene.environment,
    spawnPoints: gp.spawnPoints,
    navMeshSources: gp.navMeshSources,
    coverPoints: gp.coverPoints,
    hotspots: gp.hotspots, // sitios por los que pasa la partida: [{ position, w }] (BotManager.js)
    bounds: gp.bounds,
    poly: gp.poly, // contorno de la zona de juego [[x, z], …] o null
    dentro: gp.dentro,
    nav: data.nav ? { url: MAPS + data.nav.file, firma: data.nav.firma } : null, // malla de navegación ya hecha (src/ai/nav/NavSystem.js)
    minimap: gp.minimap,
    menuCameras,
    audioEmitters,
    indoorVolumes,
    rooms,
    charcos: data.charcos || null, // [x, y, z, rx, rz, giro, cuánto moja]: pisadas y balas en el agua (EventRouter.js)
    ambientProbe,
    lightGrid,
    descarte,
    materials: lib,
    sky,
    // escala absoluta de la luz de la escena (sol, cielo, IBL, luz horneada, luces del mapa): efectos emisivos
    // calibrados para una escena de escala 1 pueden multiplicar su intensidad por este valor
    sceneScale: S,
    postFX: {
      // luz indirecta horneada (lightmaps + luz por vértice): el pipeline usa GTAO en vez de SSGI en Ultra
      bakedGI: lightmaps.length > 0,
      toneMapping: 'aces',
      exposure: qn('expo', 0.85),
      // autoexposición propia del mapa: algo más fuerte que la de serie, la sombra profunda (calles estrechas,
      // interiores) se levanta más sin quemar las fachadas al sol
      autoExposure: { refLum: qn('aeref', 0.22), strength: qn('aestr', 0.42), min: qn('aemin', 0.65), max: qn('aemax', 1.7) },
      contrast: 1.08,
      saturation: 1.08,
      vignette: 0.28,
      grain: 0.018,
      aoStrength: 1.0,
      giStrength: 1.0,
      shadowTint: [0.92, 0.97, 1.08],
      highlightTint: [1.06, 1.0, 0.92],
      // el umbral deja fuera las paredes blancas al sol (~2·S): el velo que les añadía lavaba letras y sombras
      bloom: { strength: qn('bloom', 0.05), radius: 0.45, threshold: qn('bloomth', 3.4) * S },
      ...look.postFX,
    },
    piezas: kit,
    sueltos,
    depositos: (data.props || []).filter((p) => FICHAS[p.id]?.chorro), // si los perforan sale agua
    /** Con la malla de colisión hecha (main.loadWorld). */
    conColision() { sueltos.prepara(kit); },
    telas,
    mar, // el mar del mapa (sea.js) o null
    surfaceAt(point) {
      return gp.surfaceAt(point);
    },
    update(dt) {
      sueltos.update(dt); // antes que las piezas: lo que se duerma se dibuja ya entre las quietas
      kit.update(dt, engine.camera);
      gp.update?.(dt);
      luces?.update?.(dt);
      mar?.update(dt);
    },
    dispose() {
      engine.antesDeDibujar.delete('descarte');
      engine.camera.layers.enable(CAPA_TAPADO); // el mapa siguiente empieza viéndolo todo
      sky.dispose();
      root.removeFromParent();
      lib.dispose();
      siluetas?.dispose();
      sueltos.dispose();
      kit.dispose();
      telas.clear();
      luces?.dispose?.();
      mar?.dispose();
      level.traverse((o) => { if (o.isMesh) o.geometry.dispose(); });
      // el GLB se queda en caché para la próxima visita: con sus mallas enteras
      for (const { mesh, trozos, parent } of troceadas) {
        for (const t of trozos) t.removeFromParent();
        parent.add(mesh);
      }
      for (const t of lightmaps) t.dispose();
      ambientProbe?.dispose();
      lightGrid?.dispose();
      if (scene.environment === sky.envRT.texture) scene.environment = null;
      sky.envRT.dispose();
      scene.backgroundNode = null;
      scene.fogNode = null;
      // three guarda, con lo compilado de los soldados y las armas, algún objeto de este mapa: suelto, no arrastra a todos los demás
      const todos = [];
      root.traverse((o) => { if (o.children.length) todos.push(o); });
      for (const o of todos) o.clear();
    },
  };
  window.__BDB_WORLD = world;
  const tris = meshes.reduce((a, m) => a + (m.geometry.index ? m.geometry.index.count / 3 : m.geometry.attributes.position.count / 3), 0);
  console.info(`[world] ${id} cargado en ${(performance.now() - t0).toFixed(0)} ms: ${meshes.length} mallas, ${Math.round(tris / 1000)}k tris, ${lightmaps.length} lightmaps, ${kit.count} props del kit, ${(data.lights || []).length} luces`);
  return world;
}
