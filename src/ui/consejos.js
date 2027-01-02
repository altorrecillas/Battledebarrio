// Los consejos de la pantalla de carga. Todos comprobados en el código: si se cambia un número o una regla del juego, se cambia aquí.
// Las teclas salen con tecla(): enseña la del teclado o el botón del mando según lo que se esté usando, con el esquema elegido.
// R y M: lo que solo vale con teclado y ratón, y lo que solo vale con mando.
import { tecla as T } from './glifos.js';

const R = (html) => `<span class="nm-raton">${html}</span>`, M = (html) => `<span class="nm-mando">${html}</span>`;

const TODOS = () => [
  // player/Player.js y config.js (PLAYER)
  `Corriendo, pulsa ${T('crouch')} y te deslizas: entras a cubierto de golpe y eres un blanco mucho más bajo.`,
  `Delante de un muro bajo, un coche o una jardinera, pulsa ${T('jump')} para encaramarte.`,
  'A los cuatro segundos sin recibir daño empiezas a recuperarte. Ponte a cubierto y espera.',
  'Al reaparecer, durante un segundo y medio las balas te quitan solo la cuarta parte.',
  // weapons/WeaponDefs.js y WeaponSystem.js
  'Recarga antes de vaciar el cargador: con el fusil, el subfusil y la pistola es más rápido y te llevas una bala de más.',
  `Sin balas y con un enemigo delante, saca la pistola con ${T('swap')}: es mucho más rápido que recargar.`,
  `Apunta con ${T('ads')}: desde la cadera las balas se abren mucho más, y más aún si te mueves o saltas.`,
  'Agachado disparas más recto: el arma sube menos y las balas se abren menos.',
  `El TORO-7 dispara en automático o tiro a tiro. Cámbialo con ${T('fireMode')}: de lejos gastas menos y aciertas más.`,
  'El CHISPA-9 manda a menos de doce metros. De ahí en adelante cada bala hace menos daño.',
  'Con la TRUENO-12 hay que acercarse: a quince metros cada perdigón hace casi la mitad de daño.',
  'Un tiro del HALCÓN-338 en el cuerpo o en la cabeza basta, esté donde esté el enemigo. En un brazo o en una pierna, no.',
  `Con la mira del HALCÓN-338, mantén ${T('holdBreath')} para aguantar la respiración: se queda casi quieta unos cuatro segundos.`,
  'En la cabeza, una bala hace un 60 % más de daño. La del HALCÓN-338, el doble.',
  `El cuchillo, ${T('melee')}, mata de un golpe.`,
  `Mantén ${T('grenade')} para cocinar la granada. Estalla a los tres segundos y medio de quitar la anilla, también en la mano.`,
  // ai/BotManager.js
  'Los enemigos se apartan de las granadas que oyen rebotar cerca. Si la cocinas un poco, no les da tiempo.',
  'Agachado casi no se te oye: a la carrera, tus pasos llegan casi cinco veces más lejos.',
  'De las armas de fuego, la BRAVO-45 es la que menos lejos se oye. La que más, el HALCÓN-338.',
  'Cuando te disparan, los compañeros que tienes cerca se enteran de dónde está quien lo ha hecho.',
  // weapons/ArmasSuelo.js
  `El arma de quien cae se queda veinte segundos en el suelo. ${R(`Con ${T('interact')} la cambias`)}${M(`Mantén ${T('interact')} y la cambias`)} por la tuya.`,
  'Pasa por encima de un arma como la tuya y te quedas con su munición.',
  // ui/HUD.js, game/Killstreaks.js y combat/Combat.js
  'En el minimapa salen los enemigos que acaban de disparar, aunque no los tengas a la vista.',
  `Tres bajas sin morir te dan el CHIVATO; cinco, el MORTERO; siete, el BOMBARDEO. Se usan con ${T('streak')}.`,
  'El CHIVATO enseña en el minimapa a todos los enemigos durante medio minuto.',
  'Tus balas no hieren a tus compañeros. Tu propia granada, a ti sí.',
  // world/Sueltos.js, ui/PauseMenu.js
  `Sensibilidad, campo de visión y sonido se pueden cambiar a mitad de partida: ${T('pause')} y Ajustes.`,
];

let orden = [];
/** El siguiente (html). Salen barajados y no se repite ninguno hasta que han salido todos. */
export function consejo() {
  const l = TODOS(); // se escribe al pedirlo: las teclas, como estén en ese momento
  if (!orden.length) {
    orden = l.map((_, i) => i);
    for (let i = l.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [orden[i], orden[j]] = [orden[j], orden[i]]; }
  }
  return l[orden.pop()];
}
