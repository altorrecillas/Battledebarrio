// Calcula la malla de navegación fuera del hilo principal (NavSystem.js la pide cuando el mapa no la trae hecha o no le corresponde).
import { construye, exporta } from './construye.js';

self.onmessage = async ({ data }) => {
  try {
    const { navMesh } = await construye(data);
    const bytes = exporta(navMesh);
    self.postMessage({ bytes }, [bytes.buffer]);
  } catch (e) {
    self.postMessage({ error: e?.message || String(e) });
  }
};
