// Gameplay sanity check for calle_del_sol (run in the page with the map loaded):
//   node tools/test/shot.mjs --url "http://127.0.0.1:5174/?dev=1&nobots=1" --ready --wait 2000 \
//     --out /tmp/walk.png --eval "$(cat tools/world/test/walkcheck.js)"
// 1) every spawn: player capsule (r 0.34, h 1.78) fits and there is ground within 0.35 m below
// 2) walks a character (4.6 m/s, gravity, CollisionWorld.moveCharacter) along the 3 lanes, the connectors and
//    both rooftop stairs; "stuck" lists positions where it made no progress for 1 s (snag points).
//    Expected: spawnsBad [], every stuck [], sniperStair / patioStair ending at y 7.35 (rooftops).
(() => {
  const E = window.__BDB_ENGINE, W = window.__BDB_WORLD, C = E.collision;
  const V3 = W.root.position.constructor;
  const out = {};
  // 1) spawns: capsule fits + ground right below
  const bad = [];
  for (const team of ['A', 'B', 'FFA']) {
    for (const s of W.spawnPoints[team]) {
      const p = s.position;
      const fits = C.capsuleFits(p, 0.34, 1.78);
      const gy = C.groundHeight(p.x, p.z, p.y + 1.0, 3);
      if (!fits || gy == null || Math.abs(gy - p.y) > 0.35) bad.push([team, +p.x.toFixed(1), +p.y.toFixed(2), +p.z.toFixed(1), fits, gy == null ? null : +gy.toFixed(2)]);
    }
  }
  out.spawnsBad = bad;
  // 2) walk routes (feet position, 4.6 m/s, gravity, stick to ground)
  const routes = {
    west: [[-20, 0, 60], [-30, 0, 52], [-39.5, 0, 44], [-42.3, 0, 20], [-42.3, 0, 8], [-40, 0, 0], [-40.5, 0, -30], [-40.5, 0, -45], [-25, 0, -50]],
    centre: [[6.4, 0, 46], [4.5, 0, 36], [4.5, 0, 32], [6.4, 0, 20], [6.4, 0, 13], [1, 0, 8], [-5, 0, 6.5], [-9.8, 0, 4], [-9.8, 0, -4], [-8.5, 0, -9.5], [-7, 0, -16], [-4.5, 0, -25], [-4.5, 0, -36], [-7, 0, -44], [-10, 0, -50]],
    // (routes thread between the kit vehicles: parked rows at x 32 / 38, burned car mid-road, double-parked van)
    avenue: [[35, 0, 44], [36.3, 0, 30], [36.3, 0, 10], [34.5, 0, 1], [32.4, 0, -4.5], [34, 0, -12], [34, 0, -20], [34.2, 0, -31], [34.5, 0, -40], [33, 0, -46.5], [25, 0, -46.5]],
    alley: [[-38.5, 0, 27.75], [1, 0, 27.75], [7, 0, 27.75]],
    patio: [[-40, 0, -27.5], [-24.5, 0, -27.5], [-8, 0, -27.5]],
    arch: [[8, 0, -7.8], [13, 0, -8.2], [15, 0, -10.5], [32, 0, -10.5]],
    sniperStair: [[12.5, 0, 10.1], [15.5, 0, 10.1], [15.8, 0, 13.8], [23.6, 0, 13.8], [24.6, 0, 12.1], [17.2, 0, 12.1], [17.0, 0, 9.0], [21, 0, 8]],
    patioStair: [[-24, 0, -27], [-18.5, 0, -24.2], [-18.7, 0, -22.7], [-23.6, 0, -22.7], [-24.6, 0, -22.7], [-30.2, 0, -22.7], [-30.4, 0, -20.0], [-24, 0, -18.5]],
  };
  const walk = (route) => {
    const p = new V3(route[0][0], route[0][1] + 1, route[0][2]);
    const gy = C.groundHeight(p.x, p.z, p.y + 2, 5); if (gy != null) p.y = gy;
    const v = new V3(); let onG = true; const stuck = []; let time = 0;
    for (let k = 1; k < route.length; k++) {
      const T = route[k]; let best = 1e9, last = 0, t = 0;
      while (t < 40) {
        const dx = T[0] - p.x, dz = T[2] - p.z, d = Math.hypot(dx, dz);
        if (d < 0.4) break;
        v.x = dx / d * 4.6; v.z = dz / d * 4.6; v.y = onG ? -1 : v.y - 9.8 / 60;
        const r = C.moveCharacter(p, v, 1 / 60, { wasOnGround: onG }); onG = r.onGround;
        t += 1 / 60;
        if (d < best - 0.05) { best = d; last = t; }
        if (t - last > 1.0) { stuck.push([k, +p.x.toFixed(2), +p.y.toFixed(2), +p.z.toFixed(2)]); break; }
      }
      time += t;
    }
    return { t: +time.toFixed(1), end: [p.x, p.y, p.z].map((n) => +n.toFixed(2)), stuck };
  };
  for (const [k, r] of Object.entries(routes)) out[k] = walk(r);
  return JSON.stringify(out);
})()
