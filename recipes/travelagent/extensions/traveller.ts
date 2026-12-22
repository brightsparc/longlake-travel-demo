/**
 * In plain Pi (`make pi`), does what the chat server does for a web thread:
 *
 * - tells the agent who it's talking to: on the first turn it asks the backend about this
 *   Pi's thread, `pi-local` (the id .pi/mcp.local.json sends as X-Travel-Thread), and adds
 *   one line to the system prompt: the traveller, or "start with onboarding";
 * - records both sides of the chat for the judge (spec §4.3). The agent can't see or change
 *   this record. Without it the judge can't vouch for a booking, so it goes to the manager;
 * - every TRAVEL_POLL_SECONDS (60), collects what the backend has to tell the traveller (a
 *   manager's decision, a disrupted flight) and hands each to the agent as a new turn. These
 *   arrive as custom messages, not the traveller's words, so they aren't recorded for the judge.
 *
 * The chat server sets TRAVEL_HOSTED, so this does nothing there.
 */
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { forAgent } from "@introspection-ai/recipes/extensions";
import { takeMessages } from "../host/messages.ts";
import { recordUtterance } from "../host/utterances.ts";
import { whoami } from "../host/whoami.ts";

const CHANNEL = "pi";
const THREAD = "pi-local";
const POLL_SECONDS = Number(process.env.TRAVEL_POLL_SECONDS) || 60;

export default function traveller(pi: ExtensionAPI) {
  if (process.env.TRAVEL_HOSTED) return;
  // Only the agent the traveller talks to: a sub-agent's instructions aren't the traveller's words.
  forAgent(pi, "travel-agent", () => main(pi));
}

function main(pi: ExtensionAPI) {
  let line: Promise<string> | undefined;

  pi.on("before_agent_start", async (event) => {
    startPolling();
    if (event.messageType === "user") {
      await recordUtterance(CHANNEL, THREAD, "traveller", event.prompt);
    }
    line ??= whoami(CHANNEL, THREAD).then((t) => t.summary);
    if (process.env.TRAVEL_DEBUG) console.error(`[traveller] ${await line}`);
    return { systemPrompt: `${event.systemPrompt}\n\n${await line}` };
  });

  // Started with the session, or at the first turn: a recipe's extensions can load after the
  // session has started, when session_start has already fired.
  let poll: ReturnType<typeof setInterval> | undefined;
  const startPolling = () => {
    if (poll) return;
    poll = setInterval(async () => {
      for (const text of await takeMessages(CHANNEL, THREAD)) {
        // Starts a turn if the agent is idle; otherwise waits until it finishes.
        pi.sendMessage(
          { customType: "travel-update", content: text, display: true },
          { triggerTurn: true, deliverAs: "followUp" },
        );
      }
    }, POLL_SECONDS * 1000);
    poll.unref();
  };
  pi.on("session_start", startPolling);
  pi.on("session_shutdown", () => {
    clearInterval(poll);
    poll = undefined;
  });

  pi.on("message_end", async (event) => {
    const message = event.message as { role?: string; content?: unknown };
    if (message.role !== "assistant" || !Array.isArray(message.content)) return;
    const text = message.content
      .map((part: { type?: string; text?: string }) => (part.type === "text" ? part.text : ""))
      .join("");
    await recordUtterance(CHANNEL, THREAD, "agent", text);
  });
}
