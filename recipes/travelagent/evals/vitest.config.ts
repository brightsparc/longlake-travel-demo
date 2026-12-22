import { defineConfig } from "vitest/config";

const minutes = 60_000;

export default defineConfig({
  test: {
    reporters: ["default"], // the shorter one for coding agents hides the scores
    include: ["evals/**/*.eval.ts"],
    globalSetup: ["evals/setup.ts"],
    // Each test is a chat with a real model.
    testTimeout: 4 * minutes,
    hookTimeout: 2 * minutes,
    maxConcurrency: Number(process.env.EVAL_CONCURRENCY) || 6,
  },
});
