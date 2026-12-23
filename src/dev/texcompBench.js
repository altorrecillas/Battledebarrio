// Banco de tools/test/texcomp.mjs: comprime unas cuantas texturas reales y las compara con la original. No entra en el juego.
import * as THREE from 'three/webgpu';
import { Fn, textureLoad, screenCoordinate, floor, ivec2, uniform, vec4, float, int } from 'three/tsl';
import { TextureCompressor, normalTexel } from '../core/TextureCompressor.js';

const T = '/assets/env/textures/';
const CASES = [
  ['plaster_old albedo', `${T}plaster_old/albedo.webp`, true], ['cobble albedo', `${T}cobble/albedo.webp`, true], ['roof_tiles albedo', `${T}roof_tiles/albedo.webp`, true],
  ['cobble normal', `${T}cobble/normal.webp`, false, true], ['plaster normal', `${T}plaster/normal.webp`, false, true],
  ['asphalt orm', `${T}asphalt/orm.webp`, false], ['terrace albedo', `${T}terrace/albedo.webp`, true],
  // solo para comparar: en el juego van sin comprimir (relieve y microdetalle), salvo en calidad baja
  ['(info) cobble orm', `${T}cobble/orm.webp`, false],
];

export async function run({ wantImg = false } = {}) {
  const lib = await (await fetch(`${T}materials.json`)).json();
  const r = new THREE.WebGPURenderer({ antialias: false, forceWebGL: !new URLSearchParams(location.search).has('webgpu') });
  await r.init();
  const comp = new TextureCompressor(r);
  if (!comp.supported) throw new Error('sin BC7/BC5');
  const loader = new THREE.TextureLoader();
  const quad = new THREE.QuadMesh();
  const read = async (tex, level, w, h, srgb, normal) => {
    const m = new THREE.NodeMaterial(); const lv = uniform(level, 'int');
    m.fragmentNode = Fn(() => {
      const t = textureLoad(tex, ivec2(floor(screenCoordinate.xy)), lv);
      const c = normal ? vec4(normalTexel(t, tex), 1) : t;
      return srgb ? vec4(c.rgb.max(0).pow(1 / 2.2), c.a) : c;
    })();
    const rt = new THREE.RenderTarget(w, h, { depthBuffer: false });
    r.setRenderTarget(rt); quad.material = m; quad.render(r); r.setRenderTarget(null);
    const d = await r.readRenderTargetPixelsAsync(rt, 0, 0, w, h); rt.dispose(); m.dispose(); return d;
  };
  const rows = [];
  for (const [name, url, srgb, normal = false] of CASES) {
    const file = /\/(\w+)\/(\w+)\.webp$/.exec(url); const real = file ? `${T}${file[1]}/${lib[file[1]].files?.[file[2]] || file[2] + '.webp'}` : url;
    const load = async () => { const t = await loader.loadAsync(real).catch(() => { throw new Error(`no carga ${real}`); }); t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.flipY = false; t.needsUpdate = true; return t; };
    const a = await load(); const b = await load(); const w = a.image.width, h = a.image.height;
    const t0 = performance.now(); await comp.compress(b, { normal }); const ms = performance.now() - t0;
    const psnr = []; let worst = 0, img = null;
    for (const l of [0, 1, 3]) {
      const lw = w >> l, lh = h >> l; const A = await read(a, l, lw, lh, srgb, normal); const B = await read(b, l, lw, lh, srgb, normal);
      let e = 0; const ch = normal ? 2 : 3;
      for (let i = 0; i < A.length; i += 4) for (let c = 0; c < ch; c++) { const d = Math.abs(A[i + c] - B[i + c]); e += d * d; if (!l && d > worst) worst = d; }
      psnr.push(10 * Math.log10(65025 / Math.max(1e-6, e / (A.length / 4 * ch))));
      if (!l && wantImg) {
        const S = 160, Z = 4; const cv = document.createElement('canvas'); cv.width = S * Z * 3; cv.height = S * Z; const g = cv.getContext('2d'); g.imageSmoothingEnabled = false;
        const put = (f, k) => { const im = new ImageData(S, S); for (let y = 0; y < S; y++) for (let x = 0; x < S; x++) { const s = ((y + 300) * lw + x + 300) * 4, o = (y * S + x) * 4; for (let c = 0; c < 3; c++) im.data[o + c] = f(s + c); im.data[o + 3] = 255; } const q = new OffscreenCanvas(S, S); q.getContext('2d').putImageData(im, 0, 0); g.drawImage(q, k * S * Z, 0, S * Z, S * Z); };
        put((s) => A[s], 0); put((s) => B[s], 1); put((s) => Math.abs(A[s] - B[s]) * 8, 2); img = cv.toDataURL('image/png');
      }
    }
    rows.push({ name, normal, kind: normal ? 'BC5' : 'BC7', psnr, worst, ms, img });
    a.dispose(); b.dispose();
  }
  return { rows, stats: comp.stats };
}
