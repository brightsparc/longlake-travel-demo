/**
 * Starts what the evals talk to: an empty database, two backends on it, and a chat server per
 * model for each. All of it is separate from `make dev`, and removed afterwards. Needs `make up`.
 *
 * One backend asks the real judge. The other's judge always agrees, so that trips.eval.ts scores
 * the agent alone: a judge that sends a good booking to the manager would hide what it did.
 * REAL_JUDGE=1 uses the real one there too.
 */
import { execFileSync, spawn, type ChildProcess } from "node:child_process";
import { mkdtempSync, openSync, readFileSync, rmSync } from "node:fs";
import { createServer as createHttpServer } from "node:http";
import { createServer, type AddressInfo } from "node:net";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";
import type { TestProject } from "vitest/node";

export interface Agent {
  model: string;
  url: string;
  sessions: string;
}

declare module "vitest" {
  interface ProvidedContext {
    agents: Agent[];
    agreeingAgents: Agent[]; // their judge always agrees
    database: string;
  }
}

const recipe = resolve(import.meta.dirname, "..");
const root = resolve(recipe, "../..");
const DEFAULT_MODELS = "gpt-6.3-astra";

export default async function setup(project: TestProject) {
  const folder = mkdtempSync(join(tmpdir(), "travel-evals-"));
  const database = `travel_evals_${process.pid}`;
  const running: ChildProcess[] = [];

  const dbmate = (command: string) =>
    execFileSync(
      "docker",
      ["compose", "run", "--rm", "-e", `DATABASE_URL=${databaseUrl("postgres:5432", database)}`]
        .concat("migrate", "--no-dump-schema", command),
      { cwd: root, stdio: "pipe" },
    );

  /** Starts a server and waits for its /health. */
  async function start(name: string, command: string[], cwd: string, env: object, port: number) {
    const log = join(folder, `${name}.log`);
    const output = openSync(log, "w");
    const child = spawn(command[0]!, command.slice(1), {
      cwd,
      env: { ...process.env, ...env },
      stdio: ["ignore", output, output],
      detached: true, // its own process group, so its children stop with it
    });
    running.push(child);
    for (let tries = 0; tries < 60 && child.exitCode === null; tries++) {
      const ok = await fetch(`http://localhost:${port}/health`).then((r) => r.ok, () => false);
      if (ok) return;
      await sleep(500);
    }
    throw new Error(`${name} did not start:\n${readFileSync(log, "utf8").slice(-2000)}`);
  }

  async function stop() {
    for (const child of running) {
      try {
        process.kill(-child.pid!, "SIGTERM");
      } catch {
        // It has already stopped.
      }
    }
    judge.close();
    await sleep(500);
    dbmate("drop");
    if (process.env.EVAL_KEEP) console.log(`Logs and chats: ${folder}`);
    else rmSync(folder, { recursive: true });
  }

  /** A backend, and a chat server on it for each model. */
  async function startAgents(name: string, env: object): Promise<Agent[]> {
    const port = await freePort();
    const backend = `http://localhost:${port}`;
    await start(
      `backend-${name}`,
      ["uv", "run", "fastapi", "run", "app/main.py", "--host", "127.0.0.1", "--port", `${port}`],
      root,
      {
        DATABASE_URL: databaseUrl(`localhost:${process.env.POSTGRES_PORT || 5432}`, database),
        RECIPE_DIR: recipe,
        SMTP_URL: "smtp://127.0.0.1:9", // nobody listens: evals send no email
        ...env,
      },
      port,
    );

    const agents: Agent[] = [];
    for (const name of (process.env.MODELS || DEFAULT_MODELS).split(",")) {
      const model = name.trim();
      const agentPort = await freePort();
      const sessions = join(folder, `${name}-${agents.length}`);
      const settings = {
        AGENT_MODEL: model.includes("/") ? model : `openai/${model}`,
        AGENT_PORT: `${agentPort}`,
        BACKEND_URL: backend,
        TRAVEL_MCP_URL: `${backend}/v1/mcp`,
        BROWSER_MCP_URL: `${backend}/v1/browserbase/mcp`,
        SESSIONS_DIR: sessions,
      };
      await start(
        `agent-${name}-${agents.length}`,
        ["node", "host/main.ts"],
        recipe,
        settings,
        agentPort,
      );
      agents.push({ model, url: `http://localhost:${agentPort}/`, sessions });
    }
    return agents;
  }

  const judge = agreeingJudge();
  try {
    dbmate("up"); // creates the database too
    project.provide("agents", await startAgents("judged", {}));
    project.provide(
      "agreeingAgents",
      await startAgents(
        "agreeing",
        process.env.REAL_JUDGE ? {} : { JUDGE_BASE_URL: await judge.url },
      ),
    );
    project.provide("database", database);
  } catch (error) {
    await stop();
    throw error;
  }
  return stop;
}

/** Answers the gate's two questions: yes, they asked for it; no, nothing to escalate. */
function agreeingJudge() {
  const server = createHttpServer(async (request, response) => {
    let body = "";
    for await (const chunk of request) body += chunk;
    const token = body.includes("manager should see") ? "false" : "true";
    const content = [{ token, logprob: 0 }];
    response.setHeader("content-type", "application/json");
    response.end(JSON.stringify({ choices: [{ logprobs: { content } }] }));
  });
  const url = new Promise<string>((done) => {
    server.listen(0, "127.0.0.1", () =>
      done(`http://127.0.0.1:${(server.address() as AddressInfo).port}`),
    );
  });
  return { url, close: () => server.close() };
}

function databaseUrl(host: string, database: string): string {
  return `postgres://travel:travel@${host}/${database}?sslmode=disable`;
}

function freePort(): Promise<number> {
  return new Promise((done) => {
    const server = createServer().listen(0, "127.0.0.1", () => {
      const { port } = server.address() as AddressInfo;
      server.close(() => done(port));
    });
  });
}
