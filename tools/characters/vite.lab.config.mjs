// Servidor de pruebas del agente de personajes/IA (puerto 5175): misma configuración que vite.config.js
// pero sin HMR, para que las ediciones de otros agentes no recarguen las páginas durante las pruebas
// automáticas (los módulos se siguen invalidando: cada carga nueva sirve el código actual).
import base from '../../vite.config.js';

export default {
  ...base,
  server: { ...(base.server || {}), hmr: false },
};
