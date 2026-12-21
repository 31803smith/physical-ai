import { defineConfig } from 'vite';
import mirror, { environmentImports } from './vite.config';

// Embedded pages can have any URL. Mount the same art under /mirror/.
export default defineConfig({
  base: './',
  publicDir: false,
  resolve: mirror.resolve,
  plugins: [environmentImports, {
    name: 'embedded-asset-root', enforce: 'pre',
    transform(code, id) {
      if (!id.includes('/apps/mirror/src/') || !id.endsWith('.ts')) return;
      return code.replace(/(['"`])rooms\//g, '$1/mirror/rooms/')
        .replace(/'\/(lamp\.glb|room\.glb|person\.glb|daylight\.hdr)'/g, "'/mirror/$1'")
        .replace("'morning.jpg'", "'/mirror/rooms/home-office-morning.jpg'");
    },
  }],
  build: {
    outDir: 'viewer',
    target: 'es2022',
    lib: { entry: 'src/viewer/index.ts', formats: ['es'], fileName: () => 'index.js', cssFileName: 'viewer' },
    rollupOptions: { external: [/^react($|\/)/, /^three($|\/)/, /^meshoptimizer\//, 'mp4-muxer'] },
  },
});
