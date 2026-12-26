// Fila para crear los sombreadores de WebGPU de uno en uno.
//
// Al cargar un mapa three pide de golpe más de cien `createRenderPipelineAsync`. El navegador los compila en paralelo y en
// equipos con controlador de NVIDIA (visto en Linux, 580.178) eso tira a menudo el proceso de la gráfica: «device lost» en
// plena carga y reinicio en modo ligero. OJO: la fila NO lo resuelve. Medido el 25-12-2026: a la vez fallan 2 de 8 cargas; en
// fila, 0 de 8 en una tanda y 2 de 6 en otra (una compilando y otra capturando las sondas). Cuesta 2 o 3 segundos de carga.
// `?cola=N` cambia cuántos van a la vez; `?cola=0` quita la fila (para comparar).

/** El descriptor de three se reutiliza en cuanto vuelve la llamada: para guardarlo en la fila hay que copiarlo. */
function copia(v) {
  if (Array.isArray(v)) return v.map(copia);
  if (!v || typeof v !== 'object' || ArrayBuffer.isView(v) || /^GPU/.test(v[Symbol.toStringTag] || '')) return v;
  const q = {};
  for (const k in v) if (v[k] !== undefined) q[k] = copia(v[k]);
  return q;
}

/** @param {GPUDevice} device @param {number} aLaVez */
export function ponCola(device, aLaVez = 1) {
  const crea = device?.createRenderPipelineAsync;
  if (!crea || !(aLaVez > 0)) return;
  const espera = [];
  let vivos = 0;
  const sigue = () => {
    while (vivos < aLaVez && espera.length) {
      vivos++;
      espera.shift()();
    }
  };
  device.createRenderPipelineAsync = (descriptor) => {
    const d = copia(descriptor);
    return new Promise((ok, mal) => {
      espera.push(() => crea.call(device, d).then(ok, mal).finally(() => { vivos--; sigue(); }));
      sigue();
    });
  };
}
