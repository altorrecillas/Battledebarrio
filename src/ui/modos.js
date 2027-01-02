// Los modos de juego como se cuentan en el menú y en la pantalla de carga. Las reglas de verdad están en src/game/Match.js (MODES).
// equipos: se juega con los Lobos contra los Cuervos · {n}: cuántos son sin equipos, que depende del mapa (cuantos)
import { reglas } from '../game/Match.js';

export const MODOS = [
  { id: 'tdm', k: 'EQUIPOS', t: 'Duelo por equipos', d: 'Los Lobos contra los Cuervos. El primer equipo en llegar a 75 bajas gana.', m: '6 contra 6 · a 75 bajas · 10 min', equipos: true },
  { id: 'ffa', k: 'LIBRE', t: 'Todos contra todos', d: 'Sin aliados. El primero en llegar a 30 bajas se lleva la partida.', m: '{n} jugadores · a 30 bajas · 10 min' },
  { id: 'practice', k: 'ENTRENAMIENTO', t: 'Práctica', d: 'Calienta contra cuatro Cuervos, sin límite de tiempo ni de bajas.', m: 'Contra 4 Cuervos · sin límite', equipos: true },
];

/** La última línea de un modo, la de cuántos son, a cuántas bajas y cuánto dura, en ese mapa. Es lo único que se lee en la tarjeta de «Jugar». */
export const cuantos = (modo, mapa) => modo.m.replace('{n}', () => reglas(modo.id, mapa).bots + 1);
