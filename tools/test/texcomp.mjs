// Calidad de la compresión de texturas en la gráfica (src/core/TextureCompressor.js): PSNR frente a la original en varios
// mipmaps, tiempo y memoria.
//
//   node tools/test/texcomp.mjs [--out carpeta]    (con --out deja recortes ampliados original | comprimida | diferencia ×8)
//
// Sale con código 1 si algún tipo baja del mínimo: 38 dB en color y ORM, 36 dB en normales.
import fs from 'node:fs';
import path from 'node:path';
import puppeteer from 'puppeteer-core';
import { servir } from './servidor.mjs';

const out = process.argv.includes('--out') ? process.argv[process.argv.indexOf('--out') + 1] : null;
const srv = await servir(undefined, '/?dev=1');
const browser = await puppeteer.launch({ executablePath: '/usr/bin/chromium', headless: 'new', args: ['--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu'], protocolTimeout: 200000 });
const page = await browser.newPage();
let errors = 0;
page.on('pageerror', (e) => { errors++; console.log('[pageerror]', e.message.slice(0, 400)); });
page.on('console', (m) => { if (['error', 'warn'].includes(m.type()) && !/favicon|404/.test(m.text())) { errors++; if (errors < 8) console.log(`[${m.type()}]`, m.text().slice(0, 600)); } });
await page.setRequestInterception(true);
page.on('request', (r) => (new URL(r.url()).pathname === '/banco.html' ? r.respond({ contentType: 'text/html', body: '<!doctype html><body></body>' }) : r.continue()));
await page.goto(`${srv.base}/banco.html`);
const res = await page.evaluate(async (wantImg) => {
  const mod = await import('/src/dev/texcompBench.js');
  return mod.run({ wantImg });
}, !!out);
let bad = 0;
for (const r of res.rows) {
  const min = r.normal ? 36 : 38;
  const ok = r.psnr[0] >= min || r.name.startsWith('(info)'); if (!ok) bad++;
  console.log(`${ok ? 'ok   ' : 'BAJA '} ${r.name.padEnd(46)} ${r.kind.padEnd(8)} PSNR ${r.psnr.map((x) => x.toFixed(1)).join(' / ')} dB (mips 0, 1, 3)  peor texel ${r.worst}  ${r.ms.toFixed(0)} ms`);
  if (out) { fs.mkdirSync(out, { recursive: true }); fs.writeFileSync(path.join(out, `${r.name.replace(/[^\w]+/g, '_')}.png`), Buffer.from(r.img.split(',')[1], 'base64')); }
}
console.log(`memoria ${(res.stats.before / 1048576).toFixed(0)} → ${(res.stats.after / 1048576).toFixed(0)} MB; ${res.stats.failed} fallos; ${errors} avisos o errores`);
await browser.close(); await srv.cerrar();
process.exit(bad || errors || res.stats.failed ? 1 : 0);
