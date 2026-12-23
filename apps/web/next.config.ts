import type { NextConfig } from "next";
import path from "node:path";

const nextConfig: NextConfig = {
  // Fixed while building, so pages made later use the same address (docs/domain.md).
  env: { PUBLIC_BASE_URL: process.env.PUBLIC_BASE_URL ?? "" },
  output: "standalone",
  outputFileTracingRoot: path.join(__dirname,"../.."),
  turbopack: { root: path.join(__dirname,"../..") },
};

export default nextConfig;
