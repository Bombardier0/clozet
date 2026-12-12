import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The API runs on another port (or another container); proxy it so the app
// can use relative URLs like /api/garments and /media/... everywhere.
const apiTarget = process.env.VITE_API_TARGET ?? 'http://localhost:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    port: 5173,
    proxy: {
      '/api': apiTarget,
      '/media': apiTarget,
    },
  },
})
