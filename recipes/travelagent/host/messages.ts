/** Collects what the backend has to tell a thread's traveller: approval decisions, disruptions. */

const backendUrl = process.env.BACKEND_URL || "http://localhost:8000";

/** The waiting messages, oldest first. Each is handed out once. Empty if the backend can't say. */
export async function takeMessages(channel: string, thread: string): Promise<string[]> {
  try {
    const response = await fetch(new URL("/internal/messages", backendUrl), {
      method: "POST",
      headers: {
        "content-type": "application/json",
        authorization: `Bearer ${process.env.AGENT_SERVICE_TOKEN ?? ""}`,
      },
      body: JSON.stringify({ channel, thread }),
      signal: AbortSignal.timeout(5_000),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return ((await response.json()) as { messages: string[] }).messages;
  } catch (error) {
    console.warn(`messages: ${error instanceof Error ? error.message : error}`);
    return [];
  }
}
