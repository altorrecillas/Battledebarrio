// Sonda del AI Lab: abre una URL (Chromium headless), espera a window.__BDB_READY, ejecuta expresiones JS
// en la página a intervalos y opcionalmente guarda capturas. Uso:
//   node tools/characters/labprobe.mjs --url "http://127.0.0.1:5175/dev/ai.html?view=battle" \
//        [--wait 2000] [--eval "expr"]... [--every 1000 --times 5] [--shot out.png] [--log] [--w 1600 --h 900]
import puppeteer from 'puppeteer-core';
import fs from 'node:fs';
import path from 'node:path';

const args = process.argv.slice(2);
const opt = (name, def) => {
  const i = args.indexOf('--' + name);
  if (i === -1) return def;
  const v = args[i + 1];
  return v === undefined || v.startsWith('--') ? true : v;
};
const evals = [];
args.forEach((a, i) => { if (a === '--eval') evals.push(args[i + 1]); });
const url = opt('url', 'http://127.0.0.1:5175/dev/ai.html');
const width = Number(opt('w', 1600));
const height = Number(opt('h', 900));
const wait = Number(opt('wait', 1000));
const every = Number(opt('every', 0));
const times = Number(opt('times', 1));
const shot = opt('shot', null);
const shotEach = !!opt('shoteach', false);
const timeout = 180000;

const browser = await puppeteer.launch({
  executablePath: '/usr/bin/chromium',
  args: ['--headless=new', '--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--enable-webgl',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding', `--window-size=${width},${height}`,
    ...(opt('uncapped', false) ? ['--disable-gpu-vsync', '--disable-frame-rate-limit'] : []),
    ...(opt('webgpu', false) ? ['--enable-unsafe-webgpu', '--enable-features=Vulkan'] : [])],
  defaultViewport: { width, height, deviceScaleFactor: 1 },
  protocolTimeout: timeout + 60000,
});
let errors = 0;
try {
  const page = await browser.newPage();
  page.on('console', (m) => {
    const t = m.type();
    if (t === 'error' || t === 'warning' || opt('log', false)) console.log(`[console.${t}] ${m.text()}`);
    if (t === 'error') errors++;
  });
  page.on('pageerror', (e) => { console.log('[pageerror]', e.message); errors++; });
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout });
  await page.waitForFunction('window.__BDB_READY === true', { timeout, polling: 250 });
  await new Promise((r) => setTimeout(r, wait));
  for (let k = 0; k < times; k++) {
    for (const e of evals) {
      const r = await page.evaluate(e).catch((err) => 'EVAL ERROR: ' + err.message);
      console.log(`[eval ${k}]`, typeof r === 'string' ? r : JSON.stringify(r));
    }
    if (shot && (shotEach || k === times - 1)) {
      const out = shotEach ? shot.replace(/(\.\w+)$/, `_${k}$1`) : shot;
      fs.mkdirSync(path.dirname(path.resolve(out)), { recursive: true });
      await page.screenshot({ path: out, type: out.endsWith('.jpg') ? 'jpeg' : 'png' });
      console.log('saved', out);
    }
    if (every && k < times - 1) await new Promise((r) => setTimeout(r, every));
  }
} catch (e) {
  console.log('[probe error]', e.message);
  process.exitCode = 1;
} finally {
  await browser.close();
}
if (errors) console.log(`(${errors} console errors)`);
