import type { NextConfig } from "next";
import { PHASE_DEVELOPMENT_SERVER } from "next/constants";

export default function config(phase: string): NextConfig {
  const isDev = phase === PHASE_DEVELOPMENT_SERVER;

  return {
    reactStrictMode: true,
    poweredByHeader: false,
    // Keep dev and production build artifacts strictly isolated so `next build`
    // and `next dev` never overwrite each other's webpack manifests or CSS chunks.
    distDir: isDev ? ".next-dev" : ".next",
    ...(isDev ? {} : { output: "standalone" }),
  };
}
