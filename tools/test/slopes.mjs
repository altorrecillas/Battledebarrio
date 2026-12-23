// Física del personaje en cuestas y escaleras, sin navegador:  node tools/test/slopes.mjs
//
// Para cada pendiente: deriva estando quieto (m/s; debe ser ~0), velocidad real cuesta arriba y cuesta abajo,
// vibración vertical (mm entre fotogramas respecto a un movimiento uniforme) y pies en el suelo. Además, escaleras
// de 10 a 50 cm a varias frecuencias de imagen, bordillos, taludes y techos bajos.
globalThis.self ??= globalThis;
console.info = () => {};
const { CollisionWorld } = await import('../../src/physics/CollisionWorld.js');
const THREE = await import('three/webgpu');

const DT = 1 / 60;
const SPEED = 4.6;
let fail = 0;
const check = (ok, s) => { if (!ok) fail++; return `${s}${ok ? '' : '  <-- FALLA'}`; };

function world(build) {
  const c = new CollisionWorld();
  build(c);
  c.finalize();
  return c;
}
const slope = (grade) => world((c) => {
  // plano que sube hacia +x con esa pendiente (h/v), 200 m
  const L = 100, W = 20, y = L * grade;
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-L, -y, W, L, y, W, L, y, -W, -L, -y, W, L, y, -W, -L, -y, -W]), 3));
  c.addGeometry(g, { surface: 'concrete', solid: true, shootable: true });
});
/** Simula `t` s con velocidad horizontal constante vx y la gravedad del jugador. */
function run(c, vx, t, start = new THREE.Vector3(0, 0.02, 0)) {
  const ys = [];
  const p = start.clone();
  const v = new THREE.Vector3();
  let ground = false, grounded = 0, n = 0, x0 = p.x, z0 = p.z;
  const steps = Math.round(t / DT);
  for (let i = 0; i < steps; i++) {
    v.x = vx; v.z = 0;
    if (ground && v.y <= 0) v.y = -2; else v.y -= 24 * DT;
    const r = c.moveCharacter(p, v, DT, { wasOnGround: ground });
    ground = r.onGround;
    if (i === 20) { x0 = p.x; z0 = p.z; }
    if (i > 20) { n++; grounded += ground ? 1 : 0; ys.push(p.y); }
  }
  const T = (steps - 21) * DT;
  let vib = 0;
  for (let i = 2; i < ys.length; i++) vib = Math.max(vib, Math.abs(ys[i] - 2 * ys[i - 1] + ys[i - 2]) * 1000);
  return { vx: (p.x - x0) / T, vz: (p.z - z0) / T, y: p.y, x: p.x, ground: grounded / n, vib };
}
console.log('pendiente  quieto(m/s)  subiendo(m/s)  bajando(m/s)  corriendo abajo: vibración(mm)  suelo quieto/sube/baja');
for (const grade of [0, 0.1, 0.2, 0.3, 0.4, 0.49, 0.6]) {
  const c = slope(grade);
  const idle = run(c, 0, 3), up = run(c, SPEED, 3), down = run(c, -SPEED, 3), fast = run(c, -6.8, 3);
  const drift = Math.hypot(idle.vx, idle.vz);
  const ok = drift < 0.02 && up.vx > SPEED * 0.6 && -down.vx > SPEED * 0.6 && idle.ground > 0.99 && up.ground > 0.99 && down.ground > 0.99 && fast.vib < 2 && up.vib < 2 && idle.vib < 0.5;
  console.log(check(ok, `${(grade * 100).toFixed(0).padStart(6)} %  ${drift.toFixed(3).padStart(9)}  ${up.vx.toFixed(2).padStart(12)}  ${down.vx.toFixed(2).padStart(12)}  ${`${fast.vib.toFixed(1)} (sube ${up.vib.toFixed(1)}, quieto ${idle.vib.toFixed(1)})`.padStart(30)}      ${idle.ground.toFixed(2)} / ${up.ground.toFixed(2)} / ${down.ground.toFixed(2)}`));
}
const box = (c, x0, x1, y0, y1) => {
  const g = new THREE.BoxGeometry(x1 - x0, y1 - y0, 6);
  g.translate((x0 + x1) / 2, (y0 + y1) / 2, 0);
  c.addGeometry(g, { surface: 'concrete', solid: true, shootable: true });
};
{
  const c = world((c) => {
    box(c, -10, 2, -1, 0);
    for (let i = 0; i < 14; i++) box(c, 2 + i * 0.3, 2 + (i + 1) * 0.3 + (i === 13 ? 10 : 0), -1, 0.17 * (i + 1));
  });
  const up = run(c, SPEED, 3);
  console.log(check(Math.abs(up.y - 2.38) < 0.05, `escalera de 14 × 17 cm: sube a ${up.y.toFixed(2)} m, velocidad media ${up.vx.toFixed(2)} m/s, suelo ${up.ground.toFixed(2)}`));
  const down = run(c, -SPEED, 3, new THREE.Vector3(9, 2.4, 0));
  console.log(check(Math.abs(down.y) < 0.05, `escalera: baja a ${down.y.toFixed(2)} m, velocidad media ${down.vx.toFixed(2)} m/s, suelo ${down.ground.toFixed(2)}`));
}
for (const [h, sube] of [[0.12, true], [0.3, true], [0.6, false]]) {
  const c = world((c) => { box(c, -10, 2, -1, 0); box(c, 2, 20, -1, h); });
  const r = run(c, SPEED, 2);
  console.log(check((r.y > h - 0.05) === sube, `bordillo de ${(h * 100).toFixed(0)} cm: ${r.y > h - 0.05 ? 'lo sube' : 'lo para'}`));
}
// Escaleras de todo tipo, a 30, 60 y 144 fps: subir de frente y en diagonal, y bajar corriendo, a velocidad constante.
// Se admite perder un 14 % en los cantos (un 22 % en diagonal a 30 fps, donde cada paso es de 15 a 23 cm).
console.log('\nescalón/huella    andando 2,4 · trote 4,6 · carrera 6,8 · diagonal 4,6 · bajar 6,8  (30 | 60 | 144 fps)');
for (const [rise, tread] of [[0.1, 0.3], [0.15, 0.3], [0.17, 0.28], [0.19, 0.29], [0.2, 0.45], [0.22, 0.3], [0.25, 0.3], [0.3, 0.3], [0.35, 0.35], [0.42, 0.5], [0.5, 0.6]]) {
  const N = 14, L = N * tread, H = N * rise, cells = [];
  const c = world((w) => {
    const wide = (x0, x1, y0, y1) => { const g = new THREE.BoxGeometry(x1 - x0, y1 - y0, 40); g.translate((x0 + x1) / 2, (y0 + y1) / 2, 0); w.addGeometry(g, { surface: 'concrete', solid: true, shootable: true }); };
    wide(-30, 2, -1, 0);
    for (let i = 0; i < N; i++) wide(2 + i * tread, 2 + (i + 1) * tread + (i === N - 1 ? 40 : 0), -1, rise * (i + 1));
  });
  let bad = false;
  for (const fps of [30, 60, 144]) {
    const row = [];
    for (const [v0, dir, diag] of [[2.4, 1, 0], [4.6, 1, 0], [6.8, 1, 0], [4.6, 1, 0.7], [6.8, -1, 0]]) {
      const p = new THREE.Vector3(dir > 0 ? 1 : 3 + L, dir > 0 ? 0.01 : H + 0.01, diag ? -8 : 0), v = new THREE.Vector3();
      const cx = Math.cos(diag), sz = Math.sin(diag);
      let g = true, t0 = null, vel = 0;
      for (let t = 0; t < 12; t += 1 / fps) {
        v.x = v0 * dir * cx; v.z = v0 * sz;
        if (g && v.y <= 0) v.y = -2; else v.y -= 24 / fps;
        g = c.moveCharacter(p, v, 1 / fps, { wasOnGround: g }).onGround;
        const s = dir > 0 ? p.x - 2 : 2 + L - p.x;
        if (s > 0 && t0 === null) t0 = t;
        if (Math.abs(p.z) > 19) break; // se acaba la escalera a lo ancho
        if (s > L) { vel = L / (t - t0) / cx; break; }
      }
      const up = dir > 0, climbs = rise <= 0.42;
      if (up ? (climbs ? vel < v0 * (diag && fps < 60 ? 0.78 : 0.86) || vel > v0 * 1.08 : vel > 0) : vel < v0 * 0.9 || vel > v0 * 1.08) bad = true;
      row.push(vel ? vel.toFixed(1) : 'para');
    }
    cells.push(row.join(' '));
  }
  console.log(check(!bad, `${`${(rise * 100).toFixed(0)}/${(tread * 100).toFixed(0)} cm`.padEnd(12)} ${cells.join('  |  ')}`));
}
// Un talud de hasta 55° se trepa despacio; de 60° en adelante, no
for (const deg of [60, 75]) {
  const k = Math.tan(deg * Math.PI / 180);
  const c = world((w) => {
    box(w, -10, 2, -1, 0);
    const g = new THREE.BufferGeometry(); // talud de 4 m de alto
    g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([2, 0, 3, 2 + 4 / k, 4, 3, 2 + 4 / k, 4, -3, 2, 0, 3, 2 + 4 / k, 4, -3, 2, 0, -3]), 3));
    w.addGeometry(g, { surface: 'concrete', solid: true, shootable: true });
  });
  const r = run(c, SPEED, 3);
  console.log(check(r.y < 0.6, `talud de ${deg}°: se queda a ${r.y.toFixed(2)} m`));
}
{ // escalera entre paredes, empujando contra una de ellas; y umbral de 25 cm bajo un dintel a 2,05 m
  for (const fps of [30, 60, 144]) {
    const c = world((w) => {
      box(w, -10, 2, -1, 0);
      for (let i = 0; i < 14; i++) box(w, 2 + i * 0.3, 2 + (i + 1) * 0.3 + (i === 13 ? 40 : 0), -1, 0.2 * (i + 1));
      for (const z of [-3.5, 3.5]) { const g = new THREE.BoxGeometry(60, 12, 1); g.translate(20, 5, z); w.addGeometry(g, { surface: 'concrete', solid: true, shootable: true }); }
    });
    const p = new THREE.Vector3(1, 0.01, 2.4), v = new THREE.Vector3();
    let g = true, t = 0;
    for (; t < 8 && p.x < 6.2; t += 1 / fps) {
      v.x = 4.6 * Math.cos(0.7); v.z = 4.6 * Math.sin(0.7);
      if (g && v.y <= 0) v.y = -2; else v.y -= 24 / fps;
      g = c.moveCharacter(p, v, 1 / fps, { wasOnGround: g }).onGround;
    }
    console.log(check(t < 2.2, `escalera de 20 cm pegado a la pared, ${fps} fps: ${t < 8 ? `sube en ${t.toFixed(2)} s` : 'se atasca'}`));
  }
  const c = world((w) => { box(w, -10, 2, -1, 0); box(w, 2, 20, -1, 0.25); box(w, 2, 2.3, 0.25 + 2.05, 4); });
  const r = run(c, SPEED, 2);
  console.log(check(r.x > 4, `umbral de 25 cm bajo un dintel de 2,05 m: ${r.x > 4 ? 'pasa' : 'no pasa'}`));
}
{ // techo bajo encima de un escalón: no debe colarse
  const c = world((w) => { box(w, -10, 2, -1, 0); box(w, 2, 20, -1, 0.3); box(w, 2, 20, 1.9, 3); });
  const r = run(c, SPEED, 2);
  console.log(check(r.x < 2, `escalón de 30 cm con techo a 1,60 m: ${r.x < 2 ? 'no pasa' : 'se cuela'}`));
}
console.log(fail ? `${fail} FALLOS` : 'TODO BIEN');
process.exit(fail ? 1 : 0);
