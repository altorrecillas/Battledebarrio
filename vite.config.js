import { defineConfig } from 'vite';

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
