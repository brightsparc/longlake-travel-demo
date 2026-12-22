/** Records both sides of the chat with the backend, for the judge (spec §4.3). */
import type { AgUiAgent } from "@introspection-ai/recipes/ag-ui";

type Message = Parameters<AgUiAgent["run"]>[0]["messages"][number];

const backendUrl = process.env.BACKEND_URL || "http://localhost:8000";

/** The text of a traveller's message. Empty for anything else. */
export function travellerText(message: Message | undefined): string {
  if (message?.role !== "user") return "";
  return typeof message.content === "string"
    ? message.content
    : message.content.map((part) => (part.type === "text" ? part.text : "")).join("");
}

/** If this fails, the judge can't vouch for a booking, so it goes to the manager. */
export async function recordUtterance(
  channel: string,
  thread: string,
  speaker: "traveller" | "agent",
  text: string,
): Promise<void> {
  if (!text.trim()) return;
  try {
    const response = await fetch(new URL("/internal/utterances", backendUrl), {
      method: "POST",
      headers: {
        "content-type": "application/json",
        authorization: `Bearer ${process.env.AGENT_SERVICE_TOKEN ?? ""}`,
      },
      body: JSON.stringify({ channel, thread, speaker, text }),
      signal: AbortSignal.timeout(5_000),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
  } catch (error) {
    console.warn(`utterances: ${error instanceof Error ? error.message : error}`);
  }
}
