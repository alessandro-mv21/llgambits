import { svelte } from "@sveltejs/vite-plugin-svelte";
import { defineConfig } from "vitest/config";

const studioApi = process.env.STUDIO_API ?? "http://127.0.0.1:8765";

export default defineConfig({
  plugins: [svelte()],
  server: {
    proxy: { "/api": studioApi },
  },
  test: {
    include: ["src/**/*.test.ts"],
    // `tokens.css?raw` must keep its text in tests.
    css: true,
  },
});
