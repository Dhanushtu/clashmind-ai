import tailwindcss from '@tailwindcss/vite';
import react from '@vitejs/plugin-react';
import { defineConfig, loadEnv } from 'vite';

export default defineConfig(({ mode }) => {
  const rootEnv = loadEnv(mode, '..', '');
  const localEnv = loadEnv(mode, '.', '');
  const env = { ...rootEnv, ...localEnv };
  const backendTarget = env.VITE_BACKEND_URL || 'http://127.0.0.1:8001';
  const externalPort = Number(env.PORT);
  const hasExternalPort = Number.isInteger(externalPort) && externalPort > 0;

  return {
    plugins: [react(), tailwindcss()],
    build: {
      sourcemap: false,
      minify: 'esbuild',
      cssMinify: true,
      rollupOptions: {
        output: {
          manualChunks: {
            charts: ['recharts'],
            icons: ['lucide-react'],
          },
        },
      },
    },
    server: {
      host: '127.0.0.1',
      port: hasExternalPort ? externalPort : 3000,
      strictPort: !hasExternalPort,
      proxy: {
        '/api': {
          target: backendTarget,
          changeOrigin: true,
          ws: true,
        },
        '/docs': {
          target: backendTarget,
          changeOrigin: true,
        },
        '/openapi.json': {
          target: backendTarget,
          changeOrigin: true,
        },
      },
    },
  };
});
