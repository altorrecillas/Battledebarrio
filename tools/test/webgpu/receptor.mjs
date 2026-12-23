// Capturas de WebGPU desde un navegador normal (Chromium sin ventana solo da WebGL2).
//   node tools/test/webgpu/receptor.mjs <carpeta>      escucha en 127.0.0.1:5195 durante 10 minutos
// En la consola del juego (?dev=1):
//   const e = __BDB_ENGINE, r = e.renderer;
//   for (let i = 0; i < 30; i++) { r._nodes.nodeFrame.update(); e._loop(); await r.backend.device.queue.onSubmittedWorkDone(); }
//   r.domElement.toBlob((b) => fetch('http://127.0.0.1:5195/a.png', { method: 'POST', body: b }), 'image/png');
// Sin `nodeFrame.update()` y con la pestaña oculta, los pases no se vuelven a dibujar y sale el fotograma del precalentamiento.
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
const D = path.resolve(process.argv[2] || '.') + '/';
http.createServer((q, r) => {
  if (/^http:\/\/(127\.0\.0\.1|localhost):\d+$/.test(q.headers.origin || '')) r.setHeader('Access-Control-Allow-Origin', q.headers.origin);
  r.setHeader('Access-Control-Allow-Headers', '*');
  if (q.method !== 'POST') return r.end('ok');
  const n = path.basename(q.url).replace(/[^\w.-]/g, '');
  const b = []; let k = 0;
  q.on('data', (c) => { k += c.length; if (k < 2e7) b.push(c); }).on('end', () => { fs.writeFileSync(D + n, Buffer.concat(b)); r.end('guardado'); });
}).listen(5195, '127.0.0.1');
setTimeout(() => process.exit(0), 600000);
