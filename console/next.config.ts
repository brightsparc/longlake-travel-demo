import type { NextConfig } from "next";

// "standalone" bundles only what the server needs, for the Docker image.
const config: NextConfig = { output: "standalone" };
export default config;
