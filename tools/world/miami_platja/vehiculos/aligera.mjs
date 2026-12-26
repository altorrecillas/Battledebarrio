// aligera.mjs <entrada.json> <salida.json>: quita triángulos al nivel de lejos de los furgones sin mover un solo vértice (meshoptimizer).
// Entrada: [{P, N, UV, T, tris, error}] con error en metros. Salida: [{T, error}] con los índices que quedan sobre los mismos vértices.
import fs from 'node:fs';
import { MeshoptSimplifier as S } from 'meshoptimizer';
await S.ready;
const [ent, sal] = process.argv.slice(2);
const out = JSON.parse(fs.readFileSync(ent, 'utf8')).map((m) => {
  const P = new Float32Array(m.P.flat()), n = P.length / 3, A = new Float32Array(n * 5);
  for (let i = 0; i < n; i++) A.set([...m.N[i], ...m.UV[i]], i * 5);
  const [T, e] = S.simplifyWithAttributes(new Uint32Array(m.T.flat()), P, 3, A, 5, [.12, .12, .12, .25, .25], null, m.tris * 3, m.error, ['ErrorAbsolute', 'Prune', 'Permissive']);
  return { T: Array.from(T), error: e };
});
fs.writeFileSync(sal, JSON.stringify(out));
