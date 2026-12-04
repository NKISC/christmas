import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  // For GitHub Pages at https://<user>.github.io/<repo>/, set VITE_BASE_PATH=/<repo>/
  const base = env.VITE_BASE_PATH || './'

  return {
    base,
    plugins: [vue()],
    server: {
      port: 5173,
      host: true,
    },
  }
})
