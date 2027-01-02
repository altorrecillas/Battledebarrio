// costa_rocas.mjs <entrada.bin> <salida.bin>: simplifica las mallas densas de costa_rocas.py sin mover vértices (meshoptimizer).
// Entrada: int32 cuántas; por malla int32 [vértices, triángulos, tris pedidos, 1 = con normal y UV], float32 error en metros, P (3), [N (3), UV (2)], int32 índices.
// Salida: por malla int32 [triángulos] e índices sobre los mismos vértices.
import fs from 'node:fs';
import { MeshoptSimplifier as S } from 'meshoptimizer';
await S.ready;
const [ent, sal] = process.argv.slice(2);
const b = fs.readFileSync(ent); let o = 0;
const ent32 = () => { const v = b.readInt32LE(o); o += 4; return v; };
const f32 = (n) => { const v = new Float32Array(b.buffer.slice(b.byteOffset + o, b.byteOffset + o + n * 4)); o += n * 4; return v; };
const fuera = [];
for (let k = ent32(); k > 0; k--) {
  const [n, t, quiere, atrib] = [ent32(), ent32(), ent32(), ent32()], error = f32(1)[0], P = f32(n * 3), A = atrib ? f32(n * 5) : null, I = new Uint32Array(f32(t * 3).buffer);
  const [T] = A ? S.simplifyWithAttributes(I, P, 3, A, 5, [.10, .10, .10, .06, .06], null, quiere * 3, error, ['ErrorAbsolute', 'Prune']) : S.simplify(I, P, 3, quiere * 3, error, ['ErrorAbsolute', 'Prune']);
  fuera.push(Buffer.from(Int32Array.of(T.length / 3).buffer), Buffer.from(T.buffer, T.byteOffset, T.byteLength));
}
fs.writeFileSync(sal, Buffer.concat(fuera));
