// Descarga de un archivo del juego con reintentos. Un mapa son cientos de archivos: si uno se cortaba (la red del móvil, el wifi que
// cambia de punto, la caché del navegador sin sitio en el disco), el mapa entero no cargaba.
const ESPERAS = [400, 1200, 3600]; // ms antes de cada nuevo intento

/**
 * @param como 'arrayBuffer' | 'blob' | 'json'
 * Lo que no existe falla a la primera, con `e.noExiste`; lo demás, tras cuatro intentos, con `e.corte`.
 */
export async function descarga(url, como = 'arrayBuffer') {
  for (let i = 0; ; i++) {
    let error;
    try {
      // desde el tercero, sin pasar por la caché: puede ser ella la que falla
      const res = await fetch(url, i > 1 ? { cache: 'no-store' } : undefined);
      // Vite devuelve index.html (200, text/html) para lo que no existe
      if (res.ok && !/text\/html/.test(res.headers.get('content-type') || '')) return await res[como]();
      error = new Error(`HTTP ${res.status} al cargar ${url}`);
      error.noExiste = res.status < 500 && res.status !== 408 && res.status !== 429;
    } catch (e) {
      if (e instanceof SyntaxError) throw e; // un JSON mal escrito no mejora repitiendo
      error = new Error(`${e.message} al cargar ${url}`);
    }
    if (error.noExiste) throw error;
    if (i >= ESPERAS.length) { error.corte = true; throw error; }
    await new Promise((r) => setTimeout(r, ESPERAS[i]));
  }
}
