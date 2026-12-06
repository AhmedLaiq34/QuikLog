const apiUrl = process.env.QWIKLOG_API_URL || "http://127.0.0.1:8000";

export default {
  // An Ask question may wait for the model's per-minute allowance (up to five minutes); the rewrite proxy's
  // default of thirty seconds would cut it off.
  experimental: { proxyTimeout: 330_000 },
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: apiUrl.replace(/\/$/, "") + "/api/:path*",
      },
    ];
  },
};
