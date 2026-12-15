import { defineConfig } from 'vite';
import tailwindcss from '@tailwindcss/vite';

export default defineConfig({
  base: '/static/frontend/',
  plugins: [tailwindcss()],
  server: { host: '0.0.0.0', allowedHosts: true, proxy: { '/api': 'http://127.0.0.1:8000', '/login': 'http://127.0.0.1:8000' } },
  build: { outDir: '../app/static/frontend', emptyOutDir: true },
});
