import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// The API runs on another port (or another container); proxy it so the app
// can use relative URLs like /api/garments and /media/... everywhere.
const apiTarget = process.env.VITE_API_TARGET ?? 'http://localhost:8000'

export default defineConfig({
  plugins: [react()],
  server: {
    // Listen on every interface so a phone on the same Wi-Fi can open
    // http://<your computer's IP>:5173 (see docs/iphone.md).
    host: true,
    port: 5173,
    // IP addresses are always allowed; this adds Bonjour names such as
    // http://your-mac.local:5173.
    allowedHosts: ['.local'],
    proxy: {
      '/api': apiTarget,
      '/media': apiTarget,
    },
  },
})
