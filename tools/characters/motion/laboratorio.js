// Banco visual del motor de movimiento (lo sirve vite.mov.config.mjs en /mov.html; no entra en el juego).
//   /mov.html?map=albanchez&at=x,z&quality=high&mov=/mov/base.bdm&team=A&v=0&weapon=toro_ar
// Paso fijo a 60 Hz, sin bucle propio: window.__mov.tira({...}) simula un guion, fotografía los instantes pedidos y devuelve una
// tira en JPEG (data URL) y medidas. Guion: [[segundos, {v, dir, yaw, pitch, apunta, agachado, esprinta, asomo, hace, cojera, lado}], …]
import * as THREE from 'three/webgpu';
import { Engine } from '/src/core/Engine.js';
import { loadSettings, URLP } from '/src/config.js';
import { SoldierAvatar } from '/src/ai/character/SoldierAvatar.js';
import { SoldierAssets, VARIANTS } from '/src/ai/character/SoldierAssets.js';

const PI = Math.PI;
const wr = (a) => ((a + PI) % (2 * PI) + 2 * PI) % (2 * PI) - PI;
const DT = 1 / 60;

async function boot() {
  const engine = new Engine({ container: document.getElementById('app'), settings: loadSettings() });
  await engine.init();
  let world;
  if (URLP.has('arena')) world = await (await import('/src/game/TestArena.js')).createTestArena(engine);
  else world = await (await import('/src/world/World.js')).createWorld(engine, { mapId: URLP.get('map') || 'albanchez', quality: engine.settings.quality });
  if (!engine.collision.ready) engine.collision.finalize();
  engine.setWorld(world);
  engine.addSystem({ priority: 5, update: (dt) => world.update?.(dt, engine) });
  const assets = new SoldierAssets(engine);
  await assets.load();
  const cam = engine.camera, col = engine.collision, sold = [];
  const base = new THREE.Vector3().copy(world.spawnPoints?.A?.[0]?.position || new THREE.Vector3());
  if (URLP.has('at')) { const [x, z] = URLP.get('at').split(',').map(Number); base.set(x, base.y, z); }

  const nuevo = async (o = {}) => {
    const av = new SoldierAvatar({ engine, assets });
    const team = o.team || URLP.get('team') || 'A';
    await av.build({ team, variant: VARIANTS[team][o.v ?? Number(URLP.get('v') || 0)] });
    await av.setWeapon(o.arma || URLP.get('weapon') || 'toro_ar');
    // pose de reposo de los pies (la de las matrices inversas): para medir
    { const sk = av.inst.skeleton, R = (n) => sk.boneInverses[sk.bones.findIndex((b) => b.name === n)].clone().invert(); av._repPie = {};
      for (const l of ['l', 'r']) { const foot = R('foot_' + l), ball = R('ball_' + l); av._repPie[l] = { foot, ball, d: Math.sign(ball.elements[14] - foot.elements[14]) }; } }
    av.addedTo(engine.scene);
    const s = { av, x: 0, z: 0, yaw: 0, ay: 0, vx: 0, vz: 0, pitch: 0, ap: 0.35, t: 0, g: [[1, {}]], prev: null, y: 0, activo: true };
    sold.push(s);
    return s;
  };
  await nuevo();

  const paso = (st, o, h) => {
    const y1 = o.yaw || 0, da = wr(y1 - st.ay);
    st.ay += Math.sign(da) * Math.min(Math.abs(da) * (1 - Math.exp(-14 * h)), 9 * h);
    const mv = (o.v || 0) > 1.5 && (o.apunta ?? 0.35) < 0.3 ? y1 + (o.dir || 0) : st.ay;
    const d = wr(mv - st.yaw);
    st.yaw += Math.sign(d) * Math.min(Math.abs(d), 7 * h);
    const a = y1 + (o.dir || 0), k = 1 - Math.exp(-(o.acel || 10) * h), v = o.v || 0;
    st.vx += (-Math.sin(a) * v - st.vx) * k; st.vz += (-Math.cos(a) * v - st.vz) * k;
    st.x += st.vx * h; st.z += st.vz * h;
  };
  const ray = new THREE.Vector3(), abajo = new THREE.Vector3(0, -1, 0), n = new THREE.Vector3();
  const pos = new THREE.Vector3(), vel = new THREE.Vector3();
  const T = { t: [0.2, 0.4, 0.7, 1], pos: new Float32Array(12), vel: new Float32Array(8), yaw: new Float32Array(4) };
  const alt = (x, z, y) => col.groundHeight(x, z, y + 1.2, 6);
  let muestra = null;
  const mueve = (s, dt) => {
    const tt = s.t; let a = 0, g = s.g[s.g.length - 1][1];
    for (const [d, o] of s.g) { a += d; if (tt < a) { g = o; break; } }
    const av = s.av;
    if (g !== s.prev) {
      s.prev = g; const def = av.weapon?.tpl.def;
      if (g.hace === 'recarga') av.playReload(g.dur || (g.vacia ? def?.reload.empty?.time : def?.reload.tactical?.time) || 3);
      if (g.hace === 'granada') av.playGrenade();
      if (g.hace === 'golpe') av.hitReact(new THREE.Vector3(Math.sin(s.yaw), 0, Math.cos(s.yaw)), g.dano || 30, g.zona || 'torso');
      if (g.hace === 'muere') av.die(g.muerte || {});
    }
    if (g.hace === 'dispara' && Math.floor(tt * 11) !== Math.floor((tt - dt) * 11)) av.fireKick(1);
    paso(s, g, dt);
    const y = alt(s.x, s.z, s.y); if (Number.isFinite(y)) s.y += (y - s.y) * (1 - Math.exp(-20 * dt));
    ray.set(s.x, s.y + 1, s.z);
    const h = col.raycast(ray, abajo, 3); n.copy(h?.normal || THREE.Object3D.DEFAULT_UP); if (n.y < 0) n.negate();
    s.pitch += ((g.pitch || 0) - s.pitch) * (1 - Math.exp(-10 * dt));
    s.ap += ((g.apunta ?? 0.35) - s.ap) * (1 - Math.exp(-8 * dt));
    const fu = { ...s }; let u = 0;
    T.t.forEach((hh, i) => {
      while (u < hh - 1e-6) { paso(fu, g, 1 / 30); u += 1 / 30; }
      T.pos[i * 3] = fu.x; T.pos[i * 3 + 1] = s.y; T.pos[i * 3 + 2] = fu.z; T.vel[i * 2] = fu.vx; T.vel[i * 2 + 1] = fu.vz; T.yaw[i] = fu.yaw;
    });
    const c = performance.now();
    av.setLod(0, s.lejos ?? 3);
    av.update(dt, { position: pos.set(s.x, s.y, s.z), groundNormal: n, yaw: s.yaw, aimYaw: s.ay, aimPitch: s.pitch, velocity: vel.set(s.vx, 0, s.vz), onGround: true, crouch: !!g.agachado, sprint: !!g.esprinta, aiming: s.ap, trayectoria: URLP.has('sintray') ? undefined : T, asomo: g.asomo || 0, cojera: g.cojera || 0, ladoCojo: g.lado });
    s.ms = performance.now() - c;
    s.t += dt;
    muestra?.(s);
  };
  let camara = null;
  engine.addSystem({ priority: 40, update: () => {
    for (const s of sold) if (s.activo) mueve(s, DT);
    camara?.();
  } });
  const fotograma = () => { engine._last = performance.now() - 1000 * DT; engine._loop(); };

  // ---- fotos
  const pone = (o) => () => {
    const s = sold[o.i || 0], az = (o.az ?? 0) * PI / 180 + (o.rel ? s.yaw : 0), el = (o.el ?? 3) * PI / 180, d = o.d || 3.6;
    const cx = o.fija ? o.fija[0] : s.x, cz = o.fija ? o.fija[1] : s.z, y = s.y;
    // az 0: de frente (mirando al soldado, que mira hacia -Z con yaw 0); 90: su lado izquierdo
    cam.position.set(cx - Math.sin(az) * Math.cos(el) * d, y + (o.y ?? 0.95) + Math.sin(el) * d, cz - Math.cos(az) * Math.cos(el) * d);
    cam.fov = o.fov || 34; cam.updateProjectionMatrix();
    cam.lookAt(cx, y + (o.y ?? 0.95), cz);
    cam.updateMatrixWorld(true);
  };
  // suela en ejes de los huesos del pie y de los dedos, medida una vez con el soldado en reposo
  let _su = null;
  const SUELA = (av) => (_su ||= ['l', 'r'].map((l) => {
    const f = av._repPie[l], P = (h, x, y, z) => new THREE.Vector3(x, y, z).applyMatrix4(h.clone().invert()).toArray();
    const a = new THREE.Vector3().setFromMatrixPosition(f.foot), b = new THREE.Vector3().setFromMatrixPosition(f.ball);
    return [P(f.foot, a.x, 0, a.z - f.d * 0.07), P(f.foot, b.x, 0, b.z), P(f.ball, b.x, 0, b.z + f.d * 0.075)];
  }));
  const mov = {
    engine, world, sold, base, nuevo, assets, THREE, fotograma,
    /** filas: [{ g, t: [t0, t1, n], az, el, d, fov, y, at: [x,z], yaw, cw }] → { img, medidas } */
    async tira(filas, { ch = 300, ancho = 1980 } = {}) {
      const lz = document.createElement('canvas'); lz.width = ancho; lz.height = ch * filas.length;
      const cx = lz.getContext('2d'), med = [];
      const src = engine.renderer.domElement;
      for (let j = 0; j < filas.length; j++) {
        const f = filas[j], s = sold[0], [t0, t1, nn] = f.t, cw = Math.floor(ancho / nn);
        const p = f.at ? { x: f.at[0], z: f.at[1] } : base;
        if (f.arma && s.av.weaponId !== f.arma) await s.av.setWeapon(f.arma);
        if (s.av.dead) s.av.revive();
        const y0 = alt(p.x, p.z, f.y0 ?? base.y);
        Object.assign(s, { x: p.x, z: p.z, y: Number.isFinite(y0) ? y0 : base.y, yaw: f.yaw || 0, ay: f.yaw || 0, vx: 0, vz: 0, pitch: 0, t: 0, g: f.g.map(([d, o]) => [d, f.yaw ? { ...o, yaw: (o.yaw || 0) + f.yaw } : o]), prev: null, ap: f.g[0][1].apunta ?? 0.35 });
        const amb = world.ambientProbe?.factor(new THREE.Vector3(p.x, s.y + 1.3, p.z)); if (Number.isFinite(amb)) s.av.setAmbient(amb);
        s.av.motor?.reinicia();
        camara = pone(f);
        // patinaje y penetración de la suela: talón, bola y punta sobre su propio suelo; cuenta lo que esté a menos de 1,4 cm del más
        // bajo mientras el pie pisa (con el motor, lo que él da por apoyado; con los clips antiguos, a menos de 1,5 cm del suelo)
        const ant = [null, null], S = SUELA; let sk = [], ms = [], pen = 0;
        muestra = (q) => {
          ms.push(q.ms);
          ['l', 'r'].forEach((l, i) => {
            const pt = [[0, 'foot_'], [1, 'foot_'], [2, 'ball_']].map(([n, h]) => { const v = new THREE.Vector3(...S(q.av)[i][n]).applyMatrix4(q.av.b[h + l].matrixWorld), g = alt(v.x, v.z, v.y); return { x: v.x, z: v.z, h: v.y - (Number.isFinite(g) ? g : q.y) }; });
            const mn = Math.min(...pt.map((v) => v.h)), ap = q.av.motor ? q.av.motor.loco.pies.pie[i].apoya : mn < 0.015;
            pen = Math.max(pen, -mn);
            if (ap && ant[i]) sk.push(Math.min(...pt.map((v, n) => (v.h < mn + 0.014 ? Math.hypot(v.x - ant[i][n].x, v.z - ant[i][n].z) / DT * 100 : 1e9))));
            ant[i] = ap ? pt : null;
          });
        };
        for (let k = 0; k < 3; k++) fotograma(); // que asiente la cámara
        s.t = 0; s.prev = null; sk = []; ms = [];
        let k = 0;
        while (k < nn) {
          // la foto sale del último fotograma de la tarea del navegador: hay que ceder antes de cada una
          if (s.t + DT >= t0 + (nn > 1 ? ((t1 - t0) * k) / (nn - 1) : 0) - 1e-6) await new Promise((r) => requestAnimationFrame(r));
          fotograma();
          while (k < nn && s.t >= t0 + (nn > 1 ? ((t1 - t0) * k) / (nn - 1) : 0) - 1e-6) {
            const e = Math.min(src.width / cw, src.height / ch), w = cw * e, h = ch * e;
            cx.drawImage(src, (src.width - w) / 2, (src.height - h) / 2, w, h, k * cw, j * ch, cw - 2, ch - 2);
            k++;
          }
          if (Math.round(s.t * 60) % 20 === 0) await new Promise((r) => setTimeout(r));
        }
        muestra = null;
        const o = [...sk].sort((a, b) => a - b), me = [...ms].sort((a, b) => a - b);
        med.push({ patina: +(sk.reduce((a, b) => a + b, 0) / Math.max(1, sk.length)).toFixed(2), p95: +(o[Math.floor(o.length * 0.95)] || 0).toFixed(1), pen: +(pen * 100).toFixed(1), ms: +(ms.reduce((a, b) => a + b, 0) / ms.length).toFixed(3), msp95: +me[Math.floor(me.length * 0.95)].toFixed(3) });
      }
      return { img: lz.toDataURL('image/jpeg', 0.9), med };
    },
  };
  window.__mov = mov;
  await engine.prewarm(2);
  for (let i = 0; i < 4; i++) fotograma();
  window.__BDB_READY = true;
}
boot().catch((e) => { console.error('[mov] error', e, e?.stack); window.__BDB_READY = true; });
