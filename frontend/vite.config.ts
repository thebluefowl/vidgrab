import { fileURLToPath, URL } from 'node:url'
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

// The build output is what Python ships: vidgrab/web/ is served by the stdlib
// HTTP server and bundled into the .app by PyInstaller. It is a build artifact,
// so it is gitignored — `mise run ui:build` regenerates it.
export default defineConfig({
  plugins: [vue()],
  // Relative asset URLs, so the page does not care what path it is served from.
  base: './',
  build: {
    outDir: fileURLToPath(new URL('../vidgrab/web', import.meta.url)),
    emptyOutDir: true,
    // One small app; splitting it costs a request and buys nothing.
    chunkSizeWarningLimit: 1500,
  },
  server: {
    port: 5273,
    strictPort: true,
    // `npm run dev` talks to a vidgrab already running on its usual port, so the
    // UI can be developed with hot reload against the real engine.
    proxy: {
      '/api': {
        target: process.env.VIDGRAB_API || 'http://127.0.0.1:8719',
        changeOrigin: true,
      },
    },
  },
})
