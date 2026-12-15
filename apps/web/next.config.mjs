const apiUrl = process.env.QWIKLOG_API_URL || "http://127.0.0.1:8000";

export default {
  // The container image (ops/Dockerfile.web) sets QWIKLOG_STANDALONE=1 for a self-contained server.js. The
  // development server and the browser tests' `next start` keep the default output.
  ...(process.env.QWIKLOG_STANDALONE === "1" ? { output: "standalone" } : {}),
  // An Ask question may wait for the model's per-minute allowance (up to five minutes); the rewrite proxy's
  // default of thirty seconds would cut it off.
  experimental: { proxyTimeout: 330_000 },
  async rewrites() {
    return [
      // The landing page is one static file; the shop app lives at /app.
      { source: "/", destination: "/landing.html" },
      {
        source: "/api/:path*",
        destination: apiUrl.replace(/\/$/, "") + "/api/:path*",
      },
    ];
  },
};
