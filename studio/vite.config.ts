import { svelte } from "@sveltejs/vite-plugin-svelte";
import { svelteTesting } from "@testing-library/svelte/vite";
import { defineConfig } from "vitest/config";

const studioApi = process.env.STUDIO_API ?? "http://127.0.0.1:8765";

export default defineConfig({
  plugins: [svelte(), svelteTesting()],
  build: {
    // A local tool served from localhost: the icon set is in the main chunk on
    // purpose, as `Icon` is needed synchronously everywhere.
    chunkSizeWarningLimit: 600,
  },
  server: {
    proxy: { "/api": studioApi },
  },
  test: {
    include: ["src/**/*.test.ts"],
    // `tokens.css?raw` must keep its text in tests.
    css: true,
  },
});
