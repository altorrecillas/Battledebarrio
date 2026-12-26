// Mapas del juego: identidad (textos de la interfaz) y aspecto propio (cielo, neblina, imagen, alcance de cámara).
// Los datos y la geometría de cada uno están en public/assets/env/maps/<id>.{json,glb,…} (docs/assets/WORLD.md).
//
// look.sky    → opciones de createSky() (src/world/sky.js); el HDRI es siempre public/assets/env/hdri/<id>_sky*
// look.postFX → se mezcla sobre los valores de serie de World.js
// look.far    → plano lejano de la cámara (m): los mapas con horizonte modelado necesitan más
// look.norte  → hacia dónde cae el norte en los ejes del mapa, en grados (0 = −z, 90 = +x); de serie, −z. Lo usa el minimapa
// look.luz    → se mezcla sobre LIGHT de World.js (curva de la luz horneada); `emision`: por cuánto se multiplica lo que brilla
// look.noche  → 1 con las luces de noche encendidas, 0 apagadas: lo leen los materiales mp_rotulos, mp_luz y mp_lona
// look.mojado → 0–1: agua sobre los suelos con `charco` en su ficha (materials.json)
// DEFAULT_MAP: el principal, con el que arranca el juego. El menú los enseña en el orden de MAPS.
import { publicado } from '../core/descarga.js';

export const DEFAULT_MAP = 'albanchez';

export const MAPS = {
  albanchez: {
    id: 'albanchez',
    name: 'Albanchez',
    place: 'Sierra de los Filabres, Almería',
    article: 'Albanchez',
    desc: 'El pueblo de verdad, a escala 1:1: la Cuesta de los Caños, la Plaza de España y la torre de la iglesia sobre los tejados.',
    traits: ['Cuestas de más del 25 %', 'Callejones de 3 m', 'Tarde de verano'],
    look: {
      far: 16000,
      flatGround: false, // 38 m de desnivel: la suciedad de la base de los muros sale solo del mapa de desgaste
      sky: {
        // aire seco de sierra: poca neblina cerca, azulada y con mucho alcance para dar distancia a las montañas
        fogDensity: 0.00007, fogHeight: 900, fogColor: [0.5, 0.6, 0.76], fogSunColor: [0.95, 0.88, 0.78], fogMax: 0.72,
        cloudCover: 0.86, cirrusCover: 0.42, cirrusAlpha: 0.2,
      },
      postFX: {
        contrast: 1.06, saturation: 1.05,
        shadowTint: [0.95, 0.98, 1.06], highlightTint: [1.03, 1.0, 0.96],
      },
    },
  },
  calle_del_sol: {
    id: 'calle_del_sol',
    name: 'Calle del Sol',
    place: 'Barrio mediterráneo',
    article: 'la Calle del Sol',
    desc: 'Callejones estrechos, una plaza abierta, un bar con dos entradas y balcones con vistas a todo.',
    traits: ['Tres calles', 'Interiores', 'Hora dorada'],
    look: {},
  },
};

// Ejes girados de los mapas de la costa (docs/maps/miami_platja/PLAN.md §2.1): el norte cae a 90° menos el rumbo de +x
const PLAZA = { far: 4000, flatGround: false, norte: 90 - 33.7 };

/** Mapas de prueba: se abren con ?map=<id> y no salen en el menú. */
export const PRUEBAS = {
  // trozo de 40 × 40 m de la plaza con las dos luces: la misma geometría, con otro cielo y otro horneado
  mp_corte_noche: {
    id: 'mp_corte_noche', name: 'La plaza, de noche', place: 'Costa de Tarragona', article: 'la plaza', desc: '', traits: [],
    look: {
      ...PLAZA, noche: 1,
      luz: {
        giGain: 1.15, giRef: 1, giGamma: 0.86, giFloor: [0.004, 0.006, 0.012], soRef: 0.45, propsEnv: 1, emision: 0.3,
        contraluz: 0.55, minimo: 0.05, rellenoArma: 0.25, humo: [0.13, 0.12, 0.13], halo: 1,
      },
      sky: { fogDensity: 0.0016, fogHeight: 70, fogColor: [0.035, 0.045, 0.1], fogSunColor: [0.17, 0.085, 0.06], fogMax: 0.4 },
      postFX: {
        exposure: 1.1, autoExposure: { refLum: 0.15, strength: 0.3, min: 0.8, max: 1.5 }, bloom: { strength: 0.09, radius: 0.6, threshold: 2.4 },
        contrast: 1.05, saturation: 1.04, shadowTint: [0.97, 0.99, 1.04], highlightTint: [1.02, 1, 0.98],
      },
    },
  },
  mp_corte_dia: {
    id: 'mp_corte_dia', name: 'La plaza, de mañana', place: 'Costa de Tarragona', article: 'la plaza', desc: '', traits: [],
    look: {
      ...PLAZA, noche: 0,
      luz: { contraluz: 0 },
      sky: { fogDensity: 0.00035, fogHeight: 220, fogColor: [0.46, 0.5, 0.58], fogSunColor: [1, 0.86, 0.66], fogMax: 0.5 },
      postFX: { exposure: 0.88, contrast: 1.11, saturation: 1.07, shadowTint: [1, 1, 1], highlightTint: [1.035, 1, 0.945] },
    },
  },
  // la plaza entera (200 × 300 m), de noche: en construcción, sin publicar
  mp_plaza: {
    id: 'mp_plaza', name: 'Plaza de Tarragona', place: 'Costa de Tarragona', article: 'la plaza', desc: '', traits: [],
    look: {
      ...PLAZA, noche: 1,
      luz: {
        giGain: 1.15, giRef: 1, giGamma: 0.86, giFloor: [0.004, 0.006, 0.012], soRef: 0.45, propsEnv: 1, emision: 0.3,
        contraluz: 0.55, minimo: 0.05, rellenoArma: 0.25, humo: [0.13, 0.12, 0.13], halo: 1,
      },
      sky: { fogDensity: 0.0016, fogHeight: 70, fogColor: [0.035, 0.045, 0.1], fogSunColor: [0.17, 0.085, 0.06], fogMax: 0.4 },
      postFX: {
        exposure: 1.1, autoExposure: { refLum: 0.15, strength: 0.3, min: 0.8, max: 1.5 }, bloom: { strength: 0.09, radius: 0.6, threshold: 2.4 },
        contrast: 1.05, saturation: 1.04, shadowTint: [0.97, 0.99, 1.04], highlightTint: [1.02, 1, 0.98],
      },
    },
  },
};

const ficha = (id) => (Object.hasOwn(MAPS, id ?? '') ? MAPS[id] : Object.hasOwn(PRUEBAS, id ?? '') ? PRUEBAS[id] : null);

/** Id válido y conocido (también los de prueba), o el mapa por defecto. */
export const mapId = (id) => (ficha(id) ? id : DEFAULT_MAP);

/** Ficha del mapa (los desconocidos se llaman como su id). */
export const mapInfo = (id) => ficha(id) ?? { id, name: id || '—', place: '', article: id || '', desc: '', traits: [], look: {} };

const BASE = import.meta.env.BASE_URL || '/';
const avail = new Map();
/** ¿Están publicados los datos del mapa? (el servidor de desarrollo contesta HTML a lo que no existe) */
export function mapAvailable(id) {
  if (!avail.has(id)) {
    avail.set(id, publicado(`${BASE}assets/env/maps/${id}.json`) ? Promise.resolve(true) : fetch(`${BASE}assets/env/maps/${id}.json`, { method: 'HEAD' })
      .then((r) => r.ok && /json/.test(r.headers.get('content-type') || ''))
      .catch(() => false));
  }
  return avail.get(id);
}
