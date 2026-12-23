// Recursos de los soldados realistas: base humana MakeHuman (CC0) con esqueleto MPFB2 «game engine» (CC0),
// construida por tools/characters/blender/build_human.py:
//   public/assets/characters/soldier_hr.glb          esqueleto + uniforme + botas + 6 cabezas (caras) + ojos/cejas/
//                                                    pestañas por cara + todas las piezas de equipo, con _LOD1/_LOD2
//   public/assets/characters/soldier_hr_anims.glb    30 clips de Mesh2Motion (CC0) redirigidos a ese esqueleto
//   public/assets/characters/tex/*.webp              atlas de uniforme (por bando), caras, equipo (por bando)
// Cada variante (bando + cara + equipo) se fusiona en 2 mallas con skinning → 2 draw calls por soldado:
//   cuerpo (opaco): Outfit + Boots + Head_fX   · equipo (alpha test): piezas G_* + Eyes/Brows/Lashes_fX
// Las geometrías fusionadas (3 LOD) se comparten entre los bots de la variante; los materiales se clonan por
// soldado con ownMaterial (ambient.js) y comparten texturas y programa de sombreado.
import * as THREE from 'three/webgpu';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { ownMaterial } from './ambient.js';
import { makeBodyMaterial, makeGearMaterial } from './soldierMaterials.js';

const BASE = import.meta.env.BASE_URL || '/';
export const CHAR_DIR = `${BASE}assets/characters/`;
const MODEL = 'soldier_hr';
const KEEP_ATTRS = ['position', 'normal', 'uv', 'skinIndex', 'skinWeight'];
const LOWER_RE = /^(root|pelvis|thigh_|calf_|foot_|ball_)/;
export const LOD_LEVELS = 3;

// Variantes (deben coincidir con VARIANTS de build_human.py): cara + piezas de equipo
const CORE = ['G_PlateFront', 'G_PlateBack', 'G_Cummerbund', 'G_Straps', 'G_Belt', 'G_Armband', 'G_Collar'];
export const VARIANTS = {
  A: [
    { id: 'lobos_asalto', face: 'f1', pieces: [...CORE, 'G_Holster', 'G_LegStraps', 'G_KneePads', 'G_Radio', 'G_Helmet', 'G_HeadsetH', 'G_CargoL'] },
    { id: 'lobos_operador', face: 'f4', pieces: [...CORE, 'G_Holster', 'G_LegStraps', 'G_KneePads', 'G_Cap', 'G_Headset', 'G_CargoL'] },
    { id: 'lobos_fusilero', face: 'f2', pieces: [...CORE, 'G_KneePads', 'G_CargoL', 'G_CargoR', 'G_Helmet', 'G_HeadsetH', 'G_GaiterDown', 'G_Pack'] },
  ],
  B: [
    { id: 'cuervos_asalto', face: 'f5', pieces: [...CORE, 'G_Holster', 'G_LegStraps', 'G_KneePads', 'G_CargoL', 'G_Helmet', 'G_Gaiter', 'G_Glasses', 'G_Pack'] },
    { id: 'cuervos_operador', face: 'f3', pieces: [...CORE, 'G_KneePads', 'G_CargoL', 'G_CargoR', 'G_Cap', 'G_Headset', 'G_GaiterDown', 'G_Radio'] },
    { id: 'cuervos_fusilero', face: 'f6', pieces: [...CORE, 'G_Holster', 'G_LegStraps', 'G_KneePads', 'G_Helmet', 'G_HeadsetH', 'G_Balaclava', 'G_CargoL'] },
  ],
};
for (const list of [VARIANTS.A, VARIANTS.B]) for (const v of list) v.tone = v.face; // compatibilidad (antes: tono de piel)
VARIANTS.FFA = [...VARIANTS.A, ...VARIANTS.B];

export class SoldierAssets {
  constructor(engine) {
    this.engine = engine;
    this.ready = false;
    this._geo = new Map(); // `${variantId}:${lod}` → { body, gear, tris }
    this._mats = new Map(); // `${team}:${face}` → Promise<{ body, gear }>
    this._tex = new Map(); // url → Promise<Texture>
    this._loading = null;
  }

  load() {
    if (!this._loading) this._loading = this._load();
    return this._loading;
  }

  async _load() {
    const A = this.engine.assets;
    const [gltf, anim, meta, man] = await Promise.all([
      A.gltf(`${CHAR_DIR}${MODEL}.glb`),
      A.gltf(`${CHAR_DIR}${MODEL}_anims.glb`),
      A.json(`${CHAR_DIR}${MODEL}_anims.json`),
      A.json(`${CHAR_DIR}${MODEL}_manifest.json`),
    ]);
    this.gltf = gltf;
    this.manifest = man;
    this.animMeta = meta.clips || {};
    gltf.scene.updateMatrixWorld(true);
    this.pieces = new Map();
    gltf.scene.traverse((o) => {
      if (o.isSkinnedMesh) this.pieces.set(o.name, o);
    });
    const bodySrc = this.pieces.get('Outfit');
    const gearSrc = this.pieces.get('G_PlateFront');
    if (!bodySrc || !gearSrc) throw new Error(`${MODEL}.glb sin Outfit / G_PlateFront`);
    this.bodySrc = bodySrc;
    this.gearSrc = gearSrc;

    // Plantilla: esqueleto + 2 mallas (cuerpo / equipo) cuyos datos se sustituyen por los de la variante
    const tpl = SkeletonUtils.clone(gltf.scene);
    const keep = new Set([bodySrc.name, gearSrc.name]);
    const drop = [];
    tpl.traverse((o) => {
      if ((o.isSkinnedMesh || o.isMesh) && !keep.has(o.name)) drop.push(o);
    });
    for (const o of drop) o.removeFromParent();
    tpl.traverse((o) => {
      if (o.isSkinnedMesh) {
        o.name = o.name === bodySrc.name ? 'SoldierBody' : 'SoldierGear';
        o.frustumCulled = false;
        o.castShadow = true;
        o.receiveShadow = true;
      }
    });
    this.template = tpl;

    // Clips: completos + capas inferior / superior
    this.clips = {};
    for (const c of anim.animations) {
      const full = c.clone();
      // traslaciones de los huesos (salvo la pelvis) y escalas sobran
      full.tracks = full.tracks.filter((t) => {
        if (t.name.endsWith('.scale')) return false;
        if (t.name.endsWith('.position') && !t.name.startsWith('pelvis.')) return false;
        return true;
      });
      const lower = new THREE.AnimationClip(c.name + '__lo', c.duration, full.tracks.filter((t) => LOWER_RE.test(t.name)));
      const upper = new THREE.AnimationClip(c.name + '__up', c.duration, full.tracks.filter((t) => !LOWER_RE.test(t.name)));
      this.clips[c.name] = { full, lower, upper, meta: this.animMeta[c.name] || { duration: c.duration } };
    }
    this.ready = true;
    return this;
  }

  variantsFor(team) {
    return VARIANTS[team] || VARIANTS.FFA;
  }

  get hasLod() {
    return true;
  }

  _piece(name, lod) {
    return this.pieces.get(lod ? `${name}_LOD${lod}` : name) || null;
  }

  _merge(names, lod, tpl) {
    const inv = tpl.bindMatrixInverse;
    const list = [];
    for (const n of names) {
      const m = this._piece(n, lod);
      if (!m) continue;
      const geo = m.geometry.clone();
      for (const k of Object.keys(geo.attributes)) if (!KEEP_ATTRS.includes(k)) geo.deleteAttribute(k);
      if (!geo.attributes.uv) continue;
      const mtx = new THREE.Matrix4().multiplyMatrices(inv, m.bindMatrix);
      if (!isIdentity(mtx)) geo.applyMatrix4(mtx);
      if (!geo.index) geo.setIndex([...Array(geo.attributes.position.count).keys()]);
      list.push(geo);
    }
    const g = list.length ? mergeGeometries(unifyAttrTypes(list), false) : new THREE.BufferGeometry();
    g.computeBoundingSphere();
    return g;
  }

  /** Geometrías fusionadas (cacheadas) de una variante; lod 0 (~40k tris), 1 (~11k), 2 (~3k). */
  geometry(variant, lod = 0) {
    const key = `${variant.id}:${lod}`;
    let g = this._geo.get(key);
    if (g) return g;
    const f = variant.face;
    const body = this._merge(['Outfit', 'Boots', `Head_${f}`], lod, this.bodySrc);
    const gear = this._merge([...variant.pieces, `Eyes_${f}`, `Brows_${f}`, `Lashes_${f}`], lod, this.gearSrc);
    const tri = (x) => (x.index ? x.index.count / 3 : 0);
    g = { body, gear, tris: tri(body) + tri(gear) };
    this._geo.set(key, g);
    return g;
  }

  _texture(file, srgb, normal = false) {
    const url = CHAR_DIR + file;
    let p = this._tex.get(url);
    if (!p) {
      // la anisotropía del preset la pone Assets.texture (maxAnisotropy)
      p = this.engine.assets.texture(url, { srgb, flipY: false, normal });
      this._tex.set(url, p);
    }
    return p;
  }

  /** Materiales compartidos por bando y cara (los clona cada soldado). */
  materials(team, face = 'f1') {
    const t = team === 'B' ? 'B' : 'A';
    const key = `${t}:${face}`;
    let p = this._mats.get(key);
    if (p) return p;
    const T = this.manifest.textures;
    const sub = (s) => s.replace('{team}', t).replace('{face}', face);
    p = (async () => {
      // body_normal / body_orm: uniforme + cabeza en una textura (4 texturas propias en el cuerpo en vez de 6)
      const merged = !!(T.body_normal && T.body_orm);
      const [uniform, uniformN, uniformORM, head, headN, headORM, gColor, gN, gORM, bodyN, bodyORM] = await Promise.all([
        this._texture(sub(T.uniform), true),
        merged ? null : this._texture(T.uniform_normal, false, true),
        merged ? null : this._texture(T.uniform_orm, false),
        this._texture(sub(T.head), true),
        merged ? null : this._texture(T.head_normal, false, true),
        merged ? null : this._texture(T.head_orm, false),
        this._texture(sub(T.gear), true),
        this._texture(T.gear_normal, false, true),
        this._texture(T.gear_orm, false),
        merged ? this._texture(T.body_normal, false, true) : null,
        merged ? this._texture(T.body_orm, false) : null,
      ]);
      const body = makeBodyMaterial(bodyN ? { uniform, head, bodyN, bodyORM } : { uniform, uniformN, uniformORM, head, headN, headORM },
        `M_SoldierBody_${t}_${face}`);
      const gear = makeGearMaterial({ color: gColor, normal: gN, orm: gORM }, `M_SoldierGear_${t}`);
      return { body, gear };
    })();
    this._mats.set(key, p);
    return p;
  }

  /** Crea una instancia (esqueleto propio, geometría y materiales compartidos). */
  async instantiate(variant, team) {
    await this.load();
    const geos = [];
    for (let l = 0; l < LOD_LEVELS; l++) geos.push(this.geometry(variant, l));
    const shared = await this.materials(team, variant.face);
    // materiales propios de cada soldado: su IBL se escala con la luz ambiente del sitio (ambient.js)
    const mats = { body: ownMaterial(shared.body, this.engine.scene), gear: ownMaterial(shared.gear, this.engine.scene) };
    const model = SkeletonUtils.clone(this.template);
    let body = null;
    let gear = null;
    model.traverse((o) => {
      if (o.name === 'SoldierBody') body = o;
      else if (o.name === 'SoldierGear') gear = o;
    });
    body.geometry = geos[0].body;
    body.material = mats.body;
    gear.geometry = geos[0].gear;
    gear.material = mats.gear;
    const bones = {};
    model.traverse((o) => {
      if (o.isBone) bones[o.name] = o;
    });
    return { model, body, gear, bones, skeleton: body.skeleton, geos, mats: [mats.body, mats.gear] };
  }
}

function isIdentity(m) {
  const e = m.elements;
  const id = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
  for (let i = 0; i < 16; i++) if (Math.abs(e[i] - id[i]) > 1e-5) return false;
  return true;
}

function unifyAttrTypes(list) {
  // mergeGeometries exige el mismo tipo de array por atributo
  for (const name of KEEP_ATTRS) {
    const types = new Set(list.map((g) => g.attributes[name]?.array.constructor).filter(Boolean));
    if (types.size <= 1) continue;
    for (const g of list) {
      const a = g.attributes[name];
      if (!a || a.array.constructor === Float32Array) continue;
      const f = new Float32Array(a.count * a.itemSize);
      for (let i = 0; i < a.count; i++) for (let k = 0; k < a.itemSize; k++) f[i * a.itemSize + k] = a.getComponent(i, k);
      g.setAttribute(name, new THREE.BufferAttribute(f, a.itemSize, false));
    }
  }
  // solo los atributos presentes en todas
  const common = KEEP_ATTRS.filter((n) => list.every((g) => g.attributes[n]));
  for (const g of list) for (const k of Object.keys(g.attributes)) if (!common.includes(k)) g.deleteAttribute(k);
  return list;
}
