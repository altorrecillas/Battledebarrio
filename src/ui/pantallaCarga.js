// La pantalla de carga de un mapa: viste #loading (index.html) con su foto, sus textos, el modo de juego y los consejos.
//   await vistePantalla({ mapa, modo, tipo })   mapa: ficha de world/maps.js o su id · modo: el de Match.MODES o su id (sin él no sale)
//                                               tipo: 'carga', o 'despliegue' si el mapa ya está cargado (dura poco: sin consejos)
//   vistePantalla(null)                         la deja como al arrancar: el título y la barra
// Se llama antes de enseñarla. La promesa se cumple con la foto puesta, o a los 400 ms: después el hilo puede quedarse ocupado sin que se note.
// La barra, el mensaje, los megas y los avisos con sus botones son cosa de main.js, aquí solo se les da aspecto (pantallaCarga.css).
import { el, TEAM_UI } from './dom.js';
import { Fotos } from './fotos.js';
import { MODOS, cuantos } from './modos.js';
import { consejo } from './consejos.js';
import { mapInfo } from '../world/maps.js';
import './pantallaCarga.css';

const TURNO = 8500; // ms de cada consejo: los más largos tienen unas veinte palabras
const marco = document.getElementById('loading');
let fotos = null, datos = null, texto = null, puesta = '', reloj = 0;

function monta() {
  const caja = el('div.fotos');
  marco.prepend(caja, el('div.lo-velo'));
  fotos = new Fotos(caja);
  datos = el('div.lo-datos');
  marco.querySelector('.lo-pie').before(datos);
  const c = el('div.lo-consejo', null, [el('b', { text: 'Consejo' }), (texto = el('span'))]);
  marco.querySelector('.lo-dos').prepend(c);
  // con un aviso, Intro vale para lo primero que se ofrezca sin tener que buscarlo
  new MutationObserver(() => {
    if (marco.classList.contains('aviso')) setTimeout(() => marco.querySelector('#loading-retry').focus({ preventScroll: true }));
  }).observe(marco, { attributes: true, attributeFilter: ['class'] });
}

const ficha = (m) => el('div.lo-ficha', null, [
  m.place && el('div.lo-lugar', { text: m.place }),
  el('h2', { text: m.name, class: m.name.length > 12 ? 'larga' : '' }),
  m.desc && el('p', { text: m.desc }),
  m.traits?.length > 0 && el('div.lo-rasgos', null, m.traits.map((t) => el('span', { text: t }))),
]);

const bando = (t, que) => el('div', { style: `--c:${TEAM_UI[t].color};--ct:${TEAM_UI[t].text}` }, [el('span', { text: que }), el('b', { text: TEAM_UI[t].name })]);
const juego = (j, mapa) => el('div.lo-modo', null, [
  el('div.lo-k', { text: 'Modo de juego' }), el('h3', { text: j.t }), el('p', { text: j.d }), el('div.lo-m', { text: cuantos(j, mapa) }),
  j.equipos && el('div.lo-bandos', null, [bando('A', 'Tu equipo'), bando('B', 'Rivales')]),
]);

function siguiente() {
  if (marco.classList.contains('hidden') || document.hidden) return;
  texto.innerHTML = consejo();
  texto.animate?.([{ opacity: 0 }, { opacity: 1 }], 350);
}

export function vistePantalla(que) {
  clearInterval(reloj);
  if (!que) {
    marco.classList.remove('mapa');
    fotos?.pon(null, 0);
    puesta = '';
    return Promise.resolve();
  }
  if (!fotos) monta();
  const m = typeof que.mapa === 'string' ? mapInfo(que.mapa) : que.mapa;
  const j = MODOS.find((x) => x.id === (que.modo?.id ?? que.modo)), corta = que.tipo === 'despliegue';
  const firma = `${m.id}|${j?.id}`;
  if (firma !== puesta) {
    puesta = firma;
    datos.replaceChildren(ficha(m), ...(j ? [juego(j, m.id)] : []));
  }
  marco.classList.add('mapa');
  marco.classList.toggle('corta', corta);
  if (!corta) {
    texto.innerHTML = consejo();
    reloj = setInterval(siguiente, TURNO);
  }
  return Promise.race([fotos.pon(m.id, marco.classList.contains('hidden') ? 0 : 500), new Promise((ok) => { setTimeout(ok, 400); })]);
}
