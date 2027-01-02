// Texturas procedurales de efectos (generadas en CPU una sola vez, como DataTexture RGBA8).
// - smoke: atlas 2x2 de bocanadas (R = densidad, G = iluminación horneada desde arriba, B = detalle)
// - flash: atlas 2x2 de fogonazos (0,1 = vista frontal en estrella; 2,3 = llama lateral, eje +U)
// - decal / decalNormal: atlas de agujeros de bala por superficie + quemadura de explosión
// Fila 0 del array = v = 0 (abajo). Sin canvas: evitamos la premultiplicación del alfa.
import * as THREE from 'three/webgpu';
import { mulberry32, noise2, fbm2, ridged2, clamp01, smoothstep, lerp } from './noise.js';

let _cache = null;

export function getFXTextures() {
  if (!_cache) {
    const t0 = performance.now();
    _cache = {
      smoke: genSmokeAtlas(256),
      flash: genFlashAtlas(256),
      ...genDecalAtlas(128),
    };
    _cache.genMs = performance.now() - t0;
  }
  return _cache;
}

/** Las mismas, de una en una: entre dos, `paso` deja respirar al navegador (son unas décimas de segundo de cálculo). */
export async function preparaFXTextures(paso) {
  if (_cache) return;
  const smoke = genSmokeAtlas(256);
  await paso();
  const flash = genFlashAtlas(256);
  await paso();
  const decals = genDecalAtlas(128);
  await paso();
  _cache ??= { smoke, flash, ...decals };
}

function makeTex(data, w, h, { srgb = false, mips = true } = {}) {
  const tex = new THREE.DataTexture(data, w, h, THREE.RGBAFormat, THREE.UnsignedByteType);
  tex.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
  tex.wrapS = tex.wrapT = THREE.ClampToEdgeWrapping;
  tex.magFilter = THREE.LinearFilter;
  tex.minFilter = mips ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter;
  tex.generateMipmaps = mips;
  tex.flipY = false;
  tex.anisotropy = 4;
  tex.needsUpdate = true;
  return tex;
}

function boxBlur(src, dst, S, R) {
  // Desenfoque separable (2 pasadas) con sumas acumuladas. src y dst pueden ser iguales al final.
  const tmp = new Float32Array(S * S);
  const inv = 1 / (2 * R + 1);
  for (let y = 0; y < S; y++) {
    let acc = 0;
    const row = y * S;
    for (let x = -R; x <= R; x++) acc += src[row + Math.min(S - 1, Math.max(0, x))];
    for (let x = 0; x < S; x++) {
      tmp[row + x] = acc * inv;
      const xa = Math.min(S - 1, x + R + 1);
      const xr = Math.max(0, x - R);
      acc += src[row + xa] - src[row + xr];
    }
  }
  for (let x = 0; x < S; x++) {
    let acc = 0;
    for (let y = -R; y <= R; y++) acc += tmp[Math.min(S - 1, Math.max(0, y)) * S + x];
    for (let y = 0; y < S; y++) {
      dst[y * S + x] = acc * inv;
      const ya = Math.min(S - 1, y + R + 1);
      const yr = Math.max(0, y - R);
      acc += tmp[ya * S + x] - tmp[yr * S + x];
    }
  }
}

// ------------------------------------------------------------------------------------------------
// Humo: bocanadas tipo coliflor con iluminación horneada (luz desde arriba-izquierda).
function genSmokeAtlas(S) {
  const W = S * 2;
  const data = new Uint8Array(W * W * 4);
  const dens = new Float32Array(S * S);
  const blur = new Float32Array(S * S);
  const Lx = -0.35, Ly = 0.78, Lz = 0.52;
  for (let c = 0; c < 4; c++) {
    const rand = mulberry32(100 + c * 31);
    const nb = 8 + Math.floor(rand() * 5);
    const bx = new Float32Array(nb), by = new Float32Array(nb), br = new Float32Array(nb), bw = new Float32Array(nb);
    for (let i = 0; i < nb; i++) {
      const a = rand() * Math.PI * 2;
      const d = Math.sqrt(rand()) * 0.36;
      bx[i] = Math.cos(a) * d;
      by[i] = Math.sin(a) * d * 0.85;
      br[i] = 0.24 + rand() * 0.26;
      bw[i] = 0.55 + rand() * 0.55;
    }
    const ox = rand() * 100, oy = rand() * 100;
    for (let y = 0; y < S; y++) {
      for (let x = 0; x < S; x++) {
        const u = ((x + 0.5) / S) * 2 - 1;
        const v = ((y + 0.5) / S) * 2 - 1;
        let b = 0;
        for (let i = 0; i < nb; i++) {
          const dx = u - bx[i], dy = v - by[i];
          const d2 = (dx * dx + dy * dy) / (br[i] * br[i]);
          if (d2 < 1) {
            const f = 1 - d2;
            b += f * f * bw[i];
          }
        }
        const wx = fbm2(u * 2.1 + ox, v * 2.1 + oy, 3) * 0.32;
        const wy = fbm2(u * 2.1 + oy + 5.2, v * 2.1 + ox + 1.3, 3) * 0.32;
        const n = fbm2((u + wx) * 3.6 + ox, (v + wy) * 3.6 + oy, 5);
        let dv = b * (0.72 + 0.65 * n) - 0.1;
        const r = Math.sqrt(u * u + v * v);
        dv *= 1 - smoothstep(0.7, 0.97, r);
        dens[y * S + x] = clamp01(dv * 1.15);
      }
    }
    boxBlur(dens, blur, S, 5);
    boxBlur(blur, blur, S, 3);
    const cx = (c & 1) * S, cy = (c >> 1) * S;
    for (let y = 0; y < S; y++) {
      for (let x = 0; x < S; x++) {
        const i = y * S + x;
        const hx = blur[y * S + Math.min(S - 1, x + 1)] - blur[y * S + Math.max(0, x - 1)];
        const hy = blur[Math.min(S - 1, y + 1) * S + x] - blur[Math.max(0, y - 1) * S + x];
        let nx = -hx * 9, ny = -hy * 9, nz = 1;
        const inv = 1 / Math.sqrt(nx * nx + ny * ny + nz * nz);
        nx *= inv; ny *= inv; nz *= inv;
        const ndl = clamp01(nx * Lx + ny * Ly + nz * Lz);
        // autosombreado: las zonas densas son algo más oscuras, los bordes finos más claros (translucidez)
        const light = clamp01(0.2 + 0.8 * ndl - dens[i] * 0.12 + (1 - dens[i]) * 0.1);
        const u = ((x + 0.5) / S) * 2 - 1;
        const v = ((y + 0.5) / S) * 2 - 1;
        const det = clamp01(0.5 + 0.5 * fbm2(u * 9 + c * 7.1, v * 9 - c * 3.3, 3));
        const o = ((cy + y) * W + (cx + x)) * 4;
        data[o] = Math.round(dens[i] * 255);
        data[o + 1] = Math.round(light * 255);
        data[o + 2] = Math.round(det * 255);
        data[o + 3] = 255;
      }
    }
  }
  return makeTex(data, W, W);
}

// ------------------------------------------------------------------------------------------------
// Fogonazos: estrella frontal y llama lateral, en escala de grises (el color lo pone el shader).
function genFlashAtlas(S) {
  const W = S * 2;
  const data = new Uint8Array(W * W * 4);
  const write = (cx, cy, x, y, val) => {
    const o = ((cy + y) * W + (cx + x)) * 4;
    const b = Math.round(clamp01(val) * 255);
    data[o] = b;
    data[o + 1] = b;
    data[o + 2] = b;
    data[o + 3] = 255;
  };
  // Estrellas frontales
  for (let c = 0; c < 2; c++) {
    const rand = mulberry32(700 + c * 13);
    const np = c === 0 ? 5 : 6;
    const pa = [], pl = [], pw = [], ps = [];
    const rot = rand() * Math.PI;
    for (let i = 0; i < np; i++) {
      pa.push(rot + (i / np) * Math.PI * 2 + (rand() - 0.5) * 0.35);
      pl.push(0.62 + rand() * 0.33);
      pw.push(0.1 + rand() * 0.09);
      ps.push(0.75 + rand() * 0.4);
    }
    for (let i = 0; i < np * 2; i++) {
      pa.push(rand() * Math.PI * 2);
      pl.push(0.25 + rand() * 0.3);
      pw.push(0.06 + rand() * 0.06);
      ps.push(0.35 + rand() * 0.3);
    }
    const cx = c * S, cy = 0;
    for (let y = 0; y < S; y++) {
      for (let x = 0; x < S; x++) {
        const u = ((x + 0.5) / S) * 2 - 1;
        const v = ((y + 0.5) / S) * 2 - 1;
        const r = Math.sqrt(u * u + v * v);
        const th = Math.atan2(v, u);
        let val = Math.exp(-r * r * 22) * 1.1 + Math.exp(-r * 5.5) * 0.22;
        for (let k = 0; k < pa.length; k++) {
          let da = Math.abs(th - pa[k]);
          if (da > Math.PI) da = Math.PI * 2 - da;
          const along = r / pl[k];
          if (along < 1) {
            const w = pw[k] * (1 - along * 0.75) + 0.01;
            val += Math.exp(-((da / w) * (da / w))) * Math.pow(1 - along, 1.4) * ps[k];
          }
        }
        const brk = 0.62 + 0.55 * fbm2(Math.cos(th) * 3 + c * 9, Math.sin(th) * 3 + r * 7, 4);
        val *= r < 0.12 ? 1 : brk;
        val *= 1 - smoothstep(0.88, 1.0, r);
        write(cx, cy, x, y, val);
      }
    }
  }
  // Llamas laterales (eje a lo largo de +U, la boca del cañón en u = 0)
  for (let c = 0; c < 2; c++) {
    const rand = mulberry32(900 + c * 17);
    const seed = rand() * 50;
    const d1 = 0.16 + rand() * 0.06, d2 = 0.34 + rand() * 0.08;
    const cx = c * S, cy = S;
    for (let y = 0; y < S; y++) {
      for (let x = 0; x < S; x++) {
        const u = (x + 0.5) / S; // 0..1 a lo largo
        const v = ((y + 0.5) / S) * 2 - 1;
        const width = 0.07 + 0.55 * Math.pow(u, 0.75) * (0.75 + 0.45 * (0.5 + 0.5 * noise2(u * 5 + seed, 1.7)));
        const lat = v / width;
        let core = Math.exp(-lat * lat * 1.6) * Math.pow(1 - u, 1.25) * smoothstep(0, 0.05, u);
        const brk = 0.5 + 0.7 * (0.5 + 0.5 * fbm2(u * 7 - seed, v * 3.2 + seed * 0.3, 4));
        core *= brk;
        // "diamantes" de choque cerca de la boca
        const dd1 = (u - d1) / 0.05, dd2 = (u - d2) / 0.07;
        core += Math.exp(-dd1 * dd1 - (v / 0.13) * (v / 0.13)) * 0.7 + Math.exp(-dd2 * dd2 - (v / 0.18) * (v / 0.18)) * 0.4;
        // núcleo caliente pegado a la boca
        core += Math.exp(-(u / 0.08) * (u / 0.08) - (v / 0.1) * (v / 0.1)) * 0.9;
        core *= 1 - smoothstep(0.85, 1.0, Math.abs(v));
        core *= 1 - smoothstep(0.9, 1.0, u);
        write(cx, cy, x, y, core);
      }
    }
  }
  return makeTex(data, W, W);
}

// ------------------------------------------------------------------------------------------------
// Decals: atlas 4x4 de celdas (S px) + quemadura en el bloque 2x2 superior derecho.
// Devuelve { decal, decalNormal, decalRects } con rects [u0, v0, w, h] en UV.
export const DECAL_KINDS = [
  'concrete0', 'concrete1', 'concrete2', 'metal0',
  'metal1', 'wood0', 'wood1', 'glass0',
  'glass1', 'dirt', 'scorch', null,
  'fabric', 'dent', null, null,
];

function genDecalAtlas(S) {
  const W = S * 4;
  const col = new Uint8Array(W * W * 4);
  const height = new Float32Array(W * W);
  const rects = {};
  const cellRect = (ci, cj, n = 1) => [ci / 4, cj / 4, n / 4, n / 4];

  const put = (px, py, r, g, b, a, h) => {
    const o = (py * W + px) * 4;
    col[o] = Math.round(clamp01(r) * 255);
    col[o + 1] = Math.round(clamp01(g) * 255);
    col[o + 2] = Math.round(clamp01(b) * 255);
    col[o + 3] = Math.round(clamp01(a) * 255);
    height[py * W + px] = h;
  };

  // Grietas: caminos aleatorios rasterizados en un buffer temporal
  function crackField(rand, n, r0, r1, jag, Sz, widthPx = 1.2) {
    const f = new Float32Array(Sz * Sz);
    for (let k = 0; k < n; k++) {
      let a = rand() * Math.PI * 2;
      let r = r0;
      const rEnd = r0 + (r1 - r0) * (0.5 + rand() * 0.5);
      let px = Math.cos(a) * r, py = Math.sin(a) * r;
      const steps = 40;
      const stepLen = (rEnd - r0) / steps;
      for (let s = 0; s < steps; s++) {
        a += (rand() - 0.5) * jag;
        const nx = px + Math.cos(a) * stepLen;
        const ny = py + Math.sin(a) * stepLen;
        // rasterizar el segmento
        const segs = 4;
        for (let t = 0; t <= segs; t++) {
          const qx = lerp(px, nx, t / segs), qy = lerp(py, ny, t / segs);
          const fx = ((qx + 1) / 2) * Sz, fy = ((qy + 1) / 2) * Sz;
          const w = widthPx * (1 - s / steps * 0.6);
          const R = Math.ceil(w + 1);
          for (let oy = -R; oy <= R; oy++) {
            for (let ox = -R; ox <= R; ox++) {
              const ix = Math.floor(fx + ox), iy = Math.floor(fy + oy);
              if (ix < 0 || iy < 0 || ix >= Sz || iy >= Sz) continue;
              const d = Math.hypot(ix + 0.5 - fx, iy + 0.5 - fy);
              const v = clamp01(1 - d / (w + 0.5));
              const idx = iy * Sz + ix;
              if (v > f[idx]) f[idx] = v;
            }
          }
        }
        px = nx;
        py = ny;
      }
    }
    return f;
  }

  // --- hormigón / yeso / ladrillo (color neutro, se tiñe por instancia) ---
  for (let k = 0; k < 3; k++) {
    const rand = mulberry32(2000 + k * 77);
    const ci = k, cj = 0;
    const seed = rand() * 40;
    const holeR = 0.17 + rand() * 0.05;
    const craterR = 0.44 + rand() * 0.1;
    const cracks = crackField(rand, 3 + Math.floor(rand() * 3), craterR * 0.8, 0.95, 1.1, S, 0.9);
    for (let y = 0; y < S; y++) {
      for (let x = 0; x < S; x++) {
        const u = ((x + 0.5) / S) * 2 - 1, v = ((y + 0.5) / S) * 2 - 1;
        const r = Math.hypot(u, v);
        const th = Math.atan2(v, u);
        const jit = 1 + 0.32 * fbm2(Math.cos(th) * 1.8 + seed, Math.sin(th) * 1.8 + seed, 3);
        const jit2 = 1 + 0.25 * fbm2(Math.cos(th) * 3 + seed * 2, Math.sin(th) * 3, 2);
        const hr = holeR * jit2, cr = craterR * jit;
        const grain = 0.5 + 0.5 * fbm2(u * 14 + seed, v * 14, 3);
        let R = 0, A = 0, H = 0;
        if (r < hr) {
          const t = r / hr;
          R = 0.03 + 0.05 * t;
          A = 1;
          H = -1 + t * 0.3;
        } else if (r < cr) {
          const t = (r - hr) / (cr - hr);
          R = lerp(0.3, 0.78, Math.pow(t, 0.7)) * (0.8 + 0.35 * grain);
          A = 0.97 * (1 - smoothstep(0.8, 1.0, t));
          H = -0.75 * Math.pow(1 - t, 1.6) + (grain - 0.5) * 0.25;
        } else {
          const t = (r - cr) / (1 - cr);
          R = 0.26;
          A = 0.4 * (1 - smoothstep(0, 0.7, t)) * (0.6 + 0.4 * grain);
          H = 0;
        }
        const c = cracks[y * S + x];
        if (c > 0 && r > hr) {
          R = lerp(R, 0.12, c);
          A = Math.max(A, c * 0.85);
          H -= c * 0.4;
        }
        const g = R * 0.985, b = R * 0.96;
        put(ci * S + x, cj * S + y, R, g, b, A, H);
      }
    }
    rects['concrete' + k] = cellRect(ci, cj);
  }

  // --- metal: agujero limpio con labio brillante y anillo quemado ---
  for (let k = 0; k < 2; k++) {
    const rand = mulberry32(3000 + k * 91);
    const ci = k === 0 ? 3 : 0, cj = k === 0 ? 0 : 1;
    const holeR = 0.1 + rand() * 0.03;
    const seed = rand() * 30;
    for (let y = 0; y < S; y++) {
      for (let x = 0; x < S; x++) {
        const u = ((x + 0.5) / S) * 2 - 1, v = ((y + 0.5) / S) * 2 - 1;
        const r = Math.hypot(u, v);
        const th = Math.atan2(v, u);
        const jit = 1 + 0.12 * noise2(Math.cos(th) * 3 + seed, Math.sin(th) * 3);
        const hr = holeR * jit;
        let R = 0, A = 0, H = 0;
        if (r < hr) {
          R = 0.02; A = 1; H = -1;
        } else if (r < hr * 1.65) {
          const t = (r - hr) / (hr * 0.65);
          R = lerp(0.95, 0.6, t); A = 1; H = 0.5 * (1 - t);
        } else if (r < 0.62) {
          const t = (r - hr * 1.65) / (0.62 - hr * 1.65);
          R = lerp(0.18, 0.3, t); A = 0.75 * Math.pow(1 - t, 1.5) * (0.7 + 0.3 * noise2(u * 8 + seed, v * 8)); H = 0;
        }
        put(ci * S + x, cj * S + y, R, R * 0.97, R * 0.93, A, H);
      }
    }
    rects['metal' + k] = cellRect(ci, cj);
  }

  // --- madera: agujero oscuro con astillas en la dirección de la veta (X) ---
  for (let k = 0; k < 2; k++) {
    const rand = mulberry32(4000 + k * 37);
    const ci = 1 + k, cj = 1;
    const seed = rand() * 30;
    for (let y = 0; y < S; y++) {
      for (let x = 0; x < S; x++) {
        const u = ((x + 0.5) / S) * 2 - 1, v = ((y + 0.5) / S) * 2 - 1;
        const r = Math.hypot(u, v);
        const re = Math.hypot(u / 0.85, v / 0.38);
        const fib = 0.5 + 0.5 * fbm2(u * 2.2 + seed, v * 16, 4);
        const edge = 0.75 + 0.35 * fbm2(u * 3 + seed, v * 6, 3);
        let R = 0, G = 0, B = 0, A = 0, H = 0;
        if (r < 0.13 + 0.03 * noise2(u * 9 + seed, v * 9)) {
          R = 0.05; G = 0.035; B = 0.02; A = 1; H = -1;
        } else if (re < edge) {
          const t = re / edge;
          const w = lerp(0.85, 0.62, t) * (0.75 + 0.4 * fib);
          R = w; G = w * 0.78; B = w * 0.55; A = 0.95 * (1 - smoothstep(0.75, 1.0, t)) * (0.55 + 0.45 * fib); H = (fib - 0.5) * 0.6 - 0.3 * (1 - t);
        } else if (r < 0.7) {
          R = 0.2; G = 0.15; B = 0.1; A = 0.18 * (1 - r / 0.7);
        }
        put(ci * S + x, cj * S + y, R, G, B, A, H);
      }
    }
    rects['wood' + k] = cellRect(ci, cj);
  }

  // --- cristal: telaraña de grietas ---
  for (let k = 0; k < 2; k++) {
    const rand = mulberry32(5000 + k * 53);
    const ci = k === 0 ? 3 : 0, cj = k === 0 ? 1 : 2;
    const radial = crackField(rand, 11 + Math.floor(rand() * 5), 0.05, 0.98, 0.35, S, 0.8);
    const nRings = 2;
    const ringR = [0.22 + rand() * 0.06, 0.42 + rand() * 0.1];
    const seed = rand() * 30;
    for (let y = 0; y < S; y++) {
      for (let x = 0; x < S; x++) {
        const u = ((x + 0.5) / S) * 2 - 1, v = ((y + 0.5) / S) * 2 - 1;
        const r = Math.hypot(u, v);
        const th = Math.atan2(v, u);
        let c = radial[y * S + x];
        for (let i = 0; i < nRings; i++) {
          const rr = ringR[i] * (1 + 0.12 * noise2(th * 2 + seed + i * 5, 0.5));
          const d = Math.abs(r - rr) * S * 0.5;
          // anillos discontinuos
          const on = noise2(th * 4 + i * 11 + seed, 2.5) > -0.15 ? 1 : 0;
          c = Math.max(c, clamp01(1 - d / 0.9) * on * 0.85);
        }
        let R = 0.92, A = c * 0.8, H = -c * 0.5;
        if (r < 0.1) {
          const t = r / 0.1;
          A = Math.max(A, 0.9 * (1 - t * 0.4));
          R = lerp(0.98, 0.85, t);
        }
        if (r < 0.035) { R = 0.15; A = 0.95; H = -1; }
        put(ci * S + x, cj * S + y, R, R, R * 1.02, A, H);
      }
    }
    rects['glass' + k] = cellRect(ci, cj);
  }

  // --- tierra ---
  {
    const ci = 1, cj = 2;
    for (let y = 0; y < S; y++) {
      for (let x = 0; x < S; x++) {
        const u = ((x + 0.5) / S) * 2 - 1, v = ((y + 0.5) / S) * 2 - 1;
        const r = Math.hypot(u, v) * (1 + 0.25 * fbm2(u * 3 + 3, v * 3, 3));
        const sp = fbm2(u * 18, v * 18, 2) > 0.35 ? 1 : 0;
        const A = clamp01((1 - smoothstep(0.15, 0.8, r)) * 0.9 + sp * 0.4 * (1 - smoothstep(0.5, 0.95, r)));
        const R = lerp(0.07, 0.16, smoothstep(0, 0.7, r));
        put(ci * S + x, cj * S + y, R, R * 0.8, R * 0.6, A, -0.8 * (1 - smoothstep(0, 0.5, r)));
      }
    }
    rects.dirt = cellRect(ci, cj);
  }

  // --- tela ---
  {
    const ci = 0, cj = 3;
    for (let y = 0; y < S; y++) {
      for (let x = 0; x < S; x++) {
        const u = ((x + 0.5) / S) * 2 - 1, v = ((y + 0.5) / S) * 2 - 1;
        const r = Math.hypot(u, v);
        const fray = 0.5 + 0.5 * ridged2(u * 10, v * 10, 3);
        let A = 0, R = 0.05, H = 0;
        if (r < 0.12 + fray * 0.06) { A = 1; R = 0.03; H = -1; }
        else if (r < 0.4) { A = 0.55 * (1 - (r - 0.12) / 0.28) * fray; R = 0.08; }
        put(ci * S + x, cj * S + y, R, R, R, A, H);
      }
    }
    rects.fabric = cellRect(ci, cj);
  }

  // --- rozadura en metal (rebote) ---
  {
    const ci = 1, cj = 3;
    for (let y = 0; y < S; y++) {
      for (let x = 0; x < S; x++) {
        const u = ((x + 0.5) / S) * 2 - 1, v = ((y + 0.5) / S) * 2 - 1;
        const re = Math.hypot(u / 0.8, v / 0.18);
        const n = 0.5 + 0.5 * fbm2(u * 5, v * 20, 3);
        const A = clamp01((1 - smoothstep(0.5, 1.0, re)) * (0.6 + 0.4 * n));
        const R = lerp(0.9, 0.5, smoothstep(0.2, 1, re));
        put(ci * S + x, cj * S + y, R, R * 0.97, R * 0.92, A, -0.3 * (1 - re));
      }
    }
    rects.dent = cellRect(ci, cj);
  }

  // --- quemadura de explosión (bloque 2x2: columnas 2-3, filas 2-3) ---
  {
    const S2 = S * 2;
    const ox = 2 * S, oy = 2 * S;
    for (let y = 0; y < S2; y++) {
      for (let x = 0; x < S2; x++) {
        const u = ((x + 0.5) / S2) * 2 - 1, v = ((y + 0.5) / S2) * 2 - 1;
        const r = Math.hypot(u, v);
        const th = Math.atan2(v, u);
        const streak = ridged2(Math.cos(th) * 2.5 + 7, Math.sin(th) * 2.5 + 3, 4);
        const rr = r * (0.75 + 0.55 * streak) * (1 + 0.2 * fbm2(u * 4, v * 4, 3));
        const n = 0.5 + 0.5 * fbm2(u * 9 + 1, v * 9 + 2, 4);
        let A = (1 - smoothstep(0.1, 0.95, rr)) * (0.65 + 0.35 * n);
        A *= 1 - smoothstep(0.9, 1.0, r);
        const R = lerp(0.025, 0.09, smoothstep(0, 0.9, rr)) * (0.8 + 0.4 * n);
        put(ox + x, oy + y, R, R * 0.93, R * 0.85, clamp01(A * 0.95), -0.15 * A);
      }
    }
    rects.scorch = [0.5, 0.5, 0.5, 0.5];
  }

  // Normal map desde la altura (Sobel), espacio tangente, Z arriba
  const nrm = new Uint8Array(W * W * 4);
  const strength = 2.2;
  for (let y = 0; y < W; y++) {
    for (let x = 0; x < W; x++) {
      const hL = height[y * W + Math.max(0, x - 1)];
      const hR = height[y * W + Math.min(W - 1, x + 1)];
      const hD = height[Math.max(0, y - 1) * W + x];
      const hU = height[Math.min(W - 1, y + 1) * W + x];
      let nx = (hL - hR) * strength, ny = (hD - hU) * strength, nz = 1;
      const inv = 1 / Math.sqrt(nx * nx + ny * ny + nz * nz);
      nx *= inv; ny *= inv; nz *= inv;
      const o = (y * W + x) * 4;
      nrm[o] = Math.round((nx * 0.5 + 0.5) * 255);
      nrm[o + 1] = Math.round((ny * 0.5 + 0.5) * 255);
      nrm[o + 2] = Math.round((nz * 0.5 + 0.5) * 255);
      nrm[o + 3] = 255;
    }
  }

  return {
    decal: makeTex(col, W, W, { srgb: true }),
    decalNormal: makeTex(nrm, W, W),
    decalRects: rects,
  };
}
