// Trae los archivos del juego y los guarda en un almacén propio (Cache API) cuya clave es la huella de su contenido (vite.config.js).
//
// GitHub Pages marca todo con la hora de publicación: con cada versión nueva, y a menudo sin ella, el navegador volvía a bajar los doscientos
// megas de un mapa. Aquí un archivo que no cambia tiene siempre la misma huella y no se vuelve a pedir a la red, y uno que cambia tiene otra.
//
//  · Al guardar se comprueban el tamaño y la huella: ni un archivo cortado ni el de otra versión pueden entrar. Al leer basta el tamaño: si
//    se ha estropeado en el disco, el navegador lo nota y falla la lectura (visto en Chromium y en Firefox); se borra y se baja otra vez.
//  · Lo descargado de un archivo que se corta a medias se aprovecha: se pide lo que falta.
//  · Si no hay almacén (sin sitio, o con los datos del sitio bloqueados) se descarga como siempre, con la caché del navegador.
//
// Corre en un hilo aparte (almacen.worker.js) o, si no se puede, en el del juego. Quien lo usa es descarga.js.
const ESPERAS = [400, 1200, 3600]; // ms antes de cada nuevo intento
const CALLADA = 10e3; // ms sin que llegue nada para dar por colgada la conexión
const AVANCE = 256 * 1024; // bytes nuevos que hacen que un intento cortado no cuente como fallido
const HARTAZGO = 256 * 1024; // bytes que han de recibir los demás, por cada archivo en marcha, para dar por colgado al que no recibe
const REPOSO = 20e3; // ms sin peticiones para ponerse a borrar lo que sobra
const NOMBRE = 'bdb-archivos-v1', SUYOS = /^bdb-archivos-/;

const clave = (h) => `/_almacen/${h}`;
const huellaDe = (r) => r.url.split('/').pop();
const tope = (p, ms) => Promise.race([p, new Promise((_, mal) => { setTimeout(mal, ms, Object.assign(new Error('tarda demasiado'), { mudo: true })); })]);

/** La huella que pone vite.config.js: los 12 primeros bytes del SHA-256, en base64 de direcciones. */
async function huella(bytes) {
  const h = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
  return btoa(String.fromCharCode(...h.subarray(0, 12))).replaceAll('+', '-').replaceAll('/', '_');
}

/**
 * @param lista { edicion: hora en que se compiló, vivas: Set de todas las huellas de esta versión } o null (sin almacén)
 * @param avisa ({ tiene }) una vez, con lo que ya hay guardado · ({ bytes }) según llega de la red lo que espera la carga ·
 *   ({ guardado, fondo }) por cada archivo adelantado · ({ otraVersion }) una vez, si el servidor ya tiene publicada otra
 */
export function creaAlmacen(lista, avisa = () => {}) {
  let cache = null, guarda = true, otraVersion = false;
  let llegado = 0, silencio = 0, tic = 0, reloj = 0, nuevos = 0, reposo = 0, limpiando = null;
  const enRed = new Set(), curso = new Map(); // huella → promesa: se está bajando y guardando. Da el error, si no se ha podido

  const abierto = (async () => {
    let tiene = [];
    if (lista) {
      try {
        const c = await tope(caches.open(NOMBRE), 4000); // con margen: en un disco lento, darlo por perdido es volver a bajarlo todo
        tiene = (await tope(c.keys(), 4000)).map(huellaDe);
        cache = c;
        edicion().then((e) => e < lista.edicion && c.put(clave('edicion'), new Response(String(lista.edicion)))).catch(() => {});
      } catch { /* el navegador no deja */ }
    }
    avisa({ tiene });
  })();

  /** La edición más nueva que ha usado este almacén: una pestaña abierta desde antes no debe borrar lo de la versión nueva. */
  async function edicion() {
    const r = await cache.match(clave('edicion'));
    return r ? Number(await r.text()) || 0 : 0;
  }

  /** Borra lo que esta versión ya no usa (en la lista están los archivos de todos los mapas). → cuántos */
  const limpia = () => (limpiando ??= borraViejos().catch(() => 0).finally(() => { limpiando = null; }));
  async function borraViejos() {
    if (!cache || await edicion() > lista.edicion) return 0;
    let n = 0;
    for (const r of await cache.keys()) {
      const h = huellaDe(r);
      if (h !== 'edicion' && !lista.vivas.has(h) && await cache.delete(r)) n++;
    }
    for (const k of await caches.keys()) if (SUYOS.test(k) && k !== NOMBRE) await caches.delete(k);
    return n;
  }

  // Cada cuarto de segundo mientras se descarga. Un salto largo del reloj (equipo suspendido, hilo ocupado) no es silencio de la red.
  function vigila() {
    const t = performance.now(), d = Math.min(t - tic, 500);
    tic = t;
    if (nuevos) { avisa({ bytes: nuevos }); nuevos = 0; }
    if (!enRed.size) { clearInterval(reloj); reloj = 0; return; }
    silencio += d;
    for (const q of enRed) {
      q.callada += d;
      // Con cientos de archivos a la vez y una red lenta, que uno espere su turno es normal: solo está colgado si no llega nada de nada, o
      // si a los demás les ha llegado ya mucho más de lo que les tocaba.
      if (q.callada >= CALLADA && (silencio >= CALLADA || (q.empezada && llegado - q.visto > enRed.size * HARTAZGO))) q.corte.abort();
    }
  }

  async function deLaRed({ url, h, z, fondo, sinPrisa }) {
    const segura = !!(h && cache); // se puede comprobar lo que llega
    let b = null, n = 0, repetida = false;
    const cuenta = (k) => { if (!fondo) nuevos += k; };
    for (let i = 0; ; i++) {
      const desde = n, q = { corte: new AbortController(), callada: 0, empezada: false, visto: 0 };
      let error;
      if (!enRed.size) silencio = 0;
      enRed.add(q);
      if (!reloj) { tic = performance.now(); reloj = setInterval(vigila, 250); }
      try {
        const op = { signal: q.corte.signal };
        // La caché del navegador sigue haciendo lo suyo, por si aquí no hubiera sitio. Se pasa de ella cuando puede ser la que falla: desde
        // el tercer intento, o si ha dado un archivo que no es el de esta versión.
        if (n || repetida || i > 1) op.cache = 'no-store';
        if (n) op.headers = { Range: `bytes=${n}-` };
        if (sinPrisa) op.priority = 'low';
        const res = await fetch(url, op), tipo = res.headers.get('content-type') || '';
        // Vite devuelve index.html (200, text/html) para lo que no existe
        if (res.ok && !/text\/html/.test(tipo)) {
          if (n && !(res.status === 206 && res.headers.get('content-range')?.startsWith(`bytes ${n}-`))) { cuenta(-n); n = 0; }
          const lector = res.body.getReader();
          b ??= new Uint8Array(z || Number(res.headers.get('content-length')) || 65536);
          for (;;) {
            const { done, value } = await lector.read();
            if (done) break;
            if (n + value.length > b.length) { const m = new Uint8Array(Math.max(n + value.length, b.length * 2)); m.set(b.subarray(0, n)); b = m; }
            b.set(value, n);
            n += value.length;
            cuenta(value.length);
            q.empezada = true;
            q.visto = llegado += value.length;
            q.callada = silencio = 0;
          }
          const bytes = n === b.length ? b : b.slice(0, n);
          if (!segura) return { bytes, tipo };
          if (n === z && await huella(bytes) === h) return { bytes, tipo, buena: true };
          // No es el de esta versión: se acaba de publicar otra. Si al repetir sigue igual, se avisa y se usa como siempre se ha hecho, sin guardarlo.
          if (!otraVersion && (repetida || i >= ESPERAS.length)) avisa({ otraVersion: otraVersion = true });
          if (otraVersion) return { bytes, tipo };
          repetida = true;
          error = new Error(`otra versión de ${url}`);
          cuenta(-n);
          n = 0;
        } else {
          error = new Error(`HTTP ${res.status} al cargar ${url}`);
          error.noExiste = res.status < 500 && res.status !== 408 && res.status !== 416 && res.status !== 429;
          if (n) { cuenta(-n); n = 0; }
        }
      } catch (e) {
        error = new Error(`${q.corte.signal.aborted ? 'La conexión no responde' : e.message} al cargar ${url}`);
        if (!segura) { cuenta(-n); n = 0; } // sin huella no se sabe si lo que falta es del mismo archivo
      } finally { enRed.delete(q); }
      if (error.noExiste) throw error;
      if (n - desde >= AVANCE) i = -1; // se ha cortado, pero avanza
      else if (i >= ESPERAS.length) { error.corte = true; throw error; }
      await new Promise((r) => { setTimeout(r, ESPERAS[Math.max(i, 0)]); });
    }
  }

  async function delAlmacen(h, z) {
    const c = cache;
    if (!c) return null;
    try {
      const r = await tope(c.match(clave(h)), 30e3);
      if (!r) return null;
      const bytes = new Uint8Array(await tope(r.arrayBuffer(), 30e3));
      if (bytes.length === z) return { bytes, tipo: r.headers.get('content-type') || '' };
    } catch (e) { if (e.mudo) { cache = null; return null; } } // el disco no contesta: el resto de la visita, sin almacén
    c.delete(clave(h)).catch(() => {}); // estropeado
    return null;
  }

  async function mete(h, { bytes, tipo }) {
    if (!guarda) return;
    try {
      await cache.put(clave(h), new Response(bytes, { headers: { 'content-type': tipo } }));
    } catch { // sin sitio: se hace hueco; si no lo hay, el resto de la visita va sin guardar
      if (!await limpia()) guarda = false;
    }
  }

  /** Descarga y guarda. Mientras tanto, quien pida lo mismo espera (curso) y lo lee del almacén. */
  async function baja(p) {
    let libre;
    const mia = new Promise((r) => { libre = r; });
    curso.set(p.h, mia);
    const acaba = (e) => { if (curso.get(p.h) === mia) curso.delete(p.h); libre(e); };
    try {
      const r = await deLaRed(p);
      if (r.buena) tope(mete(p.h, r), 30e3).then(() => acaba(), () => acaba()); else acaba(); // mete copia los bytes al llamarla: luego se pueden ceder
      return r;
    } catch (e) { acaba(e); throw e; }
  }

  /** Al rato de no pedirse nada, se limpia (una vez por visita). */
  function descansa() {
    if (!cache || reposo === null) return;
    clearTimeout(reposo);
    reposo = setTimeout(() => { reposo = null; limpia(); }, REPOSO);
  }

  return {
    /** p: { url, h: huella, z: tamaño, fondo: la carga no lo espera } (h y z, solo si está en la lista) → { bytes, tipo } */
    async trae(p) {
      await abierto;
      descansa();
      if (!p.h || !cache) return deLaRed(p);
      do {
        const e = await curso.get(p.h);
        if (e) throw e;
        const a = await delAlmacen(p.h, p.z);
        if (a) return a;
      } while (curso.has(p.h));
      return baja(p);
    },
    /** Va dejando en el almacén lo que falte de `pedidos`, de `n` en `n`. `sigue()` dice si continuar. */
    async adelanta(pedidos, n, sigue) {
      await abierto;
      const uno = async () => {
        for (let p; cache && guarda && sigue() && (p = pedidos.shift());) {
          if (curso.has(p.h) || await cache.match(clave(p.h)) || curso.has(p.h)) continue; // mientras miraba, lo ha podido pedir el juego
          await baja({ ...p, sinPrisa: true }).then((r) => r.buena && avisa({ guardado: p.h, fondo: p.fondo }), () => {});
        }
      };
      await Promise.all(Array.from({ length: n }, uno));
      descansa();
    },
  };
}
