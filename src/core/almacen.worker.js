// El almacén de archivos en un hilo aparte: leer de la red o del disco, comprobar y guardar doscientos megas quitaba un segundo al hilo del juego.
import { creaAlmacen } from './almacen.js';

let almacen, turno = 0;
onmessage = async ({ data: { lista, n, p, adelanta, juntos } }) => {
  if (lista) { almacen = creaAlmacen(lista, postMessage); return; }
  if (adelanta) { const mio = ++turno; almacen.adelanta(adelanta, juntos, () => mio === turno); return; }
  try {
    const { bytes, tipo } = await almacen.trae(p);
    if (p.blob) postMessage({ n, datos: new Blob([bytes], { type: tipo }) });
    else postMessage({ n, datos: bytes.buffer }, [bytes.buffer]);
  } catch (e) { postMessage({ n, error: { message: e.message, noExiste: e.noExiste, corte: e.corte } }); }
};
