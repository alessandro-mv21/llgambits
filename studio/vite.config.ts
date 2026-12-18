import { svelte } from "@sveltejs/vite-plugin-svelte";
import { svelteTesting } from "@testing-library/svelte/vite";
import { defineConfig } from "vitest/config";

const studioApi = process.env.STUDIO_API ?? "http://127.0.0.1:8765";

export default defineConfig({
  plugins: [svelte(), svelteTesting()],
  build: {
    rolldownOptions: {
      output: {
        // The two big JSON files (the content schemas, the icon set) are
        // needed at start-up, so they stay static imports; in chunks of their
        // own they keep the entry chunk well under the size limit.
        codeSplitting: {
          groups: [
            { name: "schemas", test: /content\/schemas\.json/ },
            { name: "icons", test: /presentation\/icons\.json/ },
          ],
        },
      },
    },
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
