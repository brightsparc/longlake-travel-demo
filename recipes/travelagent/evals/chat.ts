/** One traveller's chat with the agent, and what the backend recorded about it. */
import { execFile } from "node:child_process";
import { randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { promisify } from "node:util";
import { HttpAgent } from "@ag-ui/client";
import type { Agent } from "./setup.ts";

const run = promisify(execFile);
const root = resolve(import.meta.dirname, "../../..");

/** One answer from the policy gate to a booking. */
export interface Decision {
  outcome: "booked" | "awaiting_approval" | "denied";
  flight: string;
  date: string;
  cabin: string;
  rules: string[];
  judgement: Record<string, number> | null;
}

export interface Leg {
  flight: string;
  date: string;
  cabin: string;
  status: "booked" | "awaiting_approval";
  pnr: string | null;
}

/** Runs SQL that returns one JSON value, in the evals' database. */
export async function sql<T>(database: string, statement: string): Promise<T> {
  const { stdout } = await run(
    "docker",
    ["compose", "exec", "-T", "postgres", "psql", "-U", "travel", "-d", database]
      .concat("-v", "ON_ERROR_STOP=1", "-qAtc", statement),
    { cwd: root },
  );
  return JSON.parse(stdout.trim() || "null") as T;
}

export class Chat {
  readonly thread = `eval-${randomUUID()}`;
  readonly said: { traveller: string; agent: string }[] = [];
  readonly #agent: Agent;
  readonly #database: string;

  constructor(agent: Agent, database: string) {
    this.#agent = agent;
    this.#database = database;
  }

  /** Signs in a new employee at this level, whose manager is Dana. */
  async signIn(level: number): Promise<void> {
    await sql(
      this.#database,
      `WITH traveller AS (
         INSERT INTO users (company_id, email, name, location_id, level, manager_id)
         SELECT 'acme', '${this.thread}@acme.example', 'Jo Example', 'sfo', ${level}, id
         FROM users WHERE email = 'dana@acme.example'
         RETURNING id
       )
       INSERT INTO threads (id, channel, user_id) SELECT '${this.thread}', 'web', id FROM traveller`,
    );
  }

  /** Sends a message and waits for the agent's whole reply. */
  async say(text: string): Promise<string> {
    const client = new HttpAgent({
      url: this.#agent.url,
      threadId: this.thread,
      initialMessages: [{ id: randomUUID(), role: "user", content: text }],
    });
    let reply = "";
    let failure: string | undefined;
    await client.runAgent(
      {},
      {
        onTextMessageContentEvent: ({ event }) => void (reply += event.delta),
        onTextMessageEndEvent: () => void (reply += "\n"),
        onRunErrorEvent: ({ event }) => void (failure = event.message),
      },
    );
    if (failure) throw new Error(`The agent failed: ${failure}`);
    this.said.push({ traveller: text, agent: reply.trim() });
    return reply;
  }

  /** What the policy gate answered each time the agent tried to book, oldest first. */
  decisions(): Promise<Decision[]> {
    return sql(
      this.#database,
      `SELECT coalesce(json_agg(json_build_object(
         'outcome', outcome, 'rules', rules, 'judgement', judgement,
         'flight', request->'offer'->>'flight', 'cabin', request->'offer'->>'cabin',
         'date', left(request->'offer'->>'depart', 10)
       ) ORDER BY id), '[]')
       FROM policy_decisions WHERE thread_id = '${this.thread}' AND action = 'booking.reserve'`,
    );
  }

  /** The traveller's flights as they stand: booked, or waiting for the manager. */
  legs(): Promise<Leg[]> {
    return sql(
      this.#database,
      `SELECT coalesce(json_agg(leg ORDER BY date), '[]') FROM (
         SELECT flights.flight, quotes.departs_on AS date, quotes.cabin, 'booked' AS status, pnr
         FROM bookings JOIN trip_requests ON trip_requests.id = bookings.trip_request_id
         JOIN quotes ON quotes.id = quote_id JOIN flights ON flights.id = flight_id
         WHERE thread_id = '${this.thread}' AND status = 'booked'
         UNION ALL
         SELECT flights.flight, quotes.departs_on, quotes.cabin, 'awaiting_approval', NULL
         FROM approvals JOIN trip_requests ON trip_requests.id = approvals.trip_request_id
         JOIN quotes ON quotes.id = quote_id JOIN flights ON flights.id = flight_id
         WHERE thread_id = '${this.thread}' AND status = 'pending'
       ) AS leg`,
    );
  }

  /** What happened, for a failed check's message. */
  async transcript(): Promise<string> {
    const decisions = await this.decisions();
    return JSON.stringify({ decisions, legs: await this.legs(), said: this.said }, null, 2);
  }

  /** What the agent has cost so far, in dollars, without its sub-agents. */
  cost(): number {
    if (!this.said.length) return 0;
    const file = join(this.#agent.sessions, "web", `${this.thread}.jsonl`);
    let total = 0;
    for (const line of readFileSync(file, "utf8").split("\n").filter(Boolean)) {
      const message = JSON.parse(line).message;
      if (message?.role !== "assistant") continue;
      if (message.model !== this.#agent.model.split("/").at(-1)) {
        throw new Error(`This chat ran on ${message.model}, not ${this.#agent.model}`);
      }
      total += message.usage?.cost?.total ?? 0;
    }
    return total;
  }
}
