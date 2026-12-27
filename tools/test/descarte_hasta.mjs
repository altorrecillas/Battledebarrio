// Descarte por distancia (campo `hasta` en los extras de una malla): se apaga lejos, vuelve de cerca y el visor cuenta. No necesita navegador.
//   node tools/test/descarte_hasta.mjs
globalThis.self ??= globalThis;
const THREE = await import('three/webgpu'), { Descarte, CAPA_TAPADO } = await import('../../src/world/Descarte.js');
const cam = new THREE.PerspectiveCamera(80, 16 / 9, 0.1, 500), d = new Descarte({ camera: cam });
const malla = (name, z, hasta) => { const m = new THREE.Mesh(new THREE.BoxGeometry(2, 2, 2), null); m.name = name; m.position.z = z; if (hasta) m.userData.hasta = hasta; m.updateMatrixWorld(); return m; };
const M = [malla('flat_tripas', -50, 45), malla('flat_fachada', -50), malla('mp_x', -50, 60)];
d.ponNivel(M);
let mal = 0;
const mira = (que, z, fov, espera) => {
  cam.position.z = z; cam.fov = fov; cam.updateProjectionMatrix(); cam.updateMatrixWorld(); d.antesDe(cam);
  const v = M.map((m) => (m.layers.mask === 1 ? 1 : 0)).join(''), ok = v === espera; if (!ok) mal++;
  console.log(`${ok ? 'ok   ' : 'FALLA'} ${que}: ${v}${ok ? '' : ` (se esperaba ${espera})`}`);
};
mira('a 49 m, sin visor', 0, 80, '011');
mira('a 39 m, sin visor', -10, 80, '111');
mira('a 79 m, sin visor', 30, 80, '010');
mira('a 79 m con visor de 3 aumentos', 30, (2 * Math.atan(Math.tan((40 * Math.PI) / 180) / 3) * 180) / Math.PI, '111');
mira('mirando a otro lado no se dibuja nada', -90, 80, '000');
d.ponNivel([M[1]]); console.log(d.hasta === null ? 'ok    sin ninguna, no se calcula' : 'FALLA hasta debería ser null'); if (d.hasta !== null) mal++;
process.exit(mal ? 1 : 0);
