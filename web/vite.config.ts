import { svelte } from '@sveltejs/vite-plugin-svelte';
import { defineConfig } from 'vitest/config';

export default defineConfig({
  plugins: [svelte()],
  // Relative asset paths, so one build works at a domain root (the local
  // server) and under a subpath (GitHub Pages).
  base: './',
  // deck.gl alone is larger than the default 500 kB limit.
  build: { chunkSizeWarningLimit: 2000 },
  server: {
    fs: { allow: ['..'] }, // the county file lives in ../data
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
});
