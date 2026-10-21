import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Isolated loopback verification only; normal development config is unchanged.
export default defineConfig({
  plugins: [react()],
  server: { host: '127.0.0.1', port: 18075, strictPort: true,
    proxy: { '/api': { target: 'http://127.0.0.1:18074', changeOrigin: true } } },
});
