// Mando de carga del procesador: tres niveles que solo cambian números que el juego ya lee en cada fotograma. Ni un sombreador ni un búfer
// nuevo, así que se puede mover en plena partida sin que se note. La calidad (Engine.setQuality) alivia a la gráfica; esto, al procesador.
//
// Quién lo mueve: el regulador (Gobernador.js) si «Carga del procesador» está en Automática, o el jugador desde Ajustes.
// Lo que no se toca en ningún nivel: el contorno del rival, su animación de cerca, su sombra hasta 25 m, cuántos soldados hay y lo que piensan.
//
// Para enganchar otro número: importar CARGA y leerlo donde se use, sin guardarlo (`if (d < CARGA.sombraCuerpo)`). Lo que ya es una propiedad de
// un objeto del juego se pone en `aplica`. Los números son los de docs/research/rendimiento_dispositivos.md: cada uno se mide con
// el `interruptor` del banco antes de darlo por bueno, y el que ahorre menos de 0,3 ms se quita.

export const NIVELES = ['completa', 'aliviada', 'minima'];
/** Los que usa la automática y enseña Ajustes. */
export const AUTOMATICOS = NIVELES;

export const TABLA = {
  completa: {
    sombraCuerpo: 45, sombraEquipo: 30, sombraArma: 12, // m hasta los que un soldado da sombra
    ritmoSombras: null, // cada cuántos fotogramas se rehace cada capa de sombra; null = lo que traiga SunShadows
    piezas: 1, // por cuánto se multiplica la distancia a la que dejan de dibujarse las piezas pequeñas
    animacion: [14, 32, 60], // m: hasta el primero, un soldado se anima en todos los fotogramas; luego, uno de cada 2, 3 y 4
    munecos: 4, // cuerpos cayendo a la vez con física
    minimapa: 40, // veces por segundo
  },
  aliviada: {
    sombraCuerpo: 32, sombraEquipo: 18, sombraArma: 8,
    ritmoSombras: { 4: [1, 2, 4, 8], 3: [1, 3, 8], 2: [1, 6] },
    piezas: 0.8, animacion: [12, 24, 45], munecos: 3, minimapa: 20,
  },
  minima: {
    sombraCuerpo: 25, sombraEquipo: 10, sombraArma: 5,
    ritmoSombras: { 4: [1, 2, 4, 8], 3: [1, 3, 8], 2: [1, 6] },
    piezas: 0.6, animacion: [10, 20, 40], munecos: 2, minimapa: 20,
  },
};

/** Los números vigentes. Es siempre el mismo objeto: se puede importar una vez y leer en cada fotograma. */
export const CARGA = { nivel: 'completa', ...TABLA.completa };

/** Cambia de nivel. Devuelve true si ha cambiado algo. */
export function pon(nivel) {
  if (!TABLA[nivel] || CARGA.nivel === nivel) return false;
  Object.assign(CARGA, TABLA[nivel], { nivel });
  return true;
}

const deFabrica = new WeakMap(); // objeto → el número que traía antes de tocarlo
const original = (o, k) => { if (!deFabrica.has(o)) deFabrica.set(o, o[k]); return deFabrica.get(o); };

/**
 * Lo que ya vive en objetos del juego. Se llama de vez en cuando (Gobernador.js), porque las sombras se rehacen al cambiar de calidad y de mapa.
 * @param {{ sombras?: {cascades:number, list:{i:number, every:number}[]}|null, munecos?: {max:number}|null }} j
 */
export function aplica({ sombras = null, munecos = null } = {}) {
  for (const c of sombras?.list || []) {
    const de = original(c, 'every');
    c.every = CARGA.ritmoSombras?.[sombras.cascades]?.[c.i] ?? de;
  }
  if (munecos) munecos.max = Math.min(original(munecos, 'max'), CARGA.munecos);
}
