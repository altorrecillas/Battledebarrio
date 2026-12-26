// Un solo juego a la vez en cada navegador. Dos pestañas abiertas son dos mapas enteros en la gráfica, y se quedan sin memoria las dos.
//
// El turno es un cerrojo del navegador (Web Locks): lo suelta él solo al cerrar, al recargar o si la pestaña se cae, así que un cierre brusco no deja
// a nadie fuera; y «Jugar aquí» se lo quita a quien lo tenga aunque esté colgado. Donde no haya cerrojos se juega como siempre.
const NOMBRE = 'bdb.juego';
const GRACIA = 800; // ms: al recargar, la página de antes tarda un momento en soltarlo
const VACIA = 4; // s seguidos sin nadie jugando para seguir aquí sin que lo pidan

const ABIERTO = {
  titulo: 'Ya está abierto en otra pestaña',
  texto: 'Con dos a la vez la tarjeta gráfica se queda sin memoria, así que solo se puede jugar en una. Si sigues aquí, la otra se queda en pausa; y si no caben las dos, se cierra lo que tuviera a medias.',
};
const QUITADO = { titulo: 'Has seguido en otra pestaña', texto: 'Aquí la partida está en pausa. Si vuelves, la que se para es la otra.' };

export class Turno {
  /** @param {() => void} alPerderlo han pulsado «Jugar aquí» en otra pestaña */
  constructor(alPerderlo) {
    this.alPerderlo = alPerderlo;
    this.quitado = false; // se le ha quitado a otra pestaña, que sigue abierta
    this._mio = null;
  }

  /** Antes de cargar nada: vuelve cuando se puede jugar aquí. */
  async pide() {
    if (!navigator.locks?.request) return;
    const plazo = new AbortController(), corta = setTimeout(() => plazo.abort(), GRACIA), mio = await this._coge({ signal: plazo.signal });
    clearTimeout(corta);
    if (!mio) await this._pregunta(ABIERTO).catch(() => {}); // sin aviso que enseñar, se juega como siempre
    else this._avisos().catch(() => {}); // por si luego hace falta: con otra versión publicada ya no se podría traer
  }

  _avisos() { return import('../ui/Avisos.js'); }

  /** Después de perderlo, con la partida en pausa: vuelve cuando el jugador quiere seguir aquí. */
  vuelve() {
    const canal = globalThis.BroadcastChannel && new BroadcastChannel(NOMBRE);
    if (canal) canal.onmessage = () => location.reload(); // la otra no tiene sitio: al recargar se suelta todo
    return this._pregunta(QUITADO).finally(() => canal?.close());
  }

  /** No cabe el juego en la gráfica: que la pestaña a la que se le ha quitado el turno suelte lo suyo. true: se ha pedido, merece la pena volver a mirar. */
  async pideSitio() {
    if (!this.quitado || !globalThis.BroadcastChannel) return false;
    const canal = new BroadcastChannel(NOMBRE);
    canal.postMessage('suelta');
    await new Promise((r) => { setTimeout(r, 1500); });
    canal.close();
    this.quitado = false;
    return true;
  }

  /** Se queda con el cerrojo hasta que se cierre la página o se lo quiten. true: lo tiene · false: es de otra pestaña */
  _coge(opciones, vale = () => true) {
    return new Promise((ok) => {
      const ficha = {};
      navigator.locks.request(NOMBRE, opciones, (cerrojo) => {
        if (!cerrojo || !vale()) { ok(false); return undefined; }
        this._mio = ficha;
        ok(true);
        return new Promise(() => {});
      }).catch((e) => {
        if (this._mio === ficha) { this._mio = null; this.alPerderlo(); return; }
        ok(e.name !== 'AbortError'); // sin permiso para usar cerrojos: se juega igual
      });
    });
  }

  /** Avisa y espera: a que pulsen «Jugar aquí», o a que la otra se cierre y miren esta. */
  async _pregunta(aviso) {
    const { espera } = await this._avisos(), deja = new AbortController();
    const pulsa = await espera({ ...aviso, boton: 'Jugar aquí', antes: this._vacia(deja.signal) });
    deja.abort();
    if (!pulsa || this._mio) return;
    this.quitado = true;
    await this._coge({ steal: true });
  }

  /**
   * Se cumple cuando no queda ninguna otra jugando y el jugador lleva unos segundos mirando esta. No se pone a la cola del cerrojo: si la otra
   * recarga (o se reinicia porque le ha fallado la gráfica) lo suelta un momento, y no hay que quitárselo.
   */
  async _vacia(deja) {
    for (let n = 0; !deja.aborted;) {
      await new Promise((r) => { setTimeout(r, 1000); });
      const otra = document.hidden || await navigator.locks.query().then((q) => q.held.some((c) => c.name === NOMBRE), () => true);
      n = otra ? 0 : n + 1;
      if (n >= VACIA && await this._coge({ ifAvailable: true }, () => !deja.aborted)) return;
    }
  }
}
