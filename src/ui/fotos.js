// Fotos de los mapas a pantalla entera: el fondo del menú cuando el mapa no está cargado y el de la pantalla de carga.
//   const f = new Fotos(caja);   la caja la coloca quien la usa (el sitio lo da su CSS; las fotos la llenan)
//   f.pon('mp_plaza')  → promesa: ya está puesta, por encima de la de antes y con fundido     f.pon(null)  las quita: se ve lo que haya detrás
//   f.id               el mapa de la foto que se ve, o null
//   traeFoto(id)       la va bajando, para que al ponerla no haya que esperar
// Son public/assets/ui/maps/<id>_fondo.webp, de 2560 × 1440 (cómo se hacen: tools/test/fondos.mjs). Si un mapa no la tiene, la de su tarjeta.
import { el } from './dom.js';
import { publicado, EDICION } from '../core/descarga.js';
import './fotos.css';

const DIR = `${import.meta.env.BASE_URL || '/'}assets/ui/maps/`;

/** La foto de la tarjeta, de 1680 × 720. */
export const fotoTarjeta = (id) => `${DIR}${id}.jpg`;

const rutas = (id) => {
  const grande = `${DIR}${id}_fondo.webp`;
  return EDICION && !publicado(grande) ? [fotoTarjeta(id)] : [grande, fotoTarjeta(id)]; // con lista ya se sabe si está
};

/** Deja en `img` la primera que haya, lista para pintarse. false: ninguna. */
async function carga(img, id) {
  for (const src of rutas(id)) {
    img.src = src;
    try { await img.decode(); return true; } catch { /* la siguiente */ }
  }
  return false;
}

const traidas = new Map();
export function traeFoto(id) {
  if (!traidas.has(id)) { const img = new Image(); traidas.set(id, carga(img, id)); }
  return traidas.get(id);
}

export class Fotos {
  constructor(caja) {
    this.caja = caja;
    this.id = null;
    this._ya = Promise.resolve();
    this._n = 0;
  }

  /** ms: lo que dura el fundido. */
  pon(id, ms = 700) {
    if (id === this.id) return this._ya;
    this.id = id;
    const n = ++this._n;
    return (this._ya = this._cambia(id, ms, n));
  }

  async _cambia(id, ms, n) {
    const img = id && el('img', { alt: '', draggable: 'false', class: n % 2 ? 'par' : '' });
    const hay = !!img && await carga(img, id);
    if (n !== this._n) return; // mientras llegaba se ha pedido otra
    const antes = [...this.caja.children];
    if (hay) { // la nueva entra por encima y la de antes se queda debajo hasta que la tapa: nunca se ve el fondo a medias
      this.caja.append(img);
      img.animate([{ opacity: 0 }, { opacity: 1 }], { duration: ms, easing: 'ease-in-out' });
      setTimeout(() => { for (const x of antes) x.remove(); }, ms + 60);
    } else {
      for (const x of antes) x.animate([{ opacity: getComputedStyle(x).opacity }, { opacity: 0 }], { duration: ms, easing: 'ease-in-out', fill: 'forwards' });
      setTimeout(() => { for (const x of antes) x.remove(); }, ms + 20);
    }
  }
}
