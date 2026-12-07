import { defineConfig } from 'vitest/config';

export default defineConfig({
  cacheDir: './.cache/vite',
  server: { host: '127.0.0.1', port: 5173, strictPort: true, fs: { strict: true, allow: ['.'] } },
  preview: { host: '127.0.0.1', port: 5173, strictPort: true },
  test: { environment: 'jsdom', setupFiles: ['./src/test/setup.ts'], include: ['src/**/*.test.{ts,tsx}'], restoreMocks: true },
});
