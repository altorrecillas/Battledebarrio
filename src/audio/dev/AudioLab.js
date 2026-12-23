// Audio Lab (dev/audio.html): audition every sound, move a source around the listener (HRTF, distance,
// air absorption, occlusion behind a wall, interior reverb) and fire the same bus events the game emits.
import { AudioSystem } from '../AudioSystem.js';
import { SOUND_FILES, AUDIO_TOTAL_BYTES } from '../soundManifest.js';
import { WEAPONS } from '../SoundDefs.js';
import { EventBus } from '../../core/EventBus.js';

const $ = (id) => document.getElementById(id);
const bus = new EventBus();
const listener = { x: 0, y: 1.7, z: 0, yaw: 0 };
const source = { x: 10, y: 1.5, z: -16 };
const camera = { matrixWorld: { elements: new Float32Array(16) } };
const wall = { ax: -14, az: -6, bx: 14, bz: -6 };
const opt = { occl: false, indoor: false, orbit: false, emitters: false, span: 60, height: 0 };
const world = { audioEmitters: null };
const EMITTERS = [
  { sound: 'amb.fountain', position: { x: 10, y: 0.6, z: -8 } },
  { sound: 'amb.tv', position: { x: -14, y: 4, z: 6 } },
  { sound: 'amb.ac_unit', position: { x: 8, y: 5, z: 14 } },
  { sound: 'amb.pigeons', position: { x: -6, y: 7, z: -16 } },
];

function segX(ax, az, bx, bz, cx, cz, dx, dz) {
  const d = (bx - ax) * (dz - cz) - (bz - az) * (dx - cx);
  if (Math.abs(d) < 1e-9) return false;
  const u = ((cx - ax) * (dz - cz) - (cz - az) * (dx - cx)) / d;
  const v = ((cx - ax) * (bz - az) - (cz - az) * (bx - ax)) / d;
  return u > 0 && u < 1 && v > 0 && v < 1;
}

const collision = {
  lineOfSight: (a, b) => !opt.occl || !segX(a.x, a.z, b.x, b.z, wall.ax, wall.az, wall.bx, wall.bz),
  raycast: () => (opt.indoor ? { point: { ...listener }, normal: { x: 0, y: -1, z: 0 }, distance: 2, surface: 'plaster' } : null),
  surfaceBelow: () => 'concrete',
};
const engine = { bus, camera, collision, world };
const audio = new AudioSystem({ engine, bus });
window.audio = audio;
window.bus = bus;

const player = { isPlayer: true, team: 'A', alive: true, health: 100, maxHealth: 100, position: listener };
const bot = { isPlayer: false, team: 'B', position: source };

function updateCamera() {
  const y = (listener.yaw * Math.PI) / 180;
  const e = camera.matrixWorld.elements;
  const fx = -Math.sin(y), fz = -Math.cos(y);
  e.set([-fz, 0, fx, 0, 0, 1, 0, 0, -fx, 0, -fz, 0, listener.x, listener.y, listener.z, 1]);
  // columns: right = (cos y, 0, -sin y) = (-fz, 0, fx); up; back = -forward
}

// ------------------------------------------------------------------ header
$('unlock').onclick = async () => {
  await audio.unlock();
  $('unlock').textContent = audio.ctx?.state === 'running' ? 'Audio activo' : 'Reintentar';
  bus.emit('player:spawn', { player });
};
const vols = $('vols');
for (const k of ['master', 'sfx', 'ui', 'music', 'ambience']) {
  const l = document.createElement('label');
  l.innerHTML = `${k} <input type="range" min="0" max="1" step="0.01" value="${audio.volumes[k]}" data-sfx="none" />`;
  l.querySelector('input').oninput = (ev) => audio.setVolumes({ [k]: +ev.target.value });
  vols.appendChild(l);
}

// ------------------------------------------------------------------ sound list
let selected = null;
let loopVoice = null;
const list = $('sounds');
function buildList(filter = '') {
  list.textContent = '';
  const cats = {};
  for (const [name, s] of Object.entries(SOUND_FILES)) {
    if (filter && !name.includes(filter)) continue;
    (cats[s.cat] ||= []).push(name);
  }
  for (const [cat, names] of Object.entries(cats).sort()) {
    const box = document.createElement('div');
    box.className = 'cat';
    box.innerHTML = `<h3>${cat} (${names.length})</h3>`;
    for (const name of names.sort()) {
      const s = SOUND_FILES[name];
      const row = document.createElement('div');
      row.className = 'row';
      const n = document.createElement('span');
      n.className = 'n';
      n.textContent = name + (s.loop ? '  ⟳' : '');
      row.appendChild(n);
      const play = (variant) => {
        selected = name;
        $('loopSel').textContent = `bucle: ${name}`;
        const pos = $('at3d').checked ? { ...source } : undefined;
        audio.play(name, { variant, position: pos, loop: false });
      };
      if (s.files.length > 1) {
        const rr = document.createElement('button');
        rr.textContent = 'rr';
        rr.title = 'round-robin + random pitch/volume';
        rr.dataset.sfx = 'none';
        rr.onclick = () => play(undefined);
        row.appendChild(rr);
      }
      s.files.forEach((f, i) => {
        const b = document.createElement('button');
        b.textContent = String(i + 1);
        b.title = f;
        b.dataset.sfx = 'none';
        b.onclick = () => play(i);
        row.appendChild(b);
      });
      const d = document.createElement('span');
      d.className = 'd';
      d.textContent = `${s.files.length}× ${Math.min(...s.dur).toFixed(2)}–${Math.max(...s.dur).toFixed(2)} s ${s.ch === 2 ? 'st' : 'mono'}`;
      row.appendChild(d);
      box.appendChild(row);
    }
    list.appendChild(box);
  }
}
buildList();
$('filter').oninput = (ev) => buildList(ev.target.value.trim());

$('loopSel').onclick = () => {
  if (loopVoice) {
    loopVoice.stop(0.3);
    loopVoice = null;
    $('loopSel').classList.remove('on');
    return;
  }
  if (!selected) return;
  loopVoice = audio.play(selected, { loop: true, follow: { position: source }, position: { ...source }, maxWait: Infinity });
  $('loopSel').classList.add('on');
};

// ------------------------------------------------------------------ controls
const bindRange = (id, fn) => {
  const el = $(id);
  el.dataset.sfx = 'none';
  el.oninput = () => fn(+el.value);
  fn(+el.value);
};
bindRange('scale', (v) => {
  opt.span = v;
  $('scaleV').textContent = `${v} m`;
});
bindRange('height', (v) => {
  opt.height = v;
  source.y = 1.5 + v;
  $('heightV').textContent = `${v} m`;
});
bindRange('yaw', (v) => (listener.yaw = v));
$('orbit').onchange = (e) => (opt.orbit = e.target.checked);
$('occl').onchange = (e) => (opt.occl = e.target.checked);
$('indoor').onchange = (e) => (opt.indoor = e.target.checked);
$('emitters').onchange = (e) => {
  opt.emitters = e.target.checked;
  world.audioEmitters = opt.emitters ? EMITTERS : null;
};

// ------------------------------------------------------------------ map
const cv = $('map');
const g = cv.getContext('2d');
const toScreen = (x, z) => {
  const k = cv.width / opt.span;
  return [cv.width / 2 + (x - listener.x) * k, cv.height / 2 + (z - listener.z) * k];
};
let drag = false;
const setSource = (ev) => {
  const r = cv.getBoundingClientRect();
  const k = cv.width / opt.span;
  source.x = listener.x + (ev.clientX - r.left - cv.width / 2) / k;
  source.z = listener.z + (ev.clientY - r.top - cv.height / 2) / k;
};
cv.onmousedown = (ev) => {
  drag = true;
  setSource(ev);
};
window.addEventListener('mouseup', () => (drag = false));
cv.onmousemove = (ev) => drag && setSource(ev);

const GROUP_COLORS = { gun: '#ff5a3c', gunfar: '#ff9a3c', impact: '#d0d0d0', foot: '#8bc34a', whizz: '#4fb3ff', expl: '#ffd23c', amb: '#7c6cff', casing: '#c8a050', mech: '#c0c0ff' };

function draw() {
  g.fillStyle = '#0d0f12';
  g.fillRect(0, 0, cv.width, cv.height);
  const k = cv.width / opt.span;
  const step = opt.span > 200 ? 50 : opt.span > 80 ? 20 : 10;
  g.strokeStyle = '#1f252c';
  g.fillStyle = '#4a545f';
  g.font = '10px monospace';
  for (let r = step; r < opt.span; r += step) {
    g.beginPath();
    g.arc(cv.width / 2, cv.height / 2, r * k, 0, Math.PI * 2);
    g.stroke();
    g.fillText(`${r} m`, cv.width / 2 + r * k + 2, cv.height / 2 - 2);
  }
  if (opt.occl) {
    const [ax, ay] = toScreen(wall.ax, wall.az);
    const [bx, by] = toScreen(wall.bx, wall.bz);
    g.strokeStyle = '#a0a0a0';
    g.lineWidth = 4;
    g.beginPath();
    g.moveTo(ax, ay);
    g.lineTo(bx, by);
    g.stroke();
    g.lineWidth = 1;
  }
  if (world.audioEmitters) {
    for (const em of world.audioEmitters) {
      const [x, y] = toScreen(em.position.x, em.position.z);
      g.fillStyle = '#7c6cff';
      g.fillRect(x - 4, y - 4, 8, 8);
      g.fillText(em.sound.replace('amb.', ''), x + 6, y + 3);
    }
  }
  for (const v of audio.voices.all) {
    if (!v.spatial || !v.pos) continue;
    const [x, y] = toScreen(v.pos.x, v.pos.z);
    g.fillStyle = GROUP_COLORS[v.group] || '#ffffff';
    g.globalAlpha = v.occluded ? 0.4 : 0.9;
    g.beginPath();
    g.arc(x, y, 3, 0, Math.PI * 2);
    g.fill();
  }
  g.globalAlpha = 1;
  // listener
  const [lx, ly] = toScreen(listener.x, listener.z);
  const yaw = (listener.yaw * Math.PI) / 180;
  g.save();
  g.translate(lx, ly);
  g.rotate(-yaw);
  g.fillStyle = '#4fb3ff';
  g.beginPath();
  g.moveTo(0, -10);
  g.lineTo(7, 8);
  g.lineTo(-7, 8);
  g.closePath();
  g.fill();
  g.restore();
  // source
  const [sx, sy] = toScreen(source.x, source.z);
  g.fillStyle = '#f0a830';
  g.beginPath();
  g.arc(sx, sy, 6, 0, Math.PI * 2);
  g.fill();
  const d = Math.hypot(source.x - listener.x, source.y - listener.y, source.z - listener.z);
  g.fillStyle = '#f0a830';
  g.fillText(`${d.toFixed(1)} m${audio.isOccluded(source, d) ? ' (ocluida)' : ''}`, sx + 9, sy + 4);
}

// ------------------------------------------------------------------ event simulation
const sim = $('sim');
const btn = (label, fn, toggle = false) => {
  const b = document.createElement('button');
  b.textContent = label;
  b.dataset.sfx = 'none';
  b.onclick = () => {
    if (!audio.ctx) $('unlock').click();
    const r = fn(b);
    if (toggle) b.classList.toggle('on', !!r);
  };
  sim.appendChild(b);
  return b;
};
const vsub = (a, b) => ({ x: a.x - b.x, y: a.y - b.y, z: a.z - b.z });
const norm = (v) => {
  const l = Math.hypot(v.x, v.y, v.z) || 1;
  return { x: v.x / l, y: v.y / l, z: v.z / l };
};
/** Aim from the source towards the listener, missing by `miss` metres sideways. */
function aimAt(miss = 1.5) {
  const t = { x: listener.x + (Math.random() - 0.5) * 2 * miss, y: listener.y + (Math.random() - 0.3) * miss, z: listener.z + (Math.random() - 0.5) * 2 * miss };
  return norm(vsub(t, source));
}
const botFire = (weaponId, miss = 2) =>
  bus.emit('weapon:fire', { shooter: bot, weaponId, origin: { ...source }, dir: aimAt(miss), isPlayer: false, ammo: 5 });
const playerFire = (weaponId) => {
  bus.emit('weapon:fire', { shooter: player, weaponId, origin: { ...listener }, dir: { x: 0, y: 0, z: -1 }, isPlayer: true, ammo: 5 });
};
const later = (t, fn) => setTimeout(fn, t * 1000);

for (const wid of Object.keys(WEAPONS)) btn(`bot ${wid}`, () => botFire(wid));
btn('ráfaga bot AR ×8', () => {
  for (let i = 0; i < 8; i++) later(i * 0.092, () => botFire('toro_ar', 2.5));
});
btn('bala rozando (sniper)', () => botFire('halcon_sr', 0.8));
for (const wid of Object.keys(WEAPONS)) btn(`jugador ${wid}`, () => playerFire(wid));
btn('ráfaga jugador AR ×12', () => {
  for (let i = 0; i < 12; i++) later(i * 0.092, () => playerFire('toro_ar'));
});
btn('ráfaga jugador SMG ×15', () => {
  for (let i = 0; i < 15; i++) later(i * 0.067, () => playerFire('chispa_smg'));
});
const reload = (weaponId, seq) => {
  for (const [t, stage, extra] of seq) later(t, () => bus.emit('weapon:reload', { shooter: player, weaponId, stage, isPlayer: true, ...(extra || {}) }));
};
btn('recarga AR', () => reload('toro_ar', [[0, 'start'], [0.35, 'magOut'], [1.25, 'magIn'], [1.85, 'bolt'], [2.2, 'end']]));
btn('recarga pistola', () => reload('bravo_pistol', [[0, 'start'], [0.25, 'magOut'], [0.95, 'magIn'], [1.35, 'bolt'], [1.6, 'end']]));
btn('recarga escopeta ×3', () => reload('trueno_sg', [[0, 'start'], [0.45, 'magIn', { shell: true }], [0.9, 'magIn', { shell: true }], [1.35, 'magIn', { shell: true }], [1.75, 'bolt'], [2.3, 'end']]));
btn('recarga francotirador', () => reload('halcon_sr', [[0, 'start'], [0.2, 'bolt', { sub: 'bolt' }], [0.8, 'magOut'], [1.7, 'magIn'], [2.3, 'bolt', { sub: 'boltClose' }], [2.7, 'end']]));
btn('ADS dentro/fuera', () => {
  bus.emit('weapon:ads', { shooter: player, in: true, isPlayer: true });
  later(0.8, () => bus.emit('weapon:ads', { shooter: player, in: false, isPlayer: true }));
});
btn('cambiar arma', () => {
  bus.emit('weapon:holster', { shooter: player, isPlayer: true });
  later(0.3, () => bus.emit('weapon:draw', { shooter: player, weaponId: 'bravo_pistol', isPlayer: true }));
});
btn('gatillo en seco', () => bus.emit('weapon:dryfire', { shooter: player, weaponId: 'toro_ar', isPlayer: true }));
btn('cuchillo', () => {
  bus.emit('weapon:melee', { shooter: player, stage: 'swing', isPlayer: true });
  later(0.12, () => bus.emit('weapon:melee', { shooter: player, stage: 'hit', isPlayer: true }));
});
const SURFACES = ['concrete', 'brick', 'plaster', 'tile', 'metal', 'wood', 'glass', 'dirt', 'grass', 'water', 'fabric', 'asphalt'];
for (const s of SURFACES) {
  btn(`impacto ${s}`, () => {
    const dir = norm(vsub(source, listener));
    bus.emit('impact', { point: { ...source }, normal: { x: -dir.x, y: -dir.y, z: -dir.z }, surface: s, weaponId: 'toro_ar', shooter: player, dir });
  });
}
btn('impacto rasante metal', () => bus.emit('impact', { point: { ...source }, normal: { x: 0, y: 1, z: 0 }, surface: 'metal', weaponId: 'toro_ar', shooter: player, dir: norm({ x: 1, y: -0.15, z: 0 }) }));
btn('granada', () => {
  bus.emit('grenade:pin', { shooter: player, isPlayer: true });
  later(0.5, () => bus.emit('grenade:throw', { position: { ...listener }, thrower: player, isPlayer: true }));
  [1.0, 1.35, 1.6].forEach((t, i) => later(t, () => bus.emit('grenade:bounce', { position: { ...source }, speed: 7 - i * 2.5, surface: 'concrete' })));
  later(3.0, () => bus.emit('explosion', { position: { ...source }, radius: 7.5, attacker: player, weaponId: 'frag' }));
});
btn('explosión frag', () => bus.emit('explosion', { position: { ...source }, radius: 7.5, attacker: bot, weaponId: 'frag' }));
btn('mortero enemigo', () => {
  bus.emit('killstreak:activated', { entity: bot, kind: 'mortar', team: 'B', isPlayer: false });
  later(1.5, () => bus.emit('killstreak:incoming', { position: { ...source }, kind: 'mortar', eta: 1.3, team: 'B', owner: bot }));
  later(2.8, () => bus.emit('explosion', { position: { ...source }, radius: 9, attacker: bot, weaponId: 'mortar' }));
});
btn('bombardeo ×6', () => {
  bus.emit('killstreak:activated', { entity: bot, kind: 'barrage', team: 'B', isPlayer: false });
  for (let i = 0; i < 6; i++) {
    const p = { x: source.x + (Math.random() - 0.5) * 30, y: source.y, z: source.z + (Math.random() - 0.5) * 30 };
    const t = 1.5 + i * 0.6 + Math.random() * 0.3;
    later(t, () => bus.emit('killstreak:incoming', { position: p, kind: 'barrage', eta: 1.3, team: 'B', owner: bot }));
    later(t + 1.3, () => bus.emit('explosion', { position: p, radius: 9, attacker: bot, weaponId: 'barrage' }));
  }
});
btn('racha ganada', () => bus.emit('killstreak:earned', { entity: player, kind: 'radar', isPlayer: true }));
btn('radar amigo 12 s', () => {
  bus.emit('killstreak:activated', { entity: player, kind: 'radar', team: 'A', isPlayer: true });
  later(12, () => bus.emit('killstreak:end', { kind: 'radar', team: 'A', entity: player }));
});
btn('hitmarker', () => bus.emit('hit', { attacker: player, target: bot, damage: 20, point: { ...source }, headshot: false }));
btn('headshot', () => bus.emit('hit', { attacker: player, target: bot, damage: 60, point: { ...source }, headshot: true }));
btn('baja', () => bus.emit('kill', { killer: player, victim: bot, headshot: false }));
btn('baja headshot', () => bus.emit('kill', { killer: player, victim: bot, headshot: true }));
btn('daño desde la fuente', () => {
  player.health = Math.max(1, player.health - 25);
  bus.emit('player:damaged', { amount: 25, fromPosition: { ...source }, attacker: bot });
});
btn('vida baja', (b) => {
  player.health = player.health < 50 ? 100 : 15;
  return player.health < 50;
}, true);
btn('muerte', () => {
  player.alive = false;
  bus.emit('player:death', { player, killer: bot });
});
btn('reaparecer', () => {
  player.alive = true;
  player.health = 100;
  bus.emit('player:spawn', { player });
});
let paused = false;
btn('pausa', () => {
  paused = !paused;
  bus.emit('ui:pause', { paused });
  return paused;
}, true);
let menu = false;
btn('menú (música)', () => {
  menu = !menu;
  bus.emit('ui:menu', { open: menu });
  return menu;
}, true);
btn('inicio partida', () => bus.emit('match:start', { mode: 'tdm' }));
btn('victoria', () => bus.emit('match:end', { playerWon: true }));
btn('derrota', () => bus.emit('match:end', { playerWon: false }));
btn('cuenta atrás', () => {
  for (let i = 10; i >= 0; i--) later(10 - i, () => bus.emit('match:tick', { timeLeft: i }));
});
let amb = false;
btn('ambiente de juego', () => {
  amb = !amb;
  audio.ambience.setMode(amb ? 'game' : 'off');
  return amb;
}, true);
let walker = null;
let surfIdx = 0;
const FOOT = ['concrete', 'asphalt', 'tile', 'metal', 'wood', 'dirt', 'grass', 'glass', 'water'];
const walkBtn = btn('bot camina (círculo)', () => {
  if (walker) {
    clearInterval(walker);
    walker = null;
    return false;
  }
  let ang = Math.atan2(source.z - listener.z, source.x - listener.x);
  const r = Math.max(2, Math.hypot(source.x - listener.x, source.z - listener.z));
  walker = setInterval(() => {
    ang += 0.45 / r * 1.6;
    source.x = listener.x + Math.cos(ang) * r;
    source.z = listener.z + Math.sin(ang) * r;
    bus.emit('footstep', { entity: bot, position: { ...source, y: listener.y - 1.6 + opt.height }, surface: FOOT[surfIdx], speed: 3.5, isPlayer: false });
  }, 450);
  return true;
}, true);
btn('superficie →', (b) => {
  surfIdx = (surfIdx + 1) % FOOT.length;
  b.textContent = `superficie: ${FOOT[surfIdx]}`;
});
btn('pasos jugador', () => {
  for (let i = 0; i < 6; i++) later(i * 0.42, () => bus.emit('footstep', { entity: player, position: { ...listener }, surface: FOOT[surfIdx], speed: 4, isPlayer: true }));
});
btn('salto + caída', () => {
  bus.emit('player:jump', { player });
  later(0.6, () => bus.emit('land', { entity: player, position: { ...listener }, impactSpeed: 6, isPlayer: true }));
});
btn('escalar bordillo 0,8 m', () => {
  bus.emit('player:mantle', { player, height: 0.8, position: { ...listener } });
  later(0.35, () => bus.emit('land', { entity: player, position: { ...listener }, impactSpeed: 2.6, isPlayer: true }));
});
btn('escalar muro 1,5 m', () => {
  bus.emit('player:mantle', { player, height: 1.5, position: { ...listener } });
  later(0.5, () => bus.emit('land', { entity: player, position: { ...listener }, impactSpeed: 3, isPlayer: true }));
});
btn('pasa un coche', () => audio.ambience._oneShot());
walkBtn.title = 'pasos de un bot girando alrededor del oyente al radio actual de la fuente';

// ------------------------------------------------------------------ loop
let last = performance.now();
let statT = 0;
function frame(t) {
  const dt = Math.min(0.1, (t - last) / 1000);
  last = t;
  if (opt.orbit) {
    const r = Math.hypot(source.x - listener.x, source.z - listener.z) || 10;
    const a = Math.atan2(source.z - listener.z, source.x - listener.x) + dt * (6 / r);
    source.x = listener.x + Math.cos(a) * r;
    source.z = listener.z + Math.sin(a) * r;
  }
  updateCamera();
  audio.update(dt);
  draw();
  if ((statT -= dt) <= 0) {
    statT = 0.25;
    const s = audio.stats();
    $('status').textContent = `${s.state} · voces ${s.voices} · ${s.files} archivos (${s.decodedMB} MB PCM) · banco ${(AUDIO_TOTAL_BYTES / 1048576).toFixed(1)} MB`;
    $('stats').textContent = JSON.stringify(s, null, 1);
  }
  requestAnimationFrame(frame);
}
updateCamera();
requestAnimationFrame(frame);
