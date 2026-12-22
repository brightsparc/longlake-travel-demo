/** A stock AG-UI client: pnpm try <thread> "<text>" */
import { randomUUID } from "node:crypto";
import { HttpAgent } from "@ag-ui/client";

const [threadId, text] = process.argv.slice(2);
if (!threadId || !text) {
  console.error('usage: pnpm try <thread> "<text>"');
  process.exit(2);
}

const agent = new HttpAgent({
  url: process.env.AGENT_URL || "http://localhost:8787/",
  threadId,
  initialMessages: [{ id: randomUUID(), role: "user", content: text }],
});

let failed = false;
try {
  await agent.runAgent(
    {},
    {
      onToolCallStartEvent: ({ event }) => console.error(`[tool] ${event.toolCallName}`),
      onTextMessageContentEvent: ({ event }) => void process.stdout.write(event.delta),
      onTextMessageEndEvent: () => void process.stdout.write("\n"),
      onRunErrorEvent: ({ event }) => {
        failed = true;
        console.error(`error${event.code ? ` (${event.code})` : ""}: ${event.message}`);
      },
    },
  );
} catch (error) {
  if (!failed) console.error(`error: ${error instanceof Error ? error.message : error}`);
  failed = true;
}
process.exit(failed ? 1 : 0);
