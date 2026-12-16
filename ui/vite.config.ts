import { svelte } from "@sveltejs/vite-plugin-svelte";
import { svelteTesting } from "@testing-library/svelte/vite";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

const SERVER = process.env.CRATE_SERVER ?? "http://127.0.0.1:8765";
const PROXIED = ["/api", "/snippet", "/mixes"];

const NODE_INTERCEPTOR = fileURLToPath(
  new URL("./node_modules/@mswjs/interceptors/lib/node/interceptors/ClientRequest/index.js", import.meta.url),
);

export default defineConfig({
  plugins: [svelte(), svelteTesting()],
  build: {
    outDir: "../src/crate/web",
    emptyOutDir: true,
    assetsInlineLimit: 0,
  },
  server: {
    proxy: Object.fromEntries(PROXIED.map((path) => [path, { target: SERVER, changeOrigin: true }])),
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    include: ["src/**/*.test.ts"],
    alias: [{ find: /^@mswjs\/interceptors\/ClientRequest$/, replacement: NODE_INTERCEPTOR }],
    server: { deps: { inline: [/node_modules\/msw\//] } },
    coverage: {
      include: ["src/**/*.{ts,svelte}"],
      exclude: ["src/test/**"],
      reporter: ["text", "json-summary"],
    },
  },
});
