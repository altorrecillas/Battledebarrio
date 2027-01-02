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
import { descarga, publicado } from './descarga.js';

const BASE = import.meta.env.BASE_URL || '/';
// Descodificar la imagen fuera del hilo principal (createImageBitmap). Con <img> se descodificaba al subirla, parando el juego.
const BITMAP = typeof createImageBitmap === 'function' && !/^((?!chrome|android|crios).)*safari/i.test(globalThis.navigator?.userAgent || '');
const ES_ORM = /(^|[/_])orm[._]/; // oclusión, rugosidad y metal o altura, por el nombre del archivo

/** Huella de unos bytes: para reconocer la misma imagen metida en varios modelos. */
function huella(buf) {
  const n = buf.byteLength >> 2, w = new Uint32Array(buf, 0, n), t = new Uint8Array(buf, n * 4);
  let a = 0x811c9dc5, b = 0x9e3779b9;
  for (let i = 0; i < n; i++) { a = Math.imul(a ^ w[i], 0x01000193); b = Math.imul((b << 5 | b >>> 27) ^ w[i], 0x85ebca6b); }
  for (const x of t) a = Math.imul(a ^ x, 0x01000193);
  return `${buf.byteLength}:${(a >>> 0).toString(36)}:${(b >>> 0).toString(36)}`;
}

/** Para los cargadores de three que solo admiten una dirección: les da la de lo ya descargado. */
async function conCargador(cargador, url) {
  const u = URL.createObjectURL(await descarga(url, 'blob'));
  try { return await cargador.loadAsync(u); } finally { URL.revokeObjectURL(u); }
}

/** Cola: como mucho n trabajos a la vez, por orden de llegada. */
function cola(n) {
  const espera = [];
  let activos = 0;
  const sigue = () => { if (activos < n && espera.length) { activos++; espera.shift()(); } };
  return async (fn) => {
    await new Promise((r) => { espera.push(r); sigue(); });
    try { return await fn(); } finally { activos--; sigue(); }
  };
}

export class Assets {
  constructor(renderer) {
    this.renderer = renderer;
    this.manager = new THREE.LoadingManager();
    this._cache = new Map();
    this._progressFns = [];
    this.loaded = 0;
    this.total = 0;
    this.delMapa = { hechos: 0, pedidos: 0 }; // de esos, los del mapa (assets/env/…)
    this._iguales = new Map(); // imagen de un modelo → textura ya comprimida que la lleva
    this._mapa = 0; // cuántos mapas se han cargado (cambiaMapa)
    this._uso = new Map(); // recurso → último mapa que lo pidió

    // Se descarga todo a la vez, pero se descodifica y se comprime por turnos: una imagen de 4096 sin comprimir son 64 MB
    this._turnoModelo = cola(5);
    this._turnoImagen = cola(8);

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
      .setMeshoptDecoder(MeshoptDecoder)
      .register((parser) => ({ name: 'laminas', beforeRoot: () => this._traeLaminas(parser) }));
    this._laminas = new Map(); // imagen suelta que comparten varios modelos → dirección de lo ya descargado
    this.manager.setURLModifier((url) => this._laminas.get(url) ?? url);
    this.textureLoader = new THREE.TextureLoader(this.manager);
    this.hdrLoader = new HDRLoader(this.manager);
    this.exrLoader = new EXRLoader(this.manager);
    this.fileLoader = new THREE.FileLoader(this.manager);
    this.maxAnisotropy = 8;
    this.compressor = new TextureCompressor(renderer);
    const qs = new URLSearchParams(globalThis.location?.search || '');
    if (qs.get('bc') === '0') this.compressor.enabled = false;
    if (qs.get('texauto') === '0') this.compressor.ajusta = false;
    if (qs.get('bccpu') === '1') this.compressor.directo = false;
  }

  /** fn(hechos, pedidos): recursos listos para usar (descargados, descodificados y comprimidos) y pedidos hasta ahora. */
  onProgress(fn) {
    this._progressFns.push(fn);
    return () => {
      const i = this._progressFns.indexOf(fn);
      if (i !== -1) this._progressFns.splice(i, 1);
    };
  }

  _cached(key, factory) {
    this._uso.set(key, this._mapa);
    if (this._cache.has(key)) return this._cache.get(key);
    this.total++;
    const mapa = /assets\/env\//.test(key);
    if (mapa) this.delMapa.pedidos++;
    const p = factory().catch((e) => {
      this._cache.delete(key);
      throw e;
    }).finally(() => {
      this.loaded++;
      if (mapa) this.delMapa.hechos++;
      for (const fn of this._progressFns) fn(this.loaded, this.total);
    });
    this._cache.set(key, p);
    return p;
  }

  /** Lo que se pida desde ahora es de otro mapa. Al acabar de cargarlo, `sueltaAnterior`. */
  cambiaMapa() { this._mapa++; }

  /**
   * Suelta lo que pidieron los mapas anteriores (assets/env/…) y el de ahora no: texturas, modelos y datos. Sin esto, cada mapa que
   * se visitaba dejaba ocupados medio giga de la gráfica y otro medio de RAM hasta recargar la página.
   */
  async sueltaAnterior() {
    const texturas = (v) => {
      const s = new Set();
      if (v?.isTexture) s.add(v);
      v?.scene?.traverse((o) => { for (const m of [].concat(o.material || [])) for (const k in m) if (m[k]?.isTexture) s.add(m[k]); });
      return s;
    };
    const sobran = [], quedan = new Set();
    for (const [k, p] of [...this._cache]) {
      const v = await p.catch(() => null);
      if (/assets\/env\//.test(k) && this._uso.get(k) < this._mapa) sobran.push([k, v]);
      else for (const t of texturas(v)) quedan.add(t);
    }
    let n = 0;
    for (const [k, v] of sobran) {
      this._cache.delete(k);
      this._uso.delete(k);
      for (const t of texturas(v)) if (!quedan.has(t)) { t.dispose(); t.image?.close?.(); n++; }
      v?.scene?.traverse((o) => { o.geometry?.dispose(); });
    }
    for (const [url, u] of this._laminas) { URL.revokeObjectURL(u); this._cache.delete('lamina:' + url); } // las que hacían falta ya están en sus modelos
    this._laminas.clear();
    console.info(`[assets] del mapa anterior se sueltan ${sobran.length} recursos (${n} texturas)`);
  }

  /** Carga un glTF/GLB (cacheado). Devuelve el objeto gltf original: clónalo si lo vas a instanciar varias veces. */
  /** Modelo cacheado. indice: función que recibe el JSON del .glb nada más bajarlo, antes de leerlo; ese modelo no hace cola. */
  gltf(url, { indice = null } = {}) {
    return this._cached('gltf:' + url, async () => {
      const datos = await descarga(url);
      if (indice) try { indice(JSON.parse(new TextDecoder().decode(new Uint8Array(datos, 20, new DataView(datos).getUint32(12, true))))); } catch (e) { /* no es un .glb: se queda sin índice */ }
      return (indice ? (f) => f() : this._turnoModelo)(async () => {
        const gltf = await this.gltfLoader.parseAsync(datos, THREE.LoaderUtils.extractUrlBase(url));
        this._anisoGltf(gltf);
        await this._compressGltf(gltf, url);
        // el archivo entero y sus trozos sin descomprimir se quedaban en memoria mientras viviera el modelo
        const p = gltf.parser;
        p.cache.removeAll();
        if (p.extensions.KHR_binary_glTF) p.extensions.KHR_binary_glTF.body = null;
        return gltf;
      });
    });
  }

  /**
   * Las imágenes que un modelo nombra en vez de llevarlas dentro (los atlas de los coches, de las plantas…) se bajan como todo lo demás, con sus
   * reintentos. GLTFLoader las pide por su cuenta y, si se corta la red, da el modelo por bueno sin la textura.
   */
  _traeLaminas({ json, options }) {
    return Promise.all((json.images || []).filter((im) => im.uri && !im.uri.startsWith('data:')).map(({ uri }) => {
      const url = THREE.LoaderUtils.resolveURL(uri, options.path);
      return this._cached('lamina:' + url, async () => { this._laminas.set(url, URL.createObjectURL(await descarga(url, 'blob'))); });
    }));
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

  /**
   * BC7 para todo y BC5 para lo que solo se usa como mapa de normales (el material estándar lo reconoce por su formato).
   * La misma imagen metida en varios modelos (las hojas de dos pinos, los geranios de tres macetas) se sube una sola vez.
   */
  async _compressGltf(gltf, url) {
    const use = new Map(); // textura → { normal, datos, sitios: [material, clave] }
    const DATOS = new Set(['aoMap', 'roughnessMap', 'metalnessMap']);
    const vistos = new Set();
    (gltf.scene || gltf).traverse?.((o) => {
      for (const m of [].concat(o.material || [])) {
        if (!m || vistos.has(m)) continue;
        vistos.add(m);
        for (const k of Object.keys(m)) {
          const t = m[k];
          if (!t?.isTexture || t.isRenderTargetTexture) continue;
          let u = use.get(t);
          if (!u) use.set(t, (u = { normal: true, datos: true, sitios: [] }));
          u.normal &&= k === 'normalMap' && m.normalMapType === THREE.TangentSpaceNormalMap;
          u.datos &&= DATOS.has(k);
          u.sitios.push([m, k]);
        }
      }
    });
    const images = new Set([...use.keys()].map((t) => t.image));
    const quedan = new Set();
    await Promise.all([...use].map(async ([t, { normal, datos, sitios }]) => {
      const clave = await this._claveImagen(gltf, t, normal ? 'n' : datos ? 'd' : 'c');
      let p = clave && this._iguales.get(clave);
      if (!p) {
        p = this.compressor.compress(t, { normal, datos });
        if (clave) { this._iguales.set(clave, p); this._ata(t, this._iguales, clave); }
      }
      const buena = await p;
      this._ata(buena, this._cache, 'gltf:' + url);
      if (buena !== t) for (const [m, k] of sitios) m[k] = buena;
      quedan.add(buena.image);
    }));
    for (const im of images) if (im?.close && !quedan.has(im)) im.close(); // el mapa de bits decodificado ya no hace falta
  }

  /** Una textura comprimida solo vive en la gráfica: si alguien la suelta, quien la contiene sale de la caché y se cargará otra vez. */
  _ata(tex, mapa, clave) {
    tex.addEventListener('dispose', () => mapa.delete(clave));
  }

  /** Lo que hace iguales a dos texturas de modelos distintos: los bytes de la imagen y cómo se leen. null si no se sabe. */
  async _claveImagen(gltf, t, uso) {
    const { json, associations } = gltf.parser || {};
    const def = json?.textures?.[associations?.get(t)?.textures];
    const im = json?.images?.[def?.extensions?.EXT_texture_webp?.source ?? def?.extensions?.EXT_texture_avif?.source ?? def?.source];
    // atlas compartido por varios modelos, en un archivo suelto: basta su nombre (los .glb del kit están todos en la misma carpeta)
    if (im?.uri && !im.uri.startsWith('data:')) return [im.uri, uso, t.colorSpace, t.flipY, t.wrapS, t.wrapT, t.magFilter, t.minFilter, t.channel, t.offset.x, t.offset.y, t.repeat.x, t.repeat.y, t.rotation].join('|');
    if (im?.bufferView === undefined) return null;
    const bytes = await gltf.parser.getDependency('bufferView', im.bufferView);
    return [huella(bytes), uso, t.colorSpace, t.flipY, t.wrapS, t.wrapT, t.magFilter, t.minFilter, t.channel, t.offset.x, t.offset.y, t.repeat.x, t.repeat.y, t.rotation].join('|');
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
      const lista = async (tex) => {
        const im = tex.image;
        tex.name ||= url.split('?')[0].split('/').slice(-2).join('/');
        tex.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
        tex.wrapS = tex.wrapT = wrap;
        tex.anisotropy = anisotropy ?? this.maxAnisotropy;
        if (repeat) tex.repeat.set(repeat[0], repeat[1]);
        tex.needsUpdate = true;
        if (!raw) {
          await this.compressor.compress(tex, { normal, datos: ES_ORM.test(url) });
          this._ata(tex, this._cache, key);
        }
        if (im?.close && tex.image !== im) im.close();
        return tex;
      };
      if (url.endsWith('.ktx2')) { const datos = await descarga(url); return lista(await new Promise((ok, mal) => this.ktx2.parse(datos, ok, mal))); }
      if (!BITMAP) {
        const tex = await conCargador(this.textureLoader, url);
        tex.flipY = flipY;
        return lista(tex);
      }
      const datos = await descarga(url, 'blob');
      return this._turnoImagen(async () => {
        const op = { premultiplyAlpha: 'none', colorSpaceConversion: 'none' };
        if (flipY) op.imageOrientation = 'flipY'; // un mapa de bits se sube como está: se voltea al descodificarlo
        const tex = new THREE.Texture(await createImageBitmap(datos, op));
        tex.flipY = false;
        return lista(tex);
      });
    });
  }

  hdr(url) {
    return this._cached('hdr:' + url, async () => {
      const loader = url.endsWith('.exr') ? this.exrLoader : this.hdrLoader;
      const tex = await conCargador(loader, url);
      tex.mapping = THREE.EquirectangularReflectionMapping;
      this._ata(tex, this._cache, 'hdr:' + url);
      return this.compressor.compress(tex, { luz: true });
    });
  }

  json(url) {
    return this._cached('json:' + url, () => descarga(url, 'json'));
  }

  async exists(url) {
    if (publicado(url)) return true;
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
    this._iguales.clear();
  }
}
