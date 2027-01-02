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
// pueblo      → grupo del menú en el que sale (PUEBLOS). El menú los enseña en el orden de PUEBLOS y de MAPS, y solo los que tienen sus datos
//               publicados (mapasDelMenu). menu: false lo esconde: se sigue abriendo con ?map=<id>
// trozos      → el mapa entero de un pueblo partido en varios: sale él mientras falte alguno por publicar; cuando están todos, salen ellos
// jugadores   → { ffa: 12 }: cuántos son en todos contra todos, contándote a ti; sin él, 8 (src/game/Match.js)
// DEFAULT_MAP: el principal, el que sale marcado la primera vez. Si aún no está publicado, el que lo sustituye (mapaDelMenu).
import { publicado, EDICION } from '../core/descarga.js';

export const DEFAULT_MAP = 'alb_plaza';

/** Los pueblos del menú, en el orden en que salen. Uno sin mapas publicados no sale. */
export const PUEBLOS = [
  { id: 'albanchez', nombre: 'Albanchez', lugar: 'Sierra de los Filabres, Almería' },
  { id: 'miami', nombre: 'Miami Platja', lugar: 'Tarragona' },
  { id: 'barrio', nombre: 'El barrio', lugar: 'Inventado para el juego' },
];

/** Aspecto de Albanchez: el pueblo entero y sus tres trozos. */
const SIERRA = {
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
};

// Ejes girados de los mapas de la costa (docs/maps/miami_platja/PLAN.md §2.1): el norte cae a 90° menos el rumbo de +x
const PLAZA = { far: 4000, flatGround: false, norte: 90 - 33.7 };

/** Aspecto de la plaza de noche: el mapa entero y su trozo de prueba. */
const PLAZA_NOCHE = {
  ...PLAZA, noche: 1,
  luz: {
    giGain: 1.15, giRef: 1, giGamma: 0.86, giFloor: [0.004, 0.006, 0.012], soRef: 0.45, propsEnv: 1, emision: 0.3,
    contraluz: 0.55, minimo: 0.05, trajes: { A: [0.275, 0.53, 1.28], B: [0.43, 0.106, 0.022] },
    destello: 2, onda: 0.2, rellenoArma: 0.25, humo: [0.13, 0.12, 0.13], halo: 1,
  },
  sky: { fogDensity: 0.0016, fogHeight: 70, fogColor: [0.035, 0.045, 0.1], fogSunColor: [0.17, 0.085, 0.06], fogMax: 0.4 },
  postFX: {
    exposure: 1.1, autoExposure: { refLum: 0.15, strength: 0.3, min: 0.8, max: 1.5 }, bloom: { strength: 0.09, radius: 0.6, threshold: 2.4 },
    contrast: 1.05, saturation: 1.04, shadowTint: [0.97, 0.99, 1.04], highlightTint: [1.02, 1, 0.98],
  },
};

export const MAPS = {
  albanchez: {
    id: 'albanchez',
    pueblo: 'albanchez',
    trozos: ['alb_canos', 'alb_plaza', 'alb_parba'],
    name: 'Albanchez',
    place: 'Sierra de los Filabres, Almería',
    article: 'Albanchez',
    desc: 'El pueblo de verdad, a escala 1:1: la Cuesta de los Caños, la Plaza de España y la torre de la iglesia sobre los tejados.',
    traits: ['Cuestas de más del 25 %', 'Callejones de 3 m', 'Tarde de verano'],
    look: SIERRA,
  },
  alb_canos: {
    id: 'alb_canos',
    pueblo: 'albanchez',
    name: 'Los Caños',
    place: 'Albanchez, Almería',
    article: 'Los Caños',
    desc: 'La entrada del pueblo, a escala 1:1: la fuente y el lavadero, la carretera sobre el gran muro y la Cuesta que sube a la escalinata.',
    traits: ['Campo y pueblo', 'Cuestas de más del 25 %', 'Tarde de verano'],
    look: SIERRA,
  },
  alb_plaza: {
    id: 'alb_plaza',
    pueblo: 'albanchez',
    name: 'La Plaza',
    place: 'Albanchez, Almería',
    article: 'la Plaza de Albanchez',
    desc: 'El corazón del pueblo, a escala 1:1: la Plaza de España, el arco del ayuntamiento y la torre de la iglesia sobre los tejados.',
    traits: ['Plaza abierta', 'Callejones de 3 m', 'Tarde de verano'],
    look: SIERRA,
  },
  alb_parba: {
    id: 'alb_parba',
    pueblo: 'albanchez',
    name: 'La Parba',
    place: 'Albanchez, Almería',
    article: 'La Parba',
    desc: 'Las calles largas de arriba, a escala 1:1: cal, cuestas y callejones de 3 m entre la Cuesta y los bancales del este.',
    traits: ['Calles largas', 'Callejones de 3 m', 'Tarde de verano'],
    look: SIERRA,
  },
  // la plaza entera (200 × 300 m), la noche de San Juan. No sale en el menú hasta que sus datos estén publicados
  mp_plaza: {
    id: 'mp_plaza',
    pueblo: 'miami',
    name: 'Plaza de Tarragona',
    place: 'Miami Platja, Tarragona',
    article: 'la plaza',
    desc: 'La noche de San Juan, a escala 1:1: la plaza con la Esfera encendida, la verbena, la pasarela sobre la vía y el barranco que baja al mar.',
    traits: ['De noche', '14 m de desnivel', 'Plaza abierta'],
    look: { ...PLAZA_NOCHE, mojado: 0.5 }, // recién regada para la verbena
  },
  // la cala de les Sirenes, de la arena al paseo. Tampoco sale hasta que sus datos estén publicados
  mp_calas: {
    id: 'mp_calas',
    pueblo: 'miami',
    name: 'Les Cales',
    place: 'Miami Platja, Tarragona',
    article: 'las calas',
    desc: 'Una mañana de septiembre, a escala 1:1: la cala entre acantilados, el agua en la que se puede entrar y el paseo de arriba, a 18 m sobre el mar.',
    traits: ['Junto al mar', '18 m de desnivel', 'Mañana de sol'],
    look: {
      far: 11000, // el mar llega a 8 km
      flatGround: false,
      norte: 90 - 127,
      luz: { contraluz: 0 },
      hojasSinAO: [0.5, 0.3, 10, 26], // en Baja los pinos salían un tercio más claros que en Alta
      sky: { fogDensity: 0.00022, fogHeight: 260, fogColor: [0.5, 0.58, 0.7], fogSunColor: [1, 0.9, 0.74], fogMax: 0.5 },
      postFX: { exposure: 0.86, contrast: 1.1, saturation: 1.05, shadowTint: [1.015, 1, 0.975], highlightTint: [1.03, 1, 0.955] },
    },
  },
  // el barrio de Jaén, la mañana después de un temporal. Tampoco sale hasta que sus datos estén publicados
  mp_jaen: {
    id: 'mp_jaen',
    pueblo: 'miami',
    name: 'Barri de Jaén',
    place: 'Miami Platja, Tarragona',
    article: 'el Barri de Jaén',
    desc: 'La mañana después de un temporal, a escala 1:1: la plaza de caucho azul con su cráter y su torre de juegos, y las calles de casas bajas de alrededor.',
    traits: ['Después del temporal', 'Calles y plaza', 'Casas abiertas'],
    jugadores: { ffa: 12 }, // dieciséis salidas, medidas con doce
    look: {
      far: 4000,
      flatGround: false,
      norte: 90 - 130,
      mojado: 0.7,
      luz: { contraluz: 0 },
      sky: { fogDensity: 0.0002, fogHeight: 240, fogColor: [0.5, 0.57, 0.68], fogSunColor: [1, 0.89, 0.72], fogMax: 0.45 },
      postFX: { exposure: 0.88, contrast: 1.1, saturation: 1.05, shadowTint: [0.97, 1, 1.04], highlightTint: [1.025, 1, 0.965] },
    },
  },
  calle_del_sol: {
    id: 'calle_del_sol',
    pueblo: 'barrio',
    menu: true, // false: no sale en el menú
    name: 'Calle del Sol',
    place: 'Barrio mediterráneo',
    article: 'la Calle del Sol',
    desc: 'Callejones estrechos, una plaza abierta, un bar con dos entradas y balcones con vistas a todo.',
    traits: ['Tres calles', 'Interiores', 'Hora dorada'],
    look: {},
  },
};

/** Mapas de prueba: se abren con ?map=<id> y no salen en el menú. */
export const PRUEBAS = {
  // trozo de 40 × 40 m de la plaza con las dos luces: la misma geometría, con otro cielo y otro horneado
  mp_corte_noche: {
    id: 'mp_corte_noche', name: 'La plaza, de noche', place: 'Costa de Tarragona', article: 'la plaza', desc: '', traits: [],
    look: PLAZA_NOCHE,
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
};

const ficha = (id) => (Object.hasOwn(MAPS, id ?? '') ? MAPS[id] : Object.hasOwn(PRUEBAS, id ?? '') ? PRUEBAS[id] : null);

/** Id válido y conocido (también los de prueba), o el mapa por defecto. */
export const mapId = (id) => (ficha(id) ? id : DEFAULT_MAP);

/** Ficha del mapa (los desconocidos se llaman como su id). */
export const mapInfo = (id) => ficha(id) ?? { id, name: id || '—', place: '', article: id || '', desc: '', traits: [], look: {} };

const BASE = import.meta.env.BASE_URL || '/';
const avail = new Map();
/** ¿Están publicados los datos del mapa? Lo dice la lista de esta versión; en desarrollo no la hay y se pregunta (el servidor contesta HTML a lo que no existe). */
export function mapAvailable(id) {
  if (!avail.has(id)) {
    const hay = publicado(`${BASE}assets/env/maps/${id}.json`);
    avail.set(id, hay || EDICION ? Promise.resolve(hay) : fetch(`${BASE}assets/env/maps/${id}.json`, { method: 'HEAD' })
      .then((r) => r.ok && /json/.test(r.headers.get('content-type') || ''))
      .catch(() => false));
  }
  return avail.get(id);
}

/**
 * Los mapas del menú, por pueblos y en su orden: [{ id, nombre, lugar, mapas: [ficha, …] }, …]. Solo los que tienen sus datos publicados; un
 * pueblo sin ninguno no sale. Uno publicado con la ficha sin `pueblo` sale al final, no desaparece.
 */
export async function mapasDelMenu() {
  const todos = Object.values(MAPS).filter((m) => m.menu !== false);
  const hay = new Set((await Promise.all(todos.map(async (m) => (await mapAvailable(m.id)) && m.id))).filter(Boolean));
  for (const m of todos) { // entero o a trozos, pero no las dos cosas
    if (!m.trozos) continue;
    const completo = m.trozos.every((id) => hay.has(id));
    for (const id of completo || !hay.has(m.id) ? [m.id] : m.trozos) hay.delete(id);
  }
  const salen = todos.filter((m) => hay.has(m.id)), suelto = (m) => !PUEBLOS.some((p) => p.id === m.pueblo);
  for (const m of salen.filter(suelto)) console.warn(`[mapas] ${m.id}: falta \`pueblo\` en su ficha`);
  return [...PUEBLOS.map((p) => ({ ...p, mapas: salen.filter((m) => m.pueblo === p.id) })), { id: 'otros', nombre: 'Otros mapas', lugar: '', mapas: salen.filter(suelto) }]
    .filter((p) => p.mapas.length);
}

/** El mapa que toca: `id` si está en el menú; si no, el principal (un «albanchez» guardado de antes pasa a serlo) o el primero que haya. */
export async function mapaDelMenu(id) {
  const ids = (await mapasDelMenu()).flatMap((p) => p.mapas.map((m) => m.id));
  return [id, DEFAULT_MAP, 'albanchez'].find((x) => ids.includes(x)) ?? ids[0] ?? DEFAULT_MAP;
}
