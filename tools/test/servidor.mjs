// Servidor de desarrollo propio de cada prueba: se abre en un puerto libre al empezar y muere con ella, así que no hace
// falta tener ninguno en marcha. Sin vigilancia de archivos ni recarga en caliente: lo que otros guarden a mitad de la
// prueba no la altera.
//
//   const srv = await servir(url, '/?dev=1&quality=high');   // url: completa (se usa tal cual), una ruta («/?map=x») o nada
//   await page.goto(srv.url); … await srv.cerrar();
//
// BDB_MAPAS=<carpeta>: los archivos del mapa (assets/env/maps/*) que existan en esa carpeta se sirven desde ella, y los
// demás desde public/. Sirve para ver en el juego un mapa en borrador sin publicarlo.
//
// BDB_BORRADOR=<carpeta>: lo mismo para todo public/: la carpeta tiene su misma estructura (assets/env/props/x.glb…) y lo que
// exista en ella manda. Los JSON se pueden ampliar en vez de copiarse enteros: «manifest.mas.pinos.json» se funde encima de
// «manifest.json» (objetos, clave a clave; listas, a continuación), así varios equipos añaden lo suyo sin pisarse.
import { fileURLToPath } from 'node:url';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';

const RAIZ = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');

const TIPOS = { '.json': 'application/json', '.png': 'image/png', '.webp': 'image/webp', '.glb': 'model/gltf-binary' };
const borradores = (dir) => ({
  name: 'mapas-en-borrador',
  configureServer(server) {
    server.middlewares.use((req, res, next) => {
      const m = /\/assets\/env\/maps\/([\w.-]+)$/.exec((req.url || '').split('?')[0]);
      const f = m && path.join(dir, m[1]);
      if (!f || !fs.existsSync(f)) return next();
      res.setHeader('Content-Type', TIPOS[path.extname(f)] || 'application/octet-stream');
      res.setHeader('Content-Length', fs.statSync(f).size);
      res.setHeader('Cache-Control', 'no-store');
      if (req.method === 'HEAD') return res.end();
      return fs.createReadStream(f).pipe(res);
    });
  },
});

const funde = (a, b) => {
  if (Array.isArray(a) && Array.isArray(b)) return [...a, ...b];
  if (a && b && typeof a === 'object' && typeof b === 'object' && !Array.isArray(a) && !Array.isArray(b)) {
    const o = { ...a };
    for (const k of Object.keys(b)) o[k] = k in o ? funde(o[k], b[k]) : b[k];
    return o;
  }
  return b;
};
const borradorPublico = (dir) => ({
  name: 'publico-en-borrador',
  configureServer(server) {
    server.middlewares.use((req, res, next) => {
      const ruta = decodeURIComponent((req.url || '').split('?')[0]);
      const f = path.join(dir, ruta);
      if (!ruta.startsWith('/assets/') || !f.startsWith(dir + path.sep)) return next();
      const esta = fs.existsSync(f) && fs.statSync(f).isFile();
      let cuerpo = null;
      if (f.endsWith('.json') && fs.existsSync(path.dirname(f))) {
        const base = path.basename(f, '.json') + '.mas.';
        const mas = fs.readdirSync(path.dirname(f)).filter((n) => n.startsWith(base) && n.endsWith('.json')).sort();
        const pub = path.join(RAIZ, 'public', ruta);
        if (mas.length && (esta || fs.existsSync(pub))) {
          const lee = (g) => JSON.parse(fs.readFileSync(g, 'utf8'));
          cuerpo = Buffer.from(JSON.stringify(mas.reduce((o, n) => funde(o, lee(path.join(path.dirname(f), n))), lee(esta ? f : pub))));
        }
      }
      if (!cuerpo && !esta) return next();
      res.setHeader('Content-Type', TIPOS[path.extname(f)] || 'application/octet-stream');
      res.setHeader('Content-Length', cuerpo ? cuerpo.length : fs.statSync(f).size);
      res.setHeader('Cache-Control', 'no-store');
      if (req.method === 'HEAD') return res.end();
      return cuerpo ? res.end(cuerpo) : fs.createReadStream(f).pipe(res);
    });
  },
});

/**
 * Caché de Vite para este servidor. Con una sola para todos, dos pruebas a la vez se la rehacían la una a la otra y la página moría con
 * un 504 «Outdated Optimize Dep»: cada una toma la primera carpeta que no use otro proceso vivo.
 */
function cache() {
  const dir = path.join(os.tmpdir(), `bdb-vite-${os.userInfo().uid}`);
  fs.mkdirSync(dir, { recursive: true });
  const vivo = (pid) => { try { process.kill(pid, 0); return true; } catch { return false; } };
  for (let n = 0; ; n++) {
    const lock = path.join(dir, `${n}.pid`);
    for (let intento = 0; intento < 2; intento++) {
      try {
        fs.writeFileSync(lock, String(process.pid), { flag: 'wx' });
        process.on('exit', () => fs.rmSync(lock, { force: true }));
        return path.join(dir, String(n));
      } catch {
        let pid = 0;
        try { pid = Number(fs.readFileSync(lock, 'utf8')); } catch { /* lo acaban de soltar */ }
        if (pid && vivo(pid)) break;
        if (intento === 0 && pid) fs.rmSync(lock, { force: true }); // de una prueba que murió
      }
    }
  }
}

export async function servir(url, ruta = '/') {
  if (url && /^https?:/.test(url)) return { url, base: new URL(url).origin, cerrar: async () => {} };
  const { createServer } = await import('vite');
  const server = await createServer({
    root: RAIZ,
    cacheDir: cache(),
    logLevel: 'error',
    plugins: [
      ...(process.env.BDB_MAPAS ? [borradores(path.resolve(process.env.BDB_MAPAS))] : []),
      ...(process.env.BDB_BORRADOR ? [borradorPublico(path.resolve(process.env.BDB_BORRADOR))] : []),
    ],
    server: { host: '127.0.0.1', port: 5300 + (process.pid % 600), strictPort: false, hmr: false, watch: null, open: false },
  });
  await server.listen();
  const base = `http://127.0.0.1:${server.httpServer.address().port}`;
  return { url: base + (url || ruta), base, cerrar: () => server.close() };
}
