import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Requests to /api and /media go to the Python backend (uvicorn on port 8000)
const backend = 'http://127.0.0.1:8000';

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': backend,
      '/media': backend,
    },
  },
});
