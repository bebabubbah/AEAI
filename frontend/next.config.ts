import type { NextConfig } from "next";

// The FastAPI backend that /api/* is proxied to. Read at BUILD time (rewrites are compiled
// into the build), so on Vercel it must be set before deploying:
//   local: http://localhost:8000 · Docker: http://api:8000 · Vercel: https://<your-api>.up.railway.app
const onVercel = !!process.env.VERCEL;
const rawApiUrl = process.env.AEAI_API_URL ?? (onVercel ? "" : "http://localhost:8000");
if (!rawApiUrl) {
  throw new Error("AEAI_API_URL is not set. In Vercel → Project → Settings → Environment Variables, set it to your Railway API URL.");
}
const API_URL = rawApiUrl.replace(/\/+$/, "");
if (onVercel && !API_URL.startsWith("https://")) {
  throw new Error(`AEAI_API_URL must be an https:// URL on Vercel (got "${API_URL}").`);
}

// Prototype content is still under native-speaker review: keep it out of search engines
// unless AEAI_ALLOW_INDEXING=true is set deliberately.
const allowIndexing = process.env.AEAI_ALLOW_INDEXING === "true";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  poweredByHeader: false,
  // Standalone output is for the Docker image; Vercel uses its own output format.
  output: onVercel ? undefined : "standalone",
  env: {
    AEAI_ALLOW_INDEXING: allowIndexing ? "true" : "false",
    // Prototype notice for Al Ramsa Institute; set AEAI_PROTOTYPE_NOTICE=false once they approve.
    AEAI_PROTOTYPE_NOTICE: process.env.AEAI_PROTOTYPE_NOTICE === "false" ? "false" : "true",
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API_URL}/api/:path*` }];
  },
  async headers() {
    const headers = [
      { key: "X-Content-Type-Options", value: "nosniff" },
      { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
      { key: "X-Frame-Options", value: "DENY" },
      { key: "Permissions-Policy", value: "camera=(), geolocation=(), microphone=(self)" },
      { key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" },
    ];
    if (!allowIndexing) headers.push({ key: "X-Robots-Tag", value: "noindex, nofollow" });
    return [{ source: "/:path*", headers }];
  },
};

export default nextConfig;
