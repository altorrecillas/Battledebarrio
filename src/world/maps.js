// Mapas del juego: identidad (textos de la interfaz) y aspecto propio (cielo, neblina, imagen, alcance de cámara).
// Los datos y la geometría de cada uno están en public/assets/env/maps/<id>.{json,glb,…} (docs/assets/WORLD.md).
//
// look.sky    → opciones de createSky() (src/world/sky.js); el HDRI es siempre public/assets/env/hdri/<id>_sky*
// look.postFX → se mezcla sobre los valores de serie de World.js
// look.far    → plano lejano de la cámara (m): los mapas con horizonte modelado necesitan más
// DEFAULT_MAP: el principal, con el que arranca el juego. El menú los enseña en el orden de MAPS.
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

/** Id válido y conocido, o el mapa por defecto. */
export const mapId = (id) => (id && Object.hasOwn(MAPS, id) ? id : DEFAULT_MAP);

/** Ficha del mapa (los desconocidos, p. ej. uno de pruebas, se llaman como su id). */
export const mapInfo = (id) => (Object.hasOwn(MAPS, id ?? '') ? MAPS[id] : { id, name: id || '—', place: '', article: id || '', desc: '', traits: [], look: {} });

const BASE = import.meta.env.BASE_URL || '/';
const avail = new Map();
/** ¿Están publicados los datos del mapa? (el servidor de desarrollo contesta HTML a lo que no existe) */
export function mapAvailable(id) {
  if (!avail.has(id)) {
    avail.set(id, fetch(`${BASE}assets/env/maps/${id}.json`, { method: 'HEAD' })
      .then((r) => r.ok && /json/.test(r.headers.get('content-type') || ''))
      .catch(() => false));
  }
  return avail.get(id);
}
