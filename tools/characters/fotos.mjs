// Fotos y tiras del soldado unido en el motor real. node foto.mjs --puerto P --escenas e.json --out dir [--map albanchez] [--w 900 --h 900] [--q high] [--extra "&x=y"]
// escena: { n, i (variante 0-5), arma, pre (s de simulación previa), guion:[{t,v,lat,apunta,agacha,esprinta,giro,pitch,recarga,granada,dispara,muere}], cam:{ang,dist,h,alto,fov,hueso,dh},
//           sol:true|false, cuantos (fotogramas), paso (1/60 s entre fotogramas), grupo:[i…] (varios en fila, sin moverse) }
import puppeteer from 'puppeteer-core'; import fs from 'node:fs';
const A = process.argv.slice(2); const op = (k, d) => { const i = A.indexOf('--' + k); return i < 0 ? d : A[i + 1]; };
const W = +op('w', 900), H = +op('h', 900), out = op('out', '.'); fs.mkdirSync(out, { recursive: true });
const E = JSON.parse(fs.readFileSync(op('escenas'), 'utf8')).filter((e) => !op('solo') || op('solo').split(',').includes(e.n));
const url = `http://127.0.0.1:${op('puerto', '5661')}/dev/ai.html?nohud=1&quality=${op('q', 'high')}&dynres=0&view=lineup&team=all&pose=aim&map=${op('map', 'albanchez')}${op('extra', '')}`;
const b = await puppeteer.launch({ executablePath: '/usr/bin/chromium', args: ['--headless=new', '--use-angle=gl', '--ignore-gpu-blocklist', '--enable-gpu', '--disable-background-timer-throttling', '--disable-renderer-backgrounding', `--window-size=${W},${H}`], defaultViewport: { width: W, height: H }, protocolTimeout: 280000 });
let malos = 0; const t0 = Date.now();
try {
  const p = await b.newPage();
  p.on('console', (m) => { const t = m.type(); if (t === 'error' || t === 'warning') { if (malos++ < 25) console.log(`[${t}]`, m.text().slice(0, 400)); } });
  p.on('pageerror', (e) => { malos++; console.log('[pageerror]', e.message.slice(0, 400)); });
  await p.goto(url, { waitUntil: 'domcontentloaded', timeout: 200000 });
  await p.waitForFunction('window.__BDB_READY===true', { timeout: 240000, polling: 200 });
  console.log('lista en', ((Date.now() - t0) / 1000).toFixed(1), 's');
  await p.evaluate(() => {
    const L = window.__lab, E = L.engine, C = E.collision, V = L.soldiers[0].pos.constructor, S = [...L.soldiers]; L.soldiers.length = 0;
    const cam = E.camera, sp = L.world.spawnPoints?.A?.[0]?.position || new V();
    let sol = null; E.scene.traverse((o) => { if (o.isDirectionalLight && (!sol || o.intensity > sol.intensity)) sol = o; });
    const d = sol.position.clone().sub(sol.target.position).normalize();
    const suelo = (x, z, y) => { const g = C.groundHeight?.(x, z, y + 1.2, 6); return Number.isFinite(g) ? g : y; };
    const sitios = {};
    const sitio = (alSol) => sitios[alSol] ??= (() => { for (let q = 2; q < 70; q += 1.5) for (let a = 0; a < 6.28; a += 0.4) {
      const x = sp.x + Math.cos(a) * q, z = sp.z + Math.sin(a) * q, y = C.groundHeight?.(x, z, sp.y + 4, 14); if (!Number.isFinite(y)) continue;
      const yaw = Math.atan2(-d.x, -d.z) + 0.6, f = new V(-Math.sin(yaw), 0, -Math.cos(yaw)), rt = new V(Math.cos(yaw), 0, -Math.sin(yaw)); let ok = true;
      for (const k of [-2, 0, 2]) for (const m of [-2, 0, 3, 5]) { const o = new V(x, y + 0.4, z).addScaledVector(rt, k).addScaledVector(f, m); if (!!C.raycast(o, d, 60) === alSol) { ok = false; break; } const g = C.groundHeight?.(o.x, o.z, y + 2, 6); if (!Number.isFinite(g) || Math.abs(g - y) > .4) { ok = false; break; } }
      if (ok && !C.raycast(new V(x, y + 1.4, z), f, 7) && !C.raycast(new V(x, y + 1.4, z), rt, 5)) return { x, y, z, yaw };
    } return null; })();
    const st = { cam: null, s: null };
    E.addSystem({ priority: 200, runWhenPaused: true, update: () => { const c = st.cam; if (!c) return; const s = st.s, m = s.av.inst.model;
      const P = c.fijo || s.pos.clone(); if (c.quieta && !c.fijo) c.fijo = P; const t = P.clone(); t.y += c.h ?? 1; if (c.hueso) { s.av.inst.bones[c.hueso].getWorldPosition(t); t.y += c.dh || 0; }
      const a = (c.quieta ? (c.y0 ??= s.yaw) : s.yaw) + Math.PI + (c.ang || 0) * Math.PI / 180, q = (c.alto || 0) * Math.PI / 180; void m;
      cam.fov = c.fov || 35; cam.near = Math.min(cam.near, 0.08); cam.updateProjectionMatrix(); cam.position.set(t.x + Math.sin(a) * Math.cos(q) * c.dist, t.y + Math.sin(q) * c.dist, t.z + Math.cos(a) * Math.cos(q) * c.dist); cam.lookAt(t); cam.updateMatrixWorld(); } });
    const avanza = (s, dt) => { // un paso del actor según su guion
      let t = s.t, g = s.guion[s.guion.length - 1]; for (const x of s.guion) { if (t < x.t) { g = x; break; } t -= x.t; } s.t += dt;
      if (g !== s.g) { s.g = g; if (g.recarga) s.av.playReload(g.recarga); if (g.granada) s.av.playGrenade(); if (g.golpe) s.av.hitReact(new V(...g.golpe), 35, g.zona || 'torso'); }
      if (g.dispara) { s.ft = (s.ft || 0) - dt; if (s.ft <= 0) { s.av.fireKick(1); s.ft = 0.09; } }
      s.yaw += (g.giro || 0) * Math.PI / 180 * dt;
      const f = [-Math.sin(s.yaw), -Math.cos(s.yaw)], r = [Math.cos(s.yaw), -Math.sin(s.yaw)], mx = f[0] * (g.v || 0) + r[0] * (g.lat || 0), mz = f[1] * (g.v || 0) + r[1] * (g.lat || 0);
      const dx = mx - s.vel.x, dz = mz - s.vel.z, l = Math.hypot(dx, dz), k = l > 1e-6 ? Math.min(1, 7.5 * dt / l) : 0; s.vel.x += dx * k; s.vel.z += dz * k;
      if (!s.clavado) { s.pos.x += s.vel.x * dt; s.pos.z += s.vel.z * dt; } s.pos.y = suelo(s.pos.x, s.pos.z, s.pos.y);
      s.av.update(dt, { position: s.pos, yaw: s.yaw, aimYaw: s.yaw + (g.mira || 0) * Math.PI / 180, aimPitch: (g.pitch || 0) * Math.PI / 180, velocity: s.vel, onGround: true, crouch: !!g.agacha, sprint: !!g.esprinta, aiming: g.apunta ?? 0 });
      s.av.setLod(0, s.lodD ?? 3);
    };
    window.__F = {
      async pon(e) {
        const lug = sitio(e.sol !== false) || sitio(true); if (!lug) return 'sin sitio';
        const activos = e.grupo || [e.i || 0];
        for (const s of S) s.av.setVisible(activos.includes(S.indexOf(s)));
        const lst = [];
        for (const [k, i] of activos.entries()) { const s = S[i], w = e.armas?.[k] || e.arma; if (w) { await s.av.setWeapon(w); s.av.addedTo(E.scene); }
          if (s.av.dead) s.av.revive(); s.yaw = lug.yaw + (e.yaw || 0) * Math.PI / 180; const r = [Math.cos(s.yaw), -Math.sin(s.yaw)], q = (k - (activos.length - 1) / 2) * (e.gap || 1.1);
          s.pos = new V(lug.x + r[0] * q, lug.y, lug.z + r[1] * q); s.pos.y = suelo(s.pos.x, s.pos.z, s.pos.y); s.vel = new V(); s.t = 0; s.g = null; s.guion = e.guion?.[k]?.length ? e.guion[k] : e.guion || [{ t: 1e9, apunta: 1 }]; s.clavado = !!e.clavado; s.lodD = e.lodD; s.av.motor?.reinicia();
          const amb = L.world.ambientProbe?.factor?.(s.pos.clone().setY(s.pos.y + 1.3)); if (Number.isFinite(amb)) s.av.setAmbient(amb); s.av.setVisible(true);
          const n = Math.round((e.pre ?? 1.5) * 60); for (let j = 0; j < n; j++) avanza(s, 1 / 60); lst.push(s); }
        st.s = lst[e.foco || 0]; st.cam = { ...e.cam }; st.lst = lst;
        return `${lug.x.toFixed(1)},${lug.z.toFixed(1)} luz ${st.s.av.ambient?.toFixed(2)}`;
      },
      paso(n, cam) { for (const s of st.lst) for (let j = 0; j < n; j++) avanza(s, 1 / 60); if (cam) st.cam = { ...cam }; },
      medidas() { return S.map((s) => ({ v: s.variant.id, t: s.av.inst.geos.map((g) => [g.body.index.count / 3, g.gear.index.count / 3]) })); },
      S, L, st,
    };
  });
  const quieto = (n) => p.evaluate((n) => new Promise((r) => { const f = () => (n-- > 0 ? requestAnimationFrame(f) : r()); f(); }), n);
  if (op('js')) console.log(JSON.stringify(await p.evaluate(op('js'))));
  for (const e of E) {
    console.log(e.n, await p.evaluate((e) => window.__F.pon(e), e));
    const N = e.cuantos || 1;
    await quieto(e.asienta ?? 14);
    for (let k = 0; k < N; k++) {
      if (k) { await p.evaluate((n) => window.__F.paso(n), e.paso || 4); await quieto(5); }
      await p.screenshot({ path: `${out}/${e.n}${N > 1 ? '_' + String(k).padStart(2, '0') : ''}.jpg`, type: 'jpeg', quality: 92 });
    }
    for (const [j, c] of (e.mas || []).entries()) { await p.evaluate((c) => window.__F.paso(0, c), c); await quieto(14); await p.screenshot({ path: `${out}/${e.n}_${'bcdefgh'[j]}.jpg`, type: 'jpeg', quality: 92 }); }
  }
} catch (e) { console.log('FALLO', e.message); process.exitCode = 1; } finally { await b.close(); console.log('avisos y errores:', malos, '·', ((Date.now() - t0) / 1000).toFixed(0), 's'); }
