// Avisos de la calidad automática (src/core/Equipo.js), de pestaña repetida (src/core/Turno.js) y de mando sin reconocer: el de pantalla entera y la tarjeta del menú.
// Se cargan solo si hacen falta. Con mando y con teclado los atiende NavegaMando.js, que los encuentra por su clase.
import { el, uiRoot, uiSound } from './dom.js';
import './ajustesGraficos.css';

/**
 * Pantalla entera, por encima de la de carga. Se resuelve con true cuando el jugador decide seguir; con sigue = false no hay cómo.
 * antes: promesa que, si se cumple primero, quita el aviso sola (y se resuelve con lo que traiga)
 */
export function espera({ titulo, texto, sigue = true, boton = 'Seguir de todos modos', antes = null }) {
  return new Promise((sigamos) => {
    const cf = el('div.bdb-ui.av-entera', { role: 'alertdialog' }), caja = el('div');
    caja.append(el('h4', { text: titulo }), el('p', { text: texto }));
    if (sigue) {
      const b = el('button.bdb-btn', { type: 'button', text: boton });
      b.addEventListener('click', () => { cf.remove(); sigamos(true); });
      caja.append(b);
    }
    antes?.then((v) => { cf.remove(); sigamos(v); });
    cf.append(caja);
    document.body.appendChild(cf); // fuera de #ui-root, que queda por debajo de la pantalla de carga
  });
}

let puesta = null;
/** Tarjeta abajo a la derecha del menú (o de la pausa). botones: [texto, alPulsar]. Se va sola al empezar una partida o seguir con ella; hay una como mucho. */
export function tarjeta({ titulo = '', texto, botones = [], bus = null }) {
  puesta?.();
  const t = el('div.bdb-ui.av-tarjeta', { role: 'status' });
  if (titulo) t.append(el('h4', { text: titulo }));
  t.append(el('p', { text: texto }));
  const fila = el('div.av-botones');
  const quita = () => { t.remove(); for (const off of offs) off?.(); if (puesta === quita) puesta = null; };
  const offs = [bus?.on('ui:menu', (e) => { if (!e?.open) quita(); }), bus?.on('ui:pause', (e) => { if (!e?.paused) quita(); })];
  for (const [nombre, alPulsar] of botones) {
    const b = el('button.bdb-btn', { type: 'button', text: nombre });
    b.addEventListener('click', () => { uiSound(bus, 'click'); quita(); alPulsar?.(); });
    fila.append(b);
  }
  t.append(fila);
  uiRoot().appendChild(t);
  puesta = quita;
}

const dichos = new Set();
/** El mando está, pero no se sabe qué botón es cada uno: se ofrece decírselo al juego. Una vez por mando. */
export function mandoSinReconocer({ mando, bus, alAsignar }) {
  if (!mando?.conectado || mando.reconocido || dichos.has(mando.id) || document.querySelector('.ma-estado')) return; // con la pestaña Mando abierta ya lo está viendo
  dichos.add(mando.id);
  tarjeta({ titulo: 'Mando sin reconocer', texto: `El juego ve «${mando.nombre}», pero no sabe qué botón es cada uno y puede que estén cambiados. Se arregla en un minuto, pulsándolos uno a uno.`,
    botones: [['Asignar botones', alAsignar], ['Ahora no']], bus });
}
