/** Maps each AG-UI thread to a Pi session kept in one file on disk (spec §2). */
import { mkdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { SessionManager } from "@earendil-works/pi-coding-agent";
import { getBuiltinModels, getBuiltinProviders } from "@earendil-works/pi-ai/providers/all";
import { AgUiRunError } from "@introspection-ai/recipes/ag-ui";
import { resolveRecipe } from "@introspection-ai/recipes/recipe";
import { createAgentSession, type RecipeSessionHandle } from "@introspection-ai/recipes/session";
import { whoami } from "./whoami.ts";

type Session = RecipeSessionHandle["session"];

const AGENT_NAME = "travel-agent";
export const CHANNEL = "web";

// An empty value in .env means "not set".
const env = Object.fromEntries(Object.entries(process.env).filter(([, value]) => value));

const recipe = resolveRecipe({ recipeDir: resolve(import.meta.dirname, "..") });
const sessionsDir = resolve(env.SESSIONS_DIR ?? ".data/sessions");
const travelMcpUrl = env.TRAVEL_MCP_URL ?? "http://localhost:8000/v1/mcp";
const browserMcpUrl = env.BROWSER_MCP_URL ?? "http://localhost:8000/v1/browserbase/mcp";
// extensions/model.ts switches the model. Checked here so that a wrong name stops startup.
if (env.AGENT_MODEL) checkModel(env.AGENT_MODEL);

// The agent has no file tools. An empty folder keeps Pi from reading a project's settings.
const workspace = join(tmpdir(), "travelagent-workspace");
mkdirSync(workspace, { recursive: true });

// TODO: close sessions that have been idle for a while. Their files let them reopen.
const sessions = new Map<string, Promise<Session>>();
// Threads whose traveller wasn't set up when their session opened.
const onboarding = new Set<string>();

function checkModel(spec: string): void {
  const [providerName, ...rest] = spec.split("/");
  const provider = getBuiltinProviders().find((name) => name === providerName);
  const model = provider && getBuiltinModels(provider).find(({ id }) => id === rest.join("/"));
  if (!model) throw new Error(`AGENT_MODEL is not a model Pi knows: ${spec}`);
}

/** The live session for a thread, opened from its file or created on first use. */
export async function openSession(threadId: string): Promise<Session> {
  // The id becomes a file name and a request header.
  if (!/^[A-Za-z0-9._:-]{1,200}$/.test(threadId)) {
    throw new AgUiRunError(
      "invalid_thread",
      "threadId must be 1 to 200 letters, digits, '.', '_', ':' or '-'",
    );
  }
  const file = sessionFile(threadId);
  if (onboarding.has(file)) await reopenOnceKnown(file, threadId);

  let session = sessions.get(file);
  if (!session) {
    session = createSession(file, threadId);
    sessions.set(file, session);
    // The next request tries again.
    session.catch(() => sessions.delete(file));
  }
  return session;
}

/** A session's instructions and clock are fixed when it opens, so onboarding needs a new one. */
async function reopenOnceKnown(file: string, threadId: string): Promise<void> {
  const traveller = await whoami(CHANNEL, threadId);
  const session = await sessions.get(file);
  if (traveller.status !== "known" || !session || session.isStreaming) return;
  onboarding.delete(file);
  sessions.delete(file);
  await session.dispose();
}

/**
 * One file per thread. The backend, not the file path, knows which user a thread
 * belongs to: `confirm_identity` links them.
 */
export function sessionFile(threadId: string): string {
  return join(sessionsDir, CHANNEL, `${threadId}.jsonl`);
}

async function createSession(file: string, threadId: string): Promise<Session> {
  mkdirSync(dirname(file), { recursive: true });
  const traveller = await whoami(CHANNEL, threadId);
  if (traveller.status !== "known") onboarding.add(file);
  const { session } = await createAgentSession({
    recipe,
    agentName: AGENT_NAME,
    cwd: workspace,
    env: { ...env },
    sessionManager: SessionManager.open(file, dirname(file), workspace),
    clock: {
      ...(traveller.time_zone ? { timeZone: traveller.time_zone } : {}),
      ...(traveller.locale ? { locale: traveller.locale } : {}),
    },
    transformSystemPrompt: (prompt) => `${prompt}\n\n${traveller.summary}`,
    mcpBindings: {
      servers: [
        {
          id: "travel",
          transport: "streamable_http",
          url: travelMcpUrl,
          headers: {
            // Recipes fills this in from `env`, so the token is never written to disk.
            Authorization: "Bearer ${AGENT_SERVICE_TOKEN}",
            "X-Travel-Thread": threadId,
          },
        },
        { id: "browser", transport: "streamable_http", url: browserMcpUrl },
      ],
    },
  });
  return session;
}
