import type { NextConfig } from "next";

const DEFAULT_FRAME_ANCESTORS = [
  "'self'",
  "https://emotionalbaggage-production.up.railway.app",
  "http://localhost:3000",
  "http://127.0.0.1:3000",
];

/**
 * Builds the `Content-Security-Policy` `frame-ancestors` directive allowing
 * same-origin and Shipwright iframe embedding.
 */
function buildFrameAncestorsPolicy(extraOriginsRaw?: string): string {
  const ancestors = [...DEFAULT_FRAME_ANCESTORS];
  if (extraOriginsRaw) {
    for (const token of extraOriginsRaw.split(/[\s,]+/)) {
      const normalized = token.trim().replace(/\/+$/, "");
      if (normalized && !ancestors.includes(normalized)) {
        ancestors.push(normalized);
      }
    }
  }
  return `frame-ancestors ${ancestors.join(" ")}`;
}

const nextConfig: NextConfig = {
  transpilePackages: ["three"],
  images: {
    unoptimized: true,
  },
  async rewrites() {
    const rawInternal = process.env.TWINSCAN_INTERNAL_API_URL?.trim();
    if (!rawInternal) {
      return [];
    }
    const base = rawInternal.replace(/\/+$/, "");
    return [
      {
        source: "/api/:path*",
        destination: `${base}/api/:path*`,
      },
      {
        source: "/health",
        destination: `${base}/health`,
      },
    ];
  },
  async headers() {
    const csp = buildFrameAncestorsPolicy(process.env.SHIPWRIGHT_ALLOWED_EMBED_ORIGIN);
    return [
      {
        source: "/(.*)",
        headers: [
          {
            key: "Content-Security-Policy",
            value: csp,
          },
        ],
      },
    ];
  },
};

export default nextConfig;
