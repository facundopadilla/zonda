import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { VitePWA } from "vite-plugin-pwa";

const proxy = {
  "/api": {
    // Explicit IPv4: "localhost" can resolve to ::1 where another service may listen
    target: "http://127.0.0.1:8000",
    changeOrigin: true,
  },
};

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: "autoUpdate",
      includeAssets: ["apple-touch-icon.png"],
      manifest: {
        name: "Zonda — Reportá. Alertá. Ayudá.",
        short_name: "Zonda",
        description:
          "Reportá incendios y emergencias en Salta en segundos. Bomberos, Defensa Civil y vecinos ven todo en un mapa en vivo.",
        lang: "es-AR",
        display: "standalone",
        start_url: "/",
        scope: "/",
        background_color: "#FAF7F2",
        theme_color: "#1C2128",
        icons: [
          { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png" },
          { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png" },
          {
            src: "/icons/icon-maskable-512.png",
            sizes: "512x512",
            type: "image/png",
            purpose: "maskable",
          },
        ],
      },
      workbox: {
        globPatterns: ["**/*.{js,css,html,svg,png,ico,woff2}"],
        runtimeCaching: [
          {
            urlPattern: /^https:\/\/[a-z]\.tile\.openstreetmap\.org\/.*/i,
            handler: "CacheFirst",
            options: {
              cacheName: "osm-tiles",
              expiration: { maxEntries: 200, maxAgeSeconds: 60 * 60 * 24 * 7 },
              cacheableResponse: { statuses: [0, 200] },
            },
          },
          {
            // Workbox matches RegExp patterns against the full request href
            // (e.g. "https://host/api/reports"), never just the pathname, so
            // an anchored "^/api/..." pattern can never match. Match on
            // pathname explicitly instead.
            urlPattern: ({ url }: { url: URL }) => url.pathname === "/api/reports",
            handler: "NetworkFirst",
            options: {
              cacheName: "api-reports",
              networkTimeoutSeconds: 3,
              cacheableResponse: { statuses: [0, 200] },
            },
          },
        ],
      },
    }),
  ],
  server: { proxy },
  preview: { proxy },
  build: {
    target: "es2018",
    sourcemap: false,
    rollupOptions: {
      output: {
        manualChunks: {
          leaflet: ["leaflet", "leaflet.markercluster"],
        },
      },
    },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
  },
} as any);
