// AI Lab (dev/ai.html): banco de pruebas de soldados y bots sobre el motor real.
//   ?view=battle  (por defecto) bots=N (6 vs 6) combatiendo; cam=orbit|follow|fp|top; i=índice del bot seguido
//   ?view=lineup  variantes en fila: pose=idle|aim|walk|run|sprint|crouch|crouchwalk|strafe|back|reload|fire|death|mix
//                 team=A|B|all · side=front|back|left · close=1&i=k (primer plano)
//   ?view=anim    un soldado desplazándose de verdad: speed=m/s dir=fwd|back|left|right crouch=1 (deslizamiento de pies)
//   ?map=albanchez  mapa (por defecto calle_del_sol)
//   ?arena=1      arena de pruebas en lugar de calle_del_sol · difficulty=recluta|regular|veterano · nohud=1
import * as THREE from 'three/webgpu';
import { Engine } from '../../core/Engine.js';
import { loadSettings, URLP } from '../../config.js';
import { Combat } from '../../combat/Combat.js';
import { BotManager } from '../BotManager.js';
import { SoldierAvatar } from '../character/SoldierAvatar.js';
import { SoldierAssets, VARIANTS } from '../character/SoldierAssets.js';

const $ = (id) => document.getElementById(id);
const num = (k, d) => (URLP.has(k) ? Number(URLP.get(k)) : d);
const str = (k, d) => URLP.get(k) || d;
const _v = new THREE.Vector3();
const _v2 = new THREE.Vector3();

if (URLP.has('nohud')) document.body.classList.add('nohud');

async function boot() {
  const settings = loadSettings();
  const engine = new Engine({ container: $('app'), settings });
  await engine.init();
  const lab = { engine, settings };
  window.__lab = lab;
  window.__BDB = { engine };

  // ---------------------------------------------------------------- mundo
  let world = null;
  if (!URLP.has('arena')) {
    try {
      const { createWorld } = await import('../../world/World.js');
      world = await createWorld(engine, { mapId: str('map', 'calle_del_sol'), quality: settings.quality });
    } catch (e) {
      console.error('[lab] createWorld falló; arena de pruebas', e);
      engine.collision.clear();
      world = null;
    }
  }
  if (!world) {
    const { createTestArena } = await import('../../game/TestArena.js');
    world = await createTestArena(engine);
  }
  if (!engine.collision.ready) engine.collision.finalize();
  engine.setWorld(world);
  engine.addSystem({ priority: 5, update: (dt) => world.update?.(dt, engine) });
  lab.world = world;

  const bus = engine.bus;
  const combat = new Combat({ engine, collision: engine.collision, bus });
  engine.addSystem(combat);
  lab.combat = combat;
  try {
    const { FXSystem } = await import('../../fx/FXSystem.js');
    lab.fx = engine.addSystem(new FXSystem({ engine, bus }));
  } catch (e) {
    console.warn('[lab] FX no disponibles', e);
  }
  try {
    const { GrenadeSystem } = await import('../../weapons/Grenades.js');
    const g = new GrenadeSystem({ engine, combat, bus });
    lab.grenades = g;
    engine.addSystem({ priority: 21, update: (dt) => g.update(dt) });
  } catch (e) {
    console.warn('[lab] granadas no disponibles', e);
  }

  const view = str('view', 'battle');
  if (view === 'lineup') await setupLineup(lab);
  else if (view === 'anim') await setupAnim(lab);
  else await setupBattle(lab);

  // HUD
  let hudT = 0;
  engine.addSystem({
    priority: 99,
    runWhenPaused: true,
    update: (dt) => {
      hudT -= dt;
      if (hudT > 0) return;
      hudT = 0.25;
      $('hud').textContent = lab.hudText ? lab.hudText() : '';
    },
  });
  window.__BDB_STATS = () => ({ ...engine.stats(), ...(lab.extraStats ? lab.extraStats() : {}) });

  await engine.prewarm(2);
  engine.start();
  // dejar que se asiente la animación antes de marcar listo
  await new Promise((r) => setTimeout(r, 300));
  window.__BDB_READY = true;
}

// ================================================================== BATALLA
async function setupBattle(lab) {
  const { engine, world, combat } = lab;
  const bus = engine.bus;
  const fakeMatch = { player: null, mode: { teams: true } };
  const bm = new BotManager({ engine, world, combat, collision: engine.collision, bus, match: fakeMatch, difficulty: str('difficulty', lab.settings.difficulty) });
  await bm.init();
  engine.addSystem(bm);
  lab.bm = bm;
  const total = num('bots', 12);
  const sp = world.spawnPoints || {};
  const pick = (team) => {
    const list = sp[team]?.length ? sp[team] : [...(sp.A || []), ...(sp.B || [])];
    if (!list.length) return { position: new THREE.Vector3(), yaw: 0 };
    let best = null, bestS = -1e9;
    for (const s of list) {
      let minD = 1e9;
      for (const e of combat.entities) if (e.alive && e.team !== team) minD = Math.min(minD, e.position.distanceTo(s.position));
      let crowd = 0;
      for (const e of combat.entities) if (e.alive && e.position.distanceTo(s.position) < 1.5) crowd++;
      const sc = Math.min(minD, 60) - crowd * 30 + Math.random() * 8;
      if (sc > bestS) { bestS = sc; best = s; }
    }
    return best;
  };
  const names = ['Toro', 'Rayo', 'Chispa', 'Halcón', 'Lince', 'Brasa', 'Sombra', 'Trueno', 'Coyote', 'Puma', 'Cobra', 'Mistral', 'Zorro', 'Nieve', 'Tizón', 'Bruma'];
  let n = 0;
  for (let i = 0; i < total; i++) {
    const team = i % 2 ? 'B' : 'A';
    const s = pick(team);
    await bm.spawn({ team, name: names[n++ % names.length], position: s.position.clone(), yaw: s.yaw });
  }
  // respawn + marcador
  const score = { A: 0, B: 0 };
  const queue = [];
  bus.on('kill', (e) => {
    const v = e.victim;
    if (e.killer && e.killer !== v && e.killer.team) score[e.killer.team]++;
    if (v?.isBot) queue.push({ bot: v, at: engine.time.elapsed + 3 });
  });
  engine.addSystem({
    priority: 31,
    update: () => {
      for (let i = queue.length - 1; i >= 0; i--) {
        if (engine.time.elapsed < queue[i].at) continue;
        const { bot } = queue[i];
        queue.splice(i, 1);
        const s = pick(bot.team);
        bm.respawn(bot, s.position, s.yaw);
      }
    },
  });

  // cámara
  const cam = engine.camera;
  const modes = ['orbit', 'follow', 'fp', 'top'];
  let mode = str('cam', 'orbit');
  let idx = num('i', 0);
  let ang = num('ang', 0.6);
  const b = world.bounds && !world.bounds.isEmpty() ? world.bounds : new THREE.Box3(new THREE.Vector3(-40, 0, -40), new THREE.Vector3(40, 10, 40));
  const center = b.getCenter(new THREE.Vector3());
  center.y = 0;
  const camPos = new THREE.Vector3();
  const camLook = new THREE.Vector3();
  let init = true;
  const followed = () => bm.bots[((idx % bm.bots.length) + bm.bots.length) % bm.bots.length];
  engine.addSystem({
    priority: 90,
    runWhenPaused: true,
    update: (dt) => {
      const bot = followed();
      for (const o of bm.bots) o.avatar?.setVisible(!(mode === 'fp' && o === bot && o.alive));
      const k = init ? 1 : 1 - Math.exp(-6 * dt);
      init = false;
      if (mode === 'orbit') {
        ang += dt * num('spin', 0.05);
        const R = num('r', 46);
        const tgt = _v.set(center.x + Math.sin(ang) * R, num('ch', 26), center.z + Math.cos(ang) * R);
        camPos.lerp(tgt, k);
        camLook.lerp(_v2.copy(center).setY(0), k);
        cam.position.copy(camPos);
        cam.lookAt(camLook);
      } else if (mode === 'top') {
        cam.position.set(center.x, num('ch', 95), center.z + 0.01);
        cam.lookAt(center);
      } else if (bot) {
        const yaw = bot.aimYaw;
        const fx = -Math.sin(yaw), fz = -Math.cos(yaw);
        const rx = Math.cos(yaw), rz = -Math.sin(yaw);
        if (mode === 'fp') {
          cam.position.copy(bot.eyePosition);
          const p = bot.aimPitch + bot.recoilPitch;
          cam.lookAt(_v.copy(bot.eyePosition).add(_v2.set(fx * Math.cos(p), Math.sin(p), fz * Math.cos(p))));
        } else {
          const back = num('back', 3.4);
          const tgt = _v.set(bot.position.x - fx * back + rx * 0.75, bot.position.y + (bot.crouched ? 1.5 : 1.9), bot.position.z - fz * back + rz * 0.75);
          // no atravesar paredes
          const eye = _v2.copy(bot.position).setY(bot.position.y + 1.6);
          const dir = tgt.clone().sub(eye);
          const len = dir.length();
          const hit = engine.collision.raycast(eye, dir.normalize(), len);
          if (hit) tgt.copy(eye).addScaledVector(dir, Math.max(0.3, hit.distance - 0.25));
          camPos.lerp(tgt, k);
          cam.position.copy(camPos);
          const p = bot.aimPitch;
          camLook.lerp(_v.copy(bot.eyePosition).add(_v2.set(fx * 12 * Math.cos(p), 12 * Math.sin(p) - 0.8, fz * 12 * Math.cos(p))), k);
          cam.lookAt(camLook);
        }
      }
    },
  });
  window.addEventListener('keydown', (e) => {
    const key = e.key.toLowerCase();
    if (key === 'c') { mode = modes[(modes.indexOf(mode) + 1) % modes.length]; init = true; }
    if (key === 'n') { idx++; init = true; }
    if (key === 'b') { idx--; init = true; }
    if (key === 'p') engine.paused = !engine.paused;
    if (key === 'h') document.body.classList.toggle('nohud');
    if (key === 'k') followed()?.takeDamage(999, { attacker: null, dir: new THREE.Vector3(0, 0, -1) });
  });
  lab.setCam = (m, i) => { mode = m; if (i !== undefined) idx = i; init = true; };
  lab.extraStats = () => ({
    aiMs: +bm.stats.ms.toFixed(2), los: bm.stats.los, anim: bm.stats.anim, alive: bm.bots.filter((x) => x.alive).length,
    bots: bm.bots.length, score: { ...score }, nav: bm.nav.stats,
  });
  let animAcc = 0, aiAcc = 0, frames = 0;
  engine.addSystem({ priority: 98, update: () => { frames++; animAcc += bm.stats.anim; aiAcc += bm.stats.ms; bm.stats.anim = 0; } });
  lab.hudText = () => {
    const st = engine.stats();
    const bot = followed();
    const aiMs = frames ? aiAcc / frames : 0;
    const anims = frames ? animAcc / frames : 0;
    frames = 0; aiAcc = 0; animAcc = 0;
    let t = `${st.backend}  ${st.fps} fps  ${st.frameMs} ms  dc ${st.drawCalls}  tris ${(st.triangles / 1000).toFixed(0)}k\n`;
    t += `IA ${aiMs.toFixed(2)} ms/frame  LOS ${bm.stats.los}  anim ${anims.toFixed(1)}/frame  vivos ${bm.bots.filter((x) => x.alive).length}/${bm.bots.length}\n`;
    t += `LOBOS ${score.A} - ${score.B} CUERVOS   dificultad ${bm.diff.id}   navmesh ${bm.nav.ready ? bm.nav.stats.ms + ' ms' : 'NO'}\n`;
    if (bot && mode !== 'orbit' && mode !== 'top') {
      const br = bot.brain;
      t += `[${mode}] ${bot.name} (${bot.team}, ${bot.variant}) ${bot.alive ? '' : 'MUERTO'}  vida ${Math.round(bot.health)}  ${bot.weapon.id} ${bot.weapon.ammo}/${bot.weapon.def.magSize}${bot.weapon.reloading ? ' R' : ''}\n`;
      t += `modo ${br.mode}${br.cover ? ' cover:' + br.cover.state : ''}  objetivo ${br.target ? br.target.name : '-'}  vel ${Math.hypot(bot.velocity.x, bot.velocity.z).toFixed(1)}  ${bot.crouched ? 'agachado' : ''}`;
    }
    return t;
  };
}

// ================================================================== FILA DE VARIANTES
function poseState(pose, i, t) {
  const s = { vel: 0, dir: 'fwd', aiming: 0, crouch: false, sprint: false };
  const p = pose === 'mix' ? ['aim', 'idle', 'walk', 'crouch', 'reload', 'strafe'][i % 6] : pose;
  if (p === 'aim' || p === 'fire') s.aiming = 1;
  if (p === 'walk') { s.vel = 1.5; s.aiming = 0.5; }
  if (p === 'run') { s.vel = 4.6; }
  if (p === 'sprint') { s.vel = 6.8; s.sprint = true; }
  if (p === 'crouch') { s.crouch = true; s.aiming = 1; }
  if (p === 'crouchwalk') { s.crouch = true; s.vel = 2.0; s.aiming = 0.8; }
  if (p === 'strafe') { s.vel = 2.0; s.dir = 'right'; s.aiming = 1; }
  if (p === 'back') { s.vel = 1.6; s.dir = 'back'; s.aiming = 1; }
  if (p === 'strafe_run') { s.vel = 4.6; s.dir = 'right'; s.aiming = 1; }
  if (p === 'turn') { s.aiming = 1; s.yawOsc = Math.sin(t * 1.3) * 1.6; } // giro en el sitio (pico 2,1 rad/s)
  s.pose = p;
  void t;
  return s;
}

async function setupLineup(lab) {
  const { engine, world } = lab;
  const assets = new SoldierAssets(engine);
  await assets.load();
  const teamSel = str('team', 'all');
  const list = teamSel === 'A' ? VARIANTS.A.map((v) => ['A', v]) : teamSel === 'B' ? VARIANTS.B.map((v) => ['B', v]) : [...VARIANTS.A.map((v) => ['A', v]), ...VARIANTS.B.map((v) => ['B', v])];
  const weapons = ['toro_ar', 'chispa_smg', 'toro_ar', 'trueno_sg', 'halcon_sr', 'toro_ar'];
  // lugar: parámetro at=x,z o el primer spawn A
  let base;
  if (URLP.has('at')) {
    const [x, z] = URLP.get('at').split(',').map(Number);
    base = new THREE.Vector3(x, 0, z);
  } else {
    base = (world.spawnPoints?.A?.[0]?.position || new THREE.Vector3()).clone();
  }
  let faceYaw = num('yaw', 0); // los soldados miran hacia -Z rotado por yaw
  const fwd = new THREE.Vector3(-Math.sin(faceYaw), 0, -Math.cos(faceYaw));
  const right = new THREE.Vector3(Math.cos(faceYaw), 0, -Math.sin(faceYaw));
  const gap = num('gap', 1.05);
  let pose = str('pose', 'aim');
  // rampa de prueba: ramp=25 (pendiente en %), rampyaw=grados (0: sube hacia -Z; 90: hacia -X)
  const slope = num('ramp', 0) / 100;
  let rampN = null;
  let rampY = null;
  if (slope > 0) {
    const ry = THREE.MathUtils.degToRad(num('rampyaw', 0));
    const up = new THREE.Vector3(-Math.sin(ry), 0, -Math.cos(ry));
    const gy0 = engine.collision.groundHeight?.(base.x, base.z, base.y + 3, 10);
    // el borde de abajo de la rampa (a 8 m del centro) queda a ras del suelo: nadie se hunde en el pavimento
    const y0 = (Number.isFinite(gy0) ? gy0 : base.y) + slope * 8 + 0.02;
    rampN = new THREE.Vector3(-slope * up.x, 1, -slope * up.z).normalize();
    rampY = (x, z) => y0 + slope * ((x - base.x) * up.x + (z - base.z) * up.z);
    const mat = new THREE.MeshStandardNodeMaterial({ color: 0x8a8580, roughness: 0.85 });
    const ramp = new THREE.Mesh(new THREE.BoxGeometry(16, 0.4, 16), mat);
    ramp.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), rampN);
    ramp.position.set(base.x, y0, base.z).addScaledVector(rampN, -0.2);
    ramp.castShadow = ramp.receiveShadow = true;
    engine.scene.add(ramp);
  }
  const sold = [];
  for (let i = 0; i < list.length; i++) {
    const [team, variant] = list[i];
    const av = new SoldierAvatar({ engine, assets });
    await av.build({ team, variant });
    await av.setWeapon(str('weapon', weapons[i % weapons.length]));
    av.addedTo(engine.scene);
    const pos = base.clone().addScaledVector(right, (i - (list.length - 1) / 2) * gap);
    const gy = rampY ? rampY(pos.x, pos.z) : engine.collision.groundHeight?.(pos.x, pos.z, pos.y + 3, 10);
    if (Number.isFinite(gy)) pos.y = gy;
    // luz ambiente del sitio, como en la partida (BotManager): sonda del lightmap a 1,3 m
    const amb = (engine.world || world)?.ambientProbe?.factor(pos.clone().setY(pos.y + 1.3));
    if (Number.isFinite(amb)) av.setAmbient(amb);
    sold.push({ av, pos, team, variant, i, t: 0, reloadT: 0, fireT: 0, dead: false, amb });
  }
  lab.soldiers = sold;
  let side = str('side', 'front');
  let close = URLP.has('close');
  let ci = num('i', 0);
  const cam = engine.camera;
  // fov=N estrecha el objetivo (retratos); dist=N fuerza la distancia de cámara
  if (URLP.has('fov')) { cam.fov = num('fov', 50); cam.updateProjectionMatrix(); }
  const vfov = cam.fov * Math.PI / 180;
  const width = list.length * gap + 0.6;
  const fitH = 2.3 / 2 / Math.tan(vfov / 2) * 1.1; // que quepa la altura de un soldado
  const fitW = (width / 2) / Math.tan(Math.atan(Math.tan(vfov / 2) * cam.aspect)) * 1.08;
  let dist = URLP.has('dist') ? num('dist', 4) : close ? 1.55 : Math.max(fitH, fitW);
  const aimPitch = num('pitch', 0);
  engine.addSystem({
    priority: 40,
    update: (dt) => {
      for (const s of sold) {
        s.t += dt;
        const st = poseState(pose, s.i, s.t);
        let vx = 0, vz = 0;
        const yaw = faceYaw + num('turn', 0) + (st.yawOsc || 0);
        const f = [-Math.sin(yaw), -Math.cos(yaw)];
        const r = [Math.cos(yaw), -Math.sin(yaw)];
        if (st.dir === 'fwd') { vx = f[0] * st.vel; vz = f[1] * st.vel; }
        if (st.dir === 'back') { vx = -f[0] * st.vel; vz = -f[1] * st.vel; }
        if (st.dir === 'right') { vx = r[0] * st.vel; vz = r[1] * st.vel; }
        if (st.pose === 'reload') {
          s.reloadT -= dt;
          if (s.reloadT <= 0) { s.av.playReload(2.6); s.reloadT = 3.4; }
        }
        if (st.pose === 'fire') {
          s.fireT -= dt;
          if (s.fireT <= 0) { s.av.fireKick(1); s.fireT = 0.1; }
        }
        if (st.pose === 'death' && !s.dead && s.t > 0.4) { s.av.die({ headshot: s.i % 2 === 1 }); s.dead = true; }
        s.av.update(dt, {
          position: s.pos, yaw, aimYaw: yaw, aimPitch, velocity: _v.set(vx, 0, vz), onGround: true, groundNormal: rampN || undefined,
          crouch: st.crouch, sprint: st.sprint, aiming: st.aiming,
        });
        s.av.setLod(0, 3);
      }
      // cámara
      const mid = sold.length ? (close ? sold[Math.min(ci, sold.length - 1)].pos : base) : base;
      const sgn = side === 'back' ? -1 : 1;
      if (side === 'left') {
        cam.position.copy(mid).addScaledVector(right, -dist).setY(mid.y + (close ? 1.55 : 1.25));
      } else if (side === 'quarter') {
        // tres cuartos por delante y a la izquierda (fila en diagonal: se ven todos y el perfil de los pies)
        cam.position.copy(mid).addScaledVector(fwd, dist * 0.71).addScaledVector(right, -dist * 0.71).setY(mid.y + (close ? 1.55 : 1.25));
      } else {
        cam.position.copy(mid).addScaledVector(fwd, dist * sgn).setY(mid.y + (close ? 1.6 : 1.25));
      }
      if (rampY) {
        // sobre la rampa: la cámara y el punto de mira siguen la superficie
        cam.position.y = rampY(cam.position.x, cam.position.z) + (close ? 1.55 : 1.25);
        cam.lookAt(_v2.copy(mid).setY(rampY(mid.x, mid.z) + (close ? 1.5 : 0.95)));
      } else cam.lookAt(_v2.copy(mid).setY(mid.y + (close ? 1.5 : 0.95)));
    },
  });
  // varias vistas en una sola carga de página (capturas por lotes):
  //   __lab.view({ at: [x, z], yaw, dist, close: true|false, i, side, pose })  → devuelve la luz ambiente de cada soldado
  lab.view = (o = {}) => {
    if (o.yaw != null) {
      faceYaw = o.yaw;
      fwd.set(-Math.sin(faceYaw), 0, -Math.cos(faceYaw));
      right.set(Math.cos(faceYaw), 0, -Math.sin(faceYaw));
    }
    if (o.at) base.set(o.at[0], base.y, o.at[1]);
    if (o.at || o.yaw != null) {
      for (const s of sold) {
        s.pos.copy(base).addScaledVector(right, (s.i - (sold.length - 1) / 2) * gap);
        const gy = engine.collision.groundHeight?.(s.pos.x, s.pos.z, s.pos.y + 3, 10);
        if (Number.isFinite(gy)) s.pos.y = gy;
        const amb = (engine.world || world)?.ambientProbe?.factor(s.pos.clone().setY(s.pos.y + 1.3));
        if (Number.isFinite(amb)) { s.av.setAmbient(amb); s.amb = amb; }
      }
    }
    if (o.dist != null) dist = o.dist;
    if (o.close != null) close = !!o.close;
    if (o.i != null) ci = o.i;
    if (o.side) side = o.side;
    if (o.pose) { pose = o.pose; for (const s of sold) s.t = 0; }
    if (o.blink !== undefined) for (const s of sold) s.av.blinkHold = o.blink; // 0..1 fija los párpados; null = parpadeo normal
    return sold.map((s) => +(s.amb ?? 1).toFixed(2));
  };
  lab.hudText = () => {
    const st = engine.stats();
    return `${st.backend} ${st.fps} fps  dc ${st.drawCalls}  tris ${(st.triangles / 1000).toFixed(0)}k\nlineup pose=${pose}  ${sold.map((s) => s.variant.id).join(', ')}`;
  };
  lab.extraStats = () => ({ soldiers: sold.length, tris: sold.map((s) => assets.geometry(s.variant).tris) });
}

// ================================================================== ANIMACIÓN EN MOVIMIENTO
async function setupAnim(lab) {
  const { engine, world } = lab;
  const assets = new SoldierAssets(engine);
  await assets.load();
  const team = str('team', 'A');
  const variant = VARIANTS[team][num('v', 0)];
  const av = new SoldierAvatar({ engine, assets });
  await av.build({ team, variant });
  await av.setWeapon(str('weapon', 'toro_ar'));
  av.addedTo(engine.scene);
  const base = (world.spawnPoints?.A?.[0]?.position || new THREE.Vector3()).clone();
  if (URLP.has('at')) {
    const [x, z] = URLP.get('at').split(',').map(Number);
    base.set(x, base.y, z);
  }
  const speed = num('speed', 1.5);
  const dir = str('dir', 'fwd');
  const crouch = URLP.has('crouch');
  const yaw0 = num('yaw', 0);
  const L = num('len', 5);
  const pos = base.clone();
  let travel = 0;
  let sign = 1;
  const cam = engine.camera;
  engine.addSystem({
    priority: 40,
    update: (dt) => {
      const f = [-Math.sin(yaw0), -Math.cos(yaw0)];
      const r = [Math.cos(yaw0), -Math.sin(yaw0)];
      let d = dir === 'fwd' ? f : dir === 'back' ? [-f[0], -f[1]] : dir === 'right' ? r : [-r[0], -r[1]];
      travel += speed * dt * sign;
      if (Math.abs(travel) > L) { sign = -sign; travel = Math.sign(travel) * L; }
      // para avanzar/retroceder se gira el cuerpo al invertir; los laterales mantienen el yaw
      let yaw = yaw0;
      let vx = d[0] * speed * sign, vz = d[1] * speed * sign;
      if (dir === 'fwd' && sign < 0) yaw = yaw0 + Math.PI;
      if (dir === 'back' && sign < 0) yaw = yaw0 + Math.PI;
      pos.set(base.x + d[0] * travel, base.y, base.z + d[1] * travel);
      const gy = engine.collision.groundHeight?.(pos.x, pos.z, pos.y + 2, 6);
      if (Number.isFinite(gy)) pos.y = gy;
      av.update(dt, { position: pos, yaw, aimYaw: yaw, aimPitch: 0, velocity: _v.set(vx, 0, vz), onGround: true, crouch, sprint: speed > 5.5, aiming: num('aim', 0.6) });
      av.setLod(0, 3);
      // cámara lateral siguiendo
      const side = num('side', 4.2);
      const pr = [Math.cos(yaw0 + Math.PI / 2 * (dir === 'left' || dir === 'right' ? 1 : 0)), -Math.sin(yaw0 + Math.PI / 2 * (dir === 'left' || dir === 'right' ? 1 : 0))];
      cam.position.set(pos.x + pr[0] * side, pos.y + 1.1, pos.z + pr[1] * side);
      cam.lookAt(pos.x, pos.y + 0.8, pos.z);
    },
  });
  lab.avatar = av;
  lab.hudText = () => `${engine.stats().fps} fps  anim speed=${speed} dir=${dir}${crouch ? ' crouch' : ''}  phase ${av.phase.toFixed(2)}`;
}

boot().catch((e) => {
  console.error('[lab] error', e, e?.stack);
  $('hud').textContent = 'ERROR: ' + e.message;
  window.__BDB_READY = true;
});
