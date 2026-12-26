// Recursos de los soldados: cuerpo, uniforme y equipo propios (tools/characters/unir.sh, docs/assets/CHARACTERS.md):
//   public/assets/characters/soldado.glb             esqueleto (92 huesos) + uniforme + botas + 6 cabezas con pelo y manos + piezas de equipo,
//                                                    cada malla con _LOD1 y _LOD2 (el pelo, solo en LOD0)
//   public/assets/characters/soldado.json            ficha: variantes, huesos que cuelgan, puntos de referencia y datos de la tela
//   public/assets/characters/movimiento.bdm          base de capturas del motor de movimiento (motion/, docs/assets/MOVIMIENTO.md)
//   public/assets/characters/soldier_hr_anims.glb    30 clips: muertes sin muñeco articulado y respaldo si falta la base de capturas
//   public/assets/characters/tex/*.webp              7 atlas propios por bando: 4 del cuerpo y 3 del equipo (5 son comunes a los dos bandos)
// Cada variante (bando + cara + equipo) se funde en 2 mallas con esqueleto → 2 llamadas de dibujo por soldado:
//   cuerpo: Outfit + Boots + Head_fX + Hands_fX + Hair_fX   ·   equipo: piezas G_*
// Las geometrías fundidas (3 LOD) se comparten entre los bots de la variante; los materiales se clonan por soldado con ownMaterial (ambient.js) y
// comparten texturas y programa de sombreado.
import * as THREE from 'three/webgpu';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { ownMaterial } from './ambient.js';
import { materialEquipo } from './equipoMaterial.js';
import { conectaPiel, MaterialSoldado } from './pielMaterial.js';
import { nodosTela, instalaFlexion, completaTela, entrelazaTela, telaDosCaras } from './telaMaterial.js';

const BASE = import.meta.env.BASE_URL || '/';
export const CHAR_DIR = `${BASE}assets/characters/`;
const MODELO = 'soldado';
const CLIPS = 'soldier_hr_anims';
const TEX = {
  uniforme: 'tex/uniforme_{team}.webp', cabezas: 'tex/cabezas.webp', cuerpoN: 'tex/cuerpo_normal.webp', cuerpoORM: 'tex/cuerpo_orm.webp',
  equipo: 'tex/equipo_{team}.webp', equipoN: 'tex/equipo_normal.webp', equipoORM: 'tex/equipo_orm.webp',
};
// Aclarado por bando (1 = tal como está pintado). Los dos trajes se pintan ya con la claridad que tienen que dar en el juego (BANDOS en
// tools/characters/tex_uniforme.py, COLOR en hs_equipo_texturas.py): es media diferencia entre los bandos y no se toca por separado.
const LUZ = { A: { uniforme: 1, equipo: 1 }, B: { uniforme: 1, equipo: 1 } };
const ATRIBUTOS = ['position', 'normal', 'uv', 'skinIndex', 'skinWeight', '_delta', '_flex', 'tangent'];
const LOWER_RE = /^(root|pelvis|thigh_|calf_|foot_|ball_)/;
export const LOD_LEVELS = 3;

// Variantes: cara + piezas de equipo. Las piezas mandan desde la ficha (hs_equipo.py → equipo.json → soldado.json).
const v = (id, face) => ({ id, face, tone: face, pieces: [] });
export const VARIANTS = {
  A: [v('lobos_asalto', 'f1'), v('lobos_operador', 'f4'), v('lobos_fusilero', 'f2')],
  B: [v('cuervos_asalto', 'f5'), v('cuervos_operador', 'f3'), v('cuervos_fusilero', 'f6')],
};
VARIANTS.FFA = [...VARIANTS.A, ...VARIANTS.B];

export class SoldierAssets {
  constructor(engine) {
    this.engine = engine;
    this.ready = false;
    this._geo = new Map(); // `${variantId}:${lod}` → { body, gear, tris }
    this._mats = new Map(); // bando → Promise<{ body, gear }>
    this._tex = new Map(); // url → Promise<Texture>
    this._loading = null;
  }

  load() {
    this._loading ??= this._load().catch((e) => { this._loading = null; throw e; }); // si ha fallado (la red), la próxima vez se vuelve a pedir
    return this._loading;
  }

  async _load() {
    const A = this.engine.assets;
    const [gltf, anim, meta, man] = await Promise.all([
      A.gltf(`${CHAR_DIR}${MODELO}.glb`),
      A.gltf(`${CHAR_DIR}${CLIPS}.glb`),
      A.json(`${CHAR_DIR}${CLIPS}.json`),
      A.json(`${CHAR_DIR}${MODELO}.json`),
    ]);
    this.gltf = gltf;
    this.manifest = man;
    this.animMeta = meta.clips || {};
    for (const x of VARIANTS.FFA) x.pieces = man.variantes[x.id];
    gltf.scene.updateMatrixWorld(true);
    this.pieces = new Map();
    gltf.scene.traverse((o) => {
      if (o.isSkinnedMesh) this.pieces.set(o.name, o);
    });
    const bodySrc = this.pieces.get('Outfit');
    const gearSrc = this.pieces.get('G_PlateFront');
    if (!bodySrc || !gearSrc) throw new Error(`${MODELO}.glb sin Outfit / G_PlateFront`);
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
        // three calcularía la esfera con los huesos en cada pose; con esta, fija, cabe cualquiera y no se dibuja a quien está fuera del
        // encuadre (ni en las capas de sombra en las que no cae)
        o.frustumCulled = true;
        o.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 0.95, 0), 2);
        o.castShadow = o.userData.sombraCerca = true; // setLod la quita de lejos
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

  /** Malla de una pieza lista para fundir: todos los atributos de ATRIBUTOS, sueltos y del mismo tipo en todas las piezas. */
  _pieza(nombre, lod, inv) {
    const m = this.pieces.get(lod ? `${nombre}_LOD${lod}` : nombre);
    if (!m?.geometry.attributes.uv) return null;
    const src = m.geometry, geo = new THREE.BufferGeometry();
    geo.setIndex(src.index);
    for (const n of ATRIBUTOS) {
      const a = src.attributes[n];
      if (!a) continue;
      const k = n === 'normal' ? 3 : a.itemSize;
      if (n === 'skinIndex' || (n === 'skinWeight' && !a.isInterleavedBufferAttribute)) { geo.setAttribute(n, a); continue; }
      const f = new Float32Array(a.count * k);
      for (let i = 0; i < a.count; i++) for (let c = 0; c < k; c++) f[i * k + c] = a.getComponent(i, c);
      geo.setAttribute(n, new THREE.BufferAttribute(f, k));
    }
    const mtx = new THREE.Matrix4().multiplyMatrices(inv, m.bindMatrix);
    if (!esIdentidad(mtx)) geo.applyMatrix4(mtx);
    return completaTela(geo);
  }

  _merge(nombres, lod, tpl) {
    const list = nombres.map((n) => this._pieza(n, lod, tpl.bindMatrixInverse)).filter(Boolean);
    const g = entrelazaTela(mergeGeometries(list, false));
    g.computeBoundingSphere();
    return g;
  }

  /** Geometrías fundidas (guardadas) de una variante; lod 0 (~62k triángulos), 1 (~13k), 2 (~3k). */
  geometry(variant, lod = 0) {
    const key = `${variant.id}:${lod}`;
    let g = this._geo.get(key);
    if (g) return g;
    const f = variant.face;
    const body = this._merge(['Outfit', 'Boots', `Head_${f}`, `Hands_${f}`, ...(lod ? [] : [`Hair_${f}`])], lod, this.bodySrc);
    const gear = this._merge(variant.pieces, lod, this.gearSrc);
    const tri = (x) => (x.index ? x.index.count / 3 : 0);
    g = { body, gear, tris: tri(body) + tri(gear) };
    this._geo.set(key, g);
    return g;
  }

  /** Sube a la gráfica los tres niveles de todas las variantes en uso: si no, cada uno se subía al cruzar su distancia, en plena partida. */
  subeTodo() {
    for (const g of this._geo.values()) { this.engine.subeGeometria(g.body); this.engine.subeGeometria(g.gear); }
  }

  _texture(file, srgb, normal = false) {
    const url = CHAR_DIR + file;
    let p = this._tex.get(url);
    if (!p) {
      // la anisotropía del preset la pone Assets.texture (maxAnisotropy)
      p = this.engine.assets.texture(url, { srgb, flipY: false, normal });
      this._tex.set(url, p);
      p.catch(() => this._tex.delete(url));
    }
    return p;
  }

  /**
   * Materiales compartidos por bando (los clona cada soldado). El cuerpo lee 4 texturas (uniforme, cabezas y los atlas [uniforme | cabezas] de normal
   * y ORM) y el equipo 3: con las 12 que pone el motor, el cuerpo llega justo a las 16 de WebGPU.
   */
  materials(team) {
    const t = team === 'B' ? 'B' : 'A';
    let p = this._mats.get(t);
    if (p) return p;
    p = (async () => {
      instalaFlexion(); // los pliegues siguen a la postura: antes de compilar ningún material
      const [uniforme, cabeza, bodyN, bodyORM, color, normal, orm] = await Promise.all([
        this._texture(TEX.uniforme.replace('{team}', t), true),
        this._texture(TEX.cabezas, true),
        this._texture(TEX.cuerpoN, false, true),
        this._texture(TEX.cuerpoORM, false),
        this._texture(TEX.equipo.replace('{team}', t), true),
        this._texture(TEX.equipoN, false, true),
        this._texture(TEX.equipoORM, false),
      ]);
      const body = telaDosCaras(conectaPiel(new MaterialSoldado(), { cabeza, bodyN, bodyORM }, nodosTela({ uniforme, bodyN, bodyORM }, { ...this.manifest.tela, luz: LUZ[t].uniforme })));
      body.name = `M_SoldierBody_${t}`;
      const gear = materialEquipo({ color, normal, orm }, `M_SoldierGear_${t}`, LUZ[t].equipo);
      return { body, gear };
    })();
    this._mats.set(t, p);
    p.catch(() => this._mats.delete(t));
    return p;
  }

  /** Crea una instancia (esqueleto propio, geometría y materiales compartidos). */
  async instantiate(variant, team) {
    await this.load();
    const geos = [];
    for (let l = 0; l < LOD_LEVELS; l++) geos.push(this.geometry(variant, l));
    const shared = await this.materials(team);
    // materiales propios de cada soldado: su IBL se escala con la luz ambiente del sitio (ambient.js)
    const mats = { body: ownMaterial(shared.body, this.engine.scene), gear: ownMaterial(shared.gear, this.engine.scene) };
    const model = SkeletonUtils.clone(this.template);
    let body = null;
    let gear = null;
    model.traverse((o) => {
      if (o.name === 'SoldierBody') body = o;
      else if (o.name === 'SoldierGear') gear = o;
    });
    // las dos mallas salen de la misma piel del GLB: un solo esqueleto (matrices y textura de huesos, una vez por soldado)
    if (gear.skeleton.bones.length === body.skeleton.bones.length) gear.bind(body.skeleton, gear.bindMatrix);
    body.geometry = geos[0].body;
    body.material = mats.body;
    gear.geometry = geos[0].gear;
    gear.material = mats.gear;
    const bones = {};
    model.traverse((o) => {
      if (o.isBone) bones[o.name] = o;
    });
    // De los huesos no cuelga nada que dibujar, pero three los recorría uno a uno (92 por soldado) en cada pase del fotograma:
    // con la raíz invisible se los salta. La piel no lo nota: sus matrices las calcula updateMatrixWorld, que no mira `visible`.
    for (const o of Object.values(bones)) if (!o.parent?.isBone) {
      let solos = true;
      o.traverse((h) => { solos &&= h.isBone === true; });
      if (solos) o.visible = false;
    }
    return { model, body, gear, bones, skeleton: body.skeleton, geos, mats: [mats.body, mats.gear] };
  }
}

function esIdentidad(m) {
  const e = m.elements;
  const id = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
  for (let i = 0; i < 16; i++) if (Math.abs(e[i] - id[i]) > 1e-5) return false;
  return true;
}
