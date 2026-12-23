// Vuelca el sombreador (WebGL2/GLSL) de un material del nivel para depurar TSL.
//   node tools/world/test/shader_dump.mjs --mat cobble.lm [--base http://127.0.0.1:5177] [--out dir] [--quality high]
import puppeteer from 'puppeteer-core';
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
const opt = (n, d) => { const i = args.indexOf('--' + n); return i === -1 ? d : args[i + 1]; };
const base = opt('base', 'http://127.0.0.1:5177');
const mat = opt('mat', 'cobble.lm');
const out = opt('out', '/tmp');
const quality = opt('quality', 'high');
const extra = opt('extra', '');

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium',
  args: ['--headless=new', '--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--enable-webgl', '--window-size=640,360'],
  defaultViewport: { width: 640, height: 360 },
  protocolTimeout: 240000,
});
try {
  const page = await browser.newPage();
  page.on('pageerror', (e) => console.log('[pageerror]', e.message));
  page.on('console', (m) => { if (m.type() === 'error') console.log('[error]', m.text().slice(0, 400)); });
  await page.evaluateOnNewDocument(() => {
    const Real = window.WebSocket;
    window.WebSocket = function (u, p) {
      const pr = [].concat(p || []);
      if (pr.includes('vite-hmr') || pr.includes('vite-ping')) { const f = new EventTarget(); Object.assign(f, { readyState: 0, send() {}, close() {} }); return f; }
      return new Real(u, p);
    };
  });
  await page.goto(`${base}/?dev=1&nobots=1&quality=${quality}&cam=-41.5,0.85,-30,0,-57${extra}`, { waitUntil: 'domcontentloaded', timeout: 180000 });
  await page.waitForFunction('window.__BDB_READY === true', { timeout: 180000, polling: 250 });
  const res = await page.evaluate(async (name) => {
    const e = window.__BDB_ENGINE;
    let target = null;
    e.scene.traverse((o) => { if (!target && o.isMesh && o.material?.name === name) target = o; });
    if (!target) return { err: 'no mesh with material ' + name };
    const s = await e.renderer.debug.getShaderAsync(e.scene, e.camera, target);
    return { vs: s.vertexShader, fs: s.fragmentShader };
  }, mat);
  if (res.err) console.log(res.err);
  else {
    fs.mkdirSync(out, { recursive: true });
    fs.writeFileSync(path.join(out, `${mat}.frag.glsl`), res.fs);
    fs.writeFileSync(path.join(out, `${mat}.vert.glsl`), res.vs);
    console.log('ok', path.join(out, `${mat}.frag.glsl`), res.fs.length, 'chars');
  }
} finally {
  await browser.close();
}
