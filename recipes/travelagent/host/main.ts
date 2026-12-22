/** The chat server: runs this Recipe on Pi and serves it over AG-UI. Design: spec §2. */
import { createServer, type IncomingMessage, type ServerResponse } from "node:http";
import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";
import type { ReadableStream } from "node:stream/web";
import {
  AgUiRunError,
  createSessionAgUiAgent,
  serveAgUi,
  type AgUiAgent,
} from "@introspection-ai/recipes/ag-ui";
import { CHANNEL, openSession } from "./sessions.ts";
import { recordUtterance, travellerText } from "./utterances.ts";

// The host says who the traveller is itself, so extensions/traveller.ts stands down.
process.env.TRAVEL_HOSTED = "1";

const port = Number(process.env.AGENT_PORT || 8787);

/**
 * The session is opened inside the run, so whatever stops it from opening (no
 * model key, the backend down) reaches the client as a RUN_ERROR.
 */
const agent: AgUiAgent = {
  async *run(input, signal) {
    const session = await openSession(input.threadId).catch((error: unknown) => {
      if (error instanceof AgUiRunError) throw error;
      console.error(`could not open thread ${JSON.stringify(input.threadId)}:`, error);
      throw new AgUiRunError(
        "session_unavailable",
        error instanceof Error ? error.message : String(error),
      );
    });
    const asked = travellerText(input.messages.at(-1));
    await recordUtterance(CHANNEL, input.threadId, "traveller", asked);
    let reply = "";
    for await (const event of createSessionAgUiAgent(session).run(input, signal)) {
      if (event.type === "TEXT_MESSAGE_CONTENT") reply += event.delta;
      // Before the event goes out: nothing here runs after the client has read the last one.
      if (event.type === "RUN_FINISHED") {
        await recordUtterance(CHANNEL, input.threadId, "agent", reply);
      }
      yield event;
    }
  },
};

async function respond(req: IncomingMessage, res: ServerResponse): Promise<void> {
  const { pathname } = new URL(req.url ?? "/", "http://localhost");
  if (pathname === "/health") {
    res.writeHead(200, { "content-type": "application/json" }).end('{"status":"ok"}');
    return;
  }
  if (pathname !== "/") {
    res.writeHead(404).end();
    return;
  }
  // TODO: accept the backend's resumed runs (spec §2).
  const chunks: Buffer[] = [];
  for await (const chunk of req) chunks.push(chunk as Buffer);
  const response = await serveAgUi(
    agent,
    new Request("http://localhost/", {
      method: req.method,
      headers: { "content-type": req.headers["content-type"] ?? "" },
      body: chunks.length > 0 ? Buffer.concat(chunks) : undefined,
    }),
  );
  res.writeHead(response.status, Object.fromEntries(response.headers));
  if (!response.body) {
    res.end();
    return;
  }
  // A client that goes away destroys the pipeline, which cancels the body and stops the run.
  await pipeline(Readable.fromWeb(response.body as ReadableStream), res);
}

const server = createServer((req, res) => {
  respond(req, res).catch((error: NodeJS.ErrnoException) => {
    if (error.code !== "ERR_STREAM_PREMATURE_CLOSE") console.error(error);
    if (res.headersSent) res.destroy();
    else res.writeHead(500).end();
  });
});

server.listen(port, () =>
  console.log(`travel agent: AG-UI on http://localhost:${port}/`),
);

for (const signal of ["SIGINT", "SIGTERM"] as const) {
  process.once(signal, () => process.exit(0));
}
