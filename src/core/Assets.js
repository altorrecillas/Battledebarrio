// Carga de recursos con caché: glTF (meshopt/KTX2/Draco), texturas, HDR y JSON.
import * as THREE from 'three/webgpu';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { HDRLoader } from 'three/addons/loaders/HDRLoader.js';
import { EXRLoader } from 'three/addons/loaders/EXRLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';
import { TextureCompressor } from './TextureCompressor.js';

const BASE = import.meta.env.BASE_URL || '/';

export class Assets {
  constructor(renderer) {
    this.renderer = renderer;
    this.manager = new THREE.LoadingManager();
    this._cache = new Map();
    this._progressFns = [];
    this.loaded = 0;
    this.total = 0;

    this.manager.onProgress = (url, loaded, total) => {
      this.loaded = loaded;
      this.total = total;
      for (const fn of this._progressFns) fn(loaded, total, url);
    };

    this.ktx2 = new KTX2Loader(this.manager).setTranscoderPath(BASE + 'libs/basis/');
    try {
      this.ktx2.detectSupport(renderer);
    } catch (e) {
      console.warn('[assets] KTX2 detectSupport falló', e);
    }
    this.draco = new DRACOLoader(this.manager).setDecoderPath(BASE + 'libs/draco/');
    this.gltfLoader = new GLTFLoader(this.manager)
      .setKTX2Loader(this.ktx2)
      .setDRACOLoader(this.draco)
      .setMeshoptDecoder(MeshoptDecoder);
    this.textureLoader = new THREE.TextureLoader(this.manager);
    this.hdrLoader = new HDRLoader(this.manager);
    this.exrLoader = new EXRLoader(this.manager);
    this.fileLoader = new THREE.FileLoader(this.manager);
    this.maxAnisotropy = 8;
    this.compressor = new TextureCompressor(renderer);
    if (new URLSearchParams(globalThis.location?.search || '').get('bc') === '0') this.compressor.enabled = false;
  }

  onProgress(fn) {
    this._progressFns.push(fn);
    return () => {
      const i = this._progressFns.indexOf(fn);
      if (i !== -1) this._progressFns.splice(i, 1);
    };
  }

  _cached(key, factory) {
    if (this._cache.has(key)) return this._cache.get(key);
    const p = factory().catch((e) => {
      this._cache.delete(key);
      throw e;
    });
    this._cache.set(key, p);
    return p;
  }

  /** Carga un glTF/GLB (cacheado). Devuelve el objeto gltf original: clónalo si lo vas a instanciar varias veces. */
  gltf(url) {
    return this._cached('gltf:' + url, async () => {
      const gltf = await this.gltfLoader.loadAsync(url);
      this._anisoGltf(gltf);
      await this._compressGltf(gltf);
      return gltf;
    });
  }

  /**
   * GLTFLoader deja las texturas con anisotropía 1: coches, armas y props se emborronaban en cuanto se miraban
   * de lado (el capó, la corredera del arma). Se les aplica la del preset, como a las del mundo.
   */
  _anisoGltf(gltf) {
    const aniso = this.maxAnisotropy || 1;
    if (aniso <= 1) return;
    const seen = new Set();
    (gltf.scene || gltf).traverse?.((o) => {
      if (!o.material) return;
      for (const m of [].concat(o.material)) {
        if (!m || seen.has(m)) continue;
        seen.add(m);
        for (const k of Object.keys(m)) {
          const t = m[k];
          if (t && t.isTexture && !t.isRenderTargetTexture && (t.anisotropy ?? 1) < aniso) {
            t.anisotropy = aniso;
            t.needsUpdate = true;
          }
        }
      }
    });
  }

  /** BC7 para todo y BC5 para lo que solo se usa como mapa de normales (el material estándar lo reconoce por su formato). */
  async _compressGltf(gltf) {
    const use = new Map(); // textura → ¿solo normales?
    (gltf.scene || gltf).traverse?.((o) => {
      for (const m of [].concat(o.material || [])) for (const k of Object.keys(m)) {
        const t = m[k];
        if (t?.isTexture && !t.isRenderTargetTexture) use.set(t, k === 'normalMap' && m.normalMapType === THREE.TangentSpaceNormalMap && use.get(t) !== false);
      }
    });
    const images = [...new Set([...use.keys()].map((t) => t.image))];
    await Promise.all([...use].map(([t, normal]) => this.compressor.compress(t, { normal })));
    const kept = new Set([...use.keys()].map((t) => t.image));
    for (const im of images) if (im?.close && !kept.has(im)) im.close(); // el mapa de bits decodificado ya no hace falta
  }

  /** Clona una escena glTF respetando skinning. */
  cloneGltf(gltf) {
    return SkeletonUtils.clone(gltf.scene || gltf);
  }

  /**
   * Textura cacheada. normal: es un mapa de normales (BC5: léelo con `normalTexel`). raw: sin comprimir, para datos que no
   * admiten error de bloque (lightmaps, máscaras de desgaste) o de los que alguien lee los píxeles.
   */
  texture(url, { srgb = true, repeat = null, anisotropy = null, flipY = true, wrap = THREE.RepeatWrapping, normal = false, raw = false } = {}) {
    const key = `tex:${url}:${srgb}:${flipY}`;
    return this._cached(key, async () => {
      const tex = url.endsWith('.ktx2') ? await this.ktx2.loadAsync(url) : await this.textureLoader.loadAsync(url);
      tex.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
      if (!url.endsWith('.ktx2')) tex.flipY = flipY;
      tex.wrapS = tex.wrapT = wrap;
      tex.anisotropy = anisotropy ?? this.maxAnisotropy;
      if (repeat) tex.repeat.set(repeat[0], repeat[1]);
      tex.needsUpdate = true;
      if (!raw) await this.compressor.compress(tex, { normal });
      return tex;
    });
  }

  hdr(url) {
    return this._cached('hdr:' + url, async () => {
      const loader = url.endsWith('.exr') ? this.exrLoader : this.hdrLoader;
      const tex = await loader.loadAsync(url);
      tex.mapping = THREE.EquirectangularReflectionMapping;
      return tex;
    });
  }

  json(url) {
    return this._cached('json:' + url, async () => {
      const res = await fetch(url);
      if (!res.ok) throw new Error(`HTTP ${res.status} al cargar ${url}`);
      return res.json();
    });
  }

  async exists(url) {
    try {
      const res = await fetch(url, { method: 'HEAD' });
      // Vite devuelve index.html (200, text/html) para rutas inexistentes: comprobar el tipo
      const type = res.headers.get('content-type') || '';
      return res.ok && !type.includes('text/html');
    } catch (e) {
      return false;
    }
  }

  dispose() {
    this.compressor.dispose();
    this.ktx2.dispose();
    this.draco.dispose();
    this._cache.clear();
  }
}
