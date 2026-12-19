import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import { viteSingleFile } from 'vite-plugin-singlefile';

// The build is one ASCII html file, so TouchDesigner can serve it from a Text DAT.
// For hot reload: npm run dev, then open http://127.0.0.1:5187/?port=<Port>#<token>
export default defineConfig({
  plugins: [
    react(),
    // Keep the embedded DAT and its page checksum identical across Git line-ending settings.
    { name: 'studio-lf', transformIndexHtml: { order: 'pre', handler: html => html.replace(/\r\n/g, '\n') } },
    viteSingleFile(),
  ],
  esbuild: { charset: 'ascii' },
  server: { host: '127.0.0.1', port: 5187, strictPort: true },
});
