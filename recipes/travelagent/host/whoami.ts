/** Asks the backend who a session's traveller is (spec §2). */

export interface Traveller {
  status: "known" | "onboarding_unfinished" | "unknown";
  /** One line for the system prompt. */
  summary: string;
  time_zone: string | null;
  locale: string | null;
}

const backendUrl = process.env.BACKEND_URL || "http://localhost:8000";

const UNKNOWN: Traveller = {
  status: "unknown",
  summary: "Traveller: not known yet. Start with the onboarding skill.",
  time_zone: null,
  locale: null,
};

/**
 * Who the thread's traveller is. If the backend can't say, the traveller is treated as unknown:
 * onboarding then verifies them through the travel tools, which check for themselves.
 */
export async function whoami(channel: string, thread: string): Promise<Traveller> {
  try {
    return await ask(channel, thread);
  } catch (error) {
    console.warn(`whoami: ${error instanceof Error ? error.message : error}; treating as unknown`);
    return UNKNOWN;
  }
}

async function ask(channel: string, thread: string): Promise<Traveller> {
  const response = await fetch(new URL("/internal/whoami", backendUrl), {
    method: "POST",
    headers: {
      "content-type": "application/json",
      authorization: `Bearer ${process.env.AGENT_SERVICE_TOKEN ?? ""}`,
    },
    body: JSON.stringify({ channel, thread }),
    signal: AbortSignal.timeout(5_000),
  });
  if (!response.ok) {
    throw new Error(`The backend refused /internal/whoami (HTTP ${response.status})`);
  }
  return (await response.json()) as Traveller;
}
