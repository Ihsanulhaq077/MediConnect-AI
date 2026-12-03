/** @type {import('next').NextConfig} */
const nextConfig = {
  // The dev-tools indicator overlay can sit over page content and intercept
  // clicks (e.g. the Analyze button); disable it in development.
  devIndicators: false,
  async rewrites() {
    // Proxy API calls to the FastAPI backend in development
    return [
      {
        source: "/api/:path*",
        destination: "http://127.0.0.1:8000/api/:path*",
      },
    ];
  },
};

module.exports = nextConfig;
