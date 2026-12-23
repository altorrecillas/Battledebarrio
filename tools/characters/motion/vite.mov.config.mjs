// Servidor de pruebas del motor de movimiento: el del laboratorio de personajes y, además, /mov/* sirve la carpeta BDB_MOV
// (una base .bdm aún sin publicar: dev/ai.html?…&mov=/mov/base.bdm) y /mov.html es el banco visual (laboratorio.js).
import fs from 'node:fs';
import path from 'node:path';
import base from '../vite.lab.config.mjs';

const dir = process.env.BDB_MOV || '';
const sirve = {
  name: 'bdb-mov',
  // la batalla del laboratorio, en el mapa que diga ?map=
  transform(c, id) { return /src\/ai\/dev\/aiLab\.js/.test(id) ? c.replace("mapId: 'calle_del_sol'", "mapId: new URLSearchParams(location.search).get('map') || 'calle_del_sol'") : null; },
  configureServer(s) {
    s.middlewares.use('/mov.html', (req, res) => {
      res.setHeader('Content-Type', 'text/html');
      res.end('<!doctype html><meta charset="utf-8"><title>Movimiento</title><style>body{margin:0;background:#000;overflow:hidden}#app{position:fixed;inset:0}#app canvas{width:100%!important;height:100%!important;display:block}</style><div id="app"></div><script type="module" src="/tools/characters/motion/laboratorio.js"></script>');
    });
    s.middlewares.use('/mov/', (req, res, next) => {
      const f = path.join(dir, path.basename((req.url || '').split('?')[0]));
      if (!dir || !fs.existsSync(f)) return next();
      res.setHeader('Content-Type', 'application/octet-stream');
      fs.createReadStream(f).pipe(res);
    });
  },
};
export default { ...base, plugins: [...(base.plugins || []), sirve], cacheDir: path.join(process.env.BDB_MOV || '/tmp', '.vite-mov') };
