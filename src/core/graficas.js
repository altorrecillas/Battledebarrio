// De qué clase es una gráfica por el nombre que da el navegador: 'sin' (dibuja el procesador), 'baja', 'media', 'alta' o null si no
// se sabe. Lógica pura, sin navegador: la tabla de nombres reales con la que se prueba está en tools/test/calidad.mjs.
//
// El nombre solo sirve para apartar lo claramente flojo o lo claramente bueno: quien decide es la prueba corta (Equipo.js). Los
// cortes salen de docs/research/rendimiento_dispositivos.md. Ultra no se elige nunca sola.
//
// Lo que llega, según el sitio:
//   Windows  ANGLE (NVIDIA, NVIDIA GeForce RTX 3060 (0x00002504) Direct3D11 vs_5_0 ps_5_0, D3D11)
//   Linux    ANGLE (AMD, AMD Radeon Graphics (radeonsi, renoir, LLVM 15.0.7, DRM 3.49, 6.1.0), OpenGL 4.6)
//   Mac      ANGLE (Apple, ANGLE Metal Renderer: Apple M2 Pro, Unspecified Version)
//   Firefox  NVIDIA GeForce GTX 980, or similar      (junta decenas de modelos en uno: la marca vale, el número no)
//   Safari   Apple GPU                               (igual en todos los Mac, iPhone y iPad)

const SOFTWARE = /swiftshader|subzero|llvmpipe|softpipe|lavapipe|basic render|software (?:adapter|renderer|rasterizer)|gdi generic/;

/** Quita lo que no distingue un modelo de otro. */
const limpia = (s) => String(s || '').toLowerCase().replace(/\((?:r|tm|c)\)|[®™]/g, '').replace(/\(0x[0-9a-f]+\)/g, ' ').replace(/\s+/g, ' ').trim();

/**
 * El modelo a secas, para saber si es la misma gráfica que la otra vez. En Linux el nombre lleva las versiones de Mesa, LLVM y el núcleo, y en Windows
 * puede llevar la del controlador: sin quitarlas, cada actualización del sistema parecería una gráfica nueva.
 */
export const modeloDe = (nombre) => limpia(nombre).replace(/\bbuild \w+/g, ' ').replace(/-?\bv?\d+\.\d[\w.+~-]*/g, ' ').replace(/[\s,()]+/g, ' ').trim();

const de = (marca, clase, integrada = false) => ({ marca, clase, integrada });

function nvidia(n) {
  const f = (clase) => de('nvidia', clase);
  if (/tegra|nouveau|\bnv1[0-9a-f]{2}\b/.test(n)) return f('baja');
  if (/titan/.test(n)) return f(/titan (?:black|z\b)/.test(n) ? 'media' : 'alta');
  // profesionales: Quadro, RTX A2000, RTX 4000 Ada, RTX PRO 5000, T1000… acaban en ceros
  let m = /\b(?:rtx|quadro)(?: pro)?(?: rtx)? (a|p|m|k|t|gp|gv)?(\d{1,2})(00|000)\b/.exec(n);
  if (m && !/geforce/.test(n)) {
    const serie = m[1] || '', v = Number(m[2] + m[3]);
    if (/^(?:k|m)$/.test(serie)) return f(v >= 5000 ? 'media' : 'baja');
    if (serie === 'p') return f(v >= 5000 ? 'alta' : v >= 3000 ? 'media' : 'baja');
    if (serie === 't') return f(v >= 1200 ? 'media' : 'baja');
    if (/^g[pv]$/.test(serie)) return f('alta');
    if (!/rtx/.test(n)) return f('baja'); // Quadro 600, Quadro 4000: de antes de 2013
    return f(v >= 3000 ? 'alta' : 'media');
  }
  if (/quadro|\bnvs\b/.test(n)) return f('baja'); // P620, K420…
  if (/\bt(?:4|10)\b|\bt(?:1200|2000)\b/.test(n)) return f('media');
  if (/\bt(?:400|500|550|600|1000)\b/.test(n)) return f('baja');
  m = /\brtx (\d)0(\d0)\b ?(ti|super)?/.exec(n);
  if (m) {
    const gama = Number(m[2]);
    if (gama <= 50) return f('media'); // 2050, 3050, 4050 y 5050, casi siempre de portátil
    return f(gama === 60 && m[1] === '2' && m[3] !== 'super' ? 'media' : 'alta');
  }
  m = /\bgtx (\d{3,4})(m?)\b ?(ti|super)?/.exec(n);
  if (m) {
    const v = Number(m[1]);
    if (v >= 1000) return f(v === 1080 && m[3] === 'ti' ? 'alta' : v >= 1060 && v !== 1630 ? 'media' : 'baja');
    return f(v >= 970 && (v === 980 || !m[2]) ? 'media' : 'baja');
  }
  if (/\b(?:mx ?\d{3}|gt \d{3,4}|gts \d{3}|geforce \d{3,4}m?x?a?)\b/.test(n)) return f('baja');
  return de('nvidia', null);
}

function amd(n) {
  const f = (clase, integrada = false) => de('amd', clase, integrada);
  if (/custom gpu|vangogh|sephiroth/.test(n)) return f('baja', true); // Steam Deck y otras consolas portátiles
  if (/\b80[56]0s\b/.test(n)) return f('media', true); // Ryzen AI Max: la integrada que rinde como una dedicada
  if (/\brx vega m\b/.test(n)) return f('baja');
  if (/\bvega ?(?:56|64)\b|radeon vii|\brx vega\b(?! ?\d)/.test(n)) return f(/vii/.test(n) ? 'alta' : 'media');
  if (/\bvega ?\d{1,2}\b/.test(n)) return f('baja', true); // Vega 3 a 11, también las que se hacen llamar «RX Vega 10»
  let m = /\brx (\d{3,4})(m|s|x)?\b ?(xt|xtx|gre)?/.exec(n);
  if (m) {
    const v = Number(m[1]), movil = m[2] === 'm' || m[2] === 's';
    if (v < 1000) return f([470, 480, 570, 580, 590].includes(v) ? 'media' : 'baja');
    if (v >= 9000) return f('alta');
    if (v >= 7000) return f(v >= 7600 && !(movil && v < 7700) ? 'alta' : 'media');
    if (v >= 6000) return f(v >= (movil ? 6700 : 6650) || (v === 6600 && !!m[3] && !movil) ? 'alta' : 'media');
    return f(v === 5700 && !!m[3] ? 'alta' : 'media'); // serie 5000
  }
  m = /radeon pro (?:vega )?(?:w|wx )?(\d{3,4})/.exec(n);
  if (m) { // de los Mac con Intel y de estaciones de trabajo
    const v = Number(m[1]);
    if (/pro w\d/.test(n)) return f(v >= 6800 ? 'alta' : v >= 5500 ? 'media' : 'baja');
    if (/pro wx/.test(n)) return f(v >= 7100 ? 'media' : 'baja');
    return f(v >= 5000 || (v >= 570 && v <= 580) ? 'media' : 'baja');
  }
  if (/\br9 (?:290|390|fury|nano)|\br9 fury|\bfury\b/.test(n)) return f('media');
  if (/navi ?(?:21|22|31|32|48)\b/.test(n)) return f('alta');
  if (/navi ?(?:1\d|23|33|44)\b/.test(n)) return f('media');
  if (/\b(?:r[579]|hd) ?\d{3,4}|firepro|firegl|\bpolaris ?\d/.test(n)) return f('baja');
  // lo que queda sin número propio es la que va dentro del procesador: «Radeon Graphics», «Radeon 780M Graphics»
  if (/radeon(?: \d{3}m)?(?: r\d)?(?: vega)? graphics|\b[678]\d0m\b|renoir|cezanne|lucienne|barcelo|raven|picasso|rembrandt|raphael|phoenix|mendocino|hawk|strix|krackan|gfx1[01]\d/.test(n)) return f('baja', true);
  return de('amd', null);
}

function apple(n) {
  const m = /apple (m|a)(\d+)\b ?(pro|max|ultra)?/.exec(n);
  if (!m) return de('apple', null, true); // «Apple GPU»: Safari no dice cuál
  return de('apple', m[1] === 'm' && m[3] ? 'alta' : 'media', true);
}

/**
 * @param {string} nombre lo que devuelve WebGL (UNMASKED_RENDERER_WEBGL o RENDERER)
 * @param {{vendor?:string, architecture?:string, isFallbackAdapter?:boolean}|null} [info] GPUAdapterInfo, si el juego va a dibujar con WebGPU
 * @returns {{clase:'sin'|'baja'|'media'|'alta'|null, marca:string|null, integrada:boolean, disfrazado:boolean}}
 */
export function clasifica(nombre, info = null) {
  const n = limpia(nombre), v = limpia(info?.vendor), a = limpia(info?.architecture);
  // Con dos gráficas, WebGL puede ir por una y WebGPU por la otra. Si se da la segunda es porque el juego va a dibujar con ella: el nombre de la
  // primera no dice nada, y se empieza como con cualquiera que no se conozca
  const real = !info?.isFallbackAdapter && /^(?:nvidia|amd|intel|apple)$/.test(v) ? v : null;
  const otra = (marca) => (real && marca !== real ? { ...de(real, null, real === 'apple'), disfrazado: false } : null);
  const software = SOFTWARE.test(n) || (!n && (info?.isFallbackAdapter || SOFTWARE.test(a)));
  if (software) return otra(null) || { clase: 'sin', marca: null, integrada: false, disfrazado: false };
  // Firefox junta los modelos en unos pocos y lo dice; Safari llama igual a todas
  const disfrazado = /or similar|\bapple gpu\b/.test(n);
  let r = null;
  if (/nvidia|geforce|quadro|nouveau/.test(n)) r = nvidia(n);
  else if (/intel/.test(n)) r = de('intel', /\barc\b/.test(n) ? 'media' : 'baja', !/\barc (?:pro )?[ab]\d{2,3}/.test(n));
  else if (/radeon|\bamd\b|\bati\b|radv/.test(n)) r = amd(n);
  else if (/apple/.test(n)) r = apple(n);
  else if (/adreno|mali|powervr|xclipse|videocore|\bv3d\b|immortalis|maleoon/.test(n)) r = de('movil', 'baja', true);
  else if (/virgl|svga3d|vmware|virtualbox|parallels/.test(n)) r = de('virtual', 'baja');
  // sin nombre que valga: la familia que da WebGPU
  if (!r && v) {
    if (v === 'intel') r = de('intel', /hpg/.test(a) ? 'media' : 'baja', !/hpg/.test(a));
    else if (/qualcomm|arm|img/.test(v)) r = de('movil', 'baja', true);
    else if (/nvidia|amd|apple/.test(v)) r = de(v, null, v === 'apple');
  }
  if (['nvidia', 'amd', 'intel', 'apple'].includes(r?.marca) && otra(r.marca)) return otra(r.marca);
  r ??= de(null, null);
  // Con el modelo disfrazado solo se puede fiar uno de «Intel» y de los nombres que Firefox reserva para lo viejo: bajo los demás va de la
  // peor a la mejor
  const viejo = r.clase === 'baja' && (r.marca === 'nvidia' || /\bhd \d/.test(n));
  if (disfrazado && r.marca !== 'intel' && !viejo) r = { ...r, clase: null };
  return { ...r, disfrazado };
}
