const apiUrl = process.env.QWIKLOG_API_URL || "http://127.0.0.1:8000";

export default {
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: apiUrl.replace(/\/$/, "") + "/api/:path*",
      },
    ];
  },
};
