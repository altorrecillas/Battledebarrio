import { readFileSync } from 'node:fs';
import { defineConfig } from 'vite';

// Versión del juego: se cambia solo en package.json («0.39.0» se enseña como «0.39»). index.html la pone en la esquina.
process.env.VITE_VERSION = JSON.parse(readFileSync(new URL('./package.json', import.meta.url), 'utf8')).version.replace(/\.0$/, '');

// Varios agentes ejecutan su propio servidor de desarrollo a la vez (puertos distintos):
// cada uno usa su propia caché de dependencias para no pisarse.
const portArg = (() => {
  const i = process.argv.indexOf('--port');
  return i !== -1 ? process.argv[i + 1] : 'default';
})();

export default defineConfig({
  cacheDir: `node_modules/.vite-cache-${portArg}`,
  server: {
    host: '127.0.0.1',
    fs: { strict: false },
    watch: { ignored: ['**/tools/**/_cache/**', '**/docs/renders/**', '**/.venv/**', '**/node_modules/**'] },
  },
  build: {
    target: 'es2022',
    chunkSizeWarningLimit: 4000,
  },
});
