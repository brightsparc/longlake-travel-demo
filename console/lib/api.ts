/**
 * The console's only way to the backend: its /v1 APIs, called from the server with
 * CONSOLE_API_KEY, so the key never reaches the browser. API shapes:
 * docs/design/travel-mcp.md, "Approvals console".
 */
import "server-only";

const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";

export type Result<T> = { ok: true; data: T } | { ok: false; error: string };

function headers(): HeadersInit {
  return {
    "content-type": "application/json",
    authorization: `Bearer ${process.env.CONSOLE_API_KEY ?? ""}`,
    // Who is acting. Dana is the demo's approver; a sign-in would set this.
    "x-console-user": process.env.CONSOLE_USER ?? "dana@acme.example",
  };
}

/** FastAPI's error message ("No flight XX1"), or the status if there isn't one. */
async function problem(res: Response): Promise<string> {
  const text = await res.text();
  try {
    const detail = (JSON.parse(text) as { detail?: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) return detail.map((d: { msg?: string }) => d.msg).join("; ");
  } catch {}
  return `HTTP ${res.status} ${text}`;
}

async function call<T>(method: "GET" | "POST", path: string, body?: unknown): Promise<Result<T>> {
  try {
    const res = await fetch(`${BACKEND_URL}/v1${path}`, {
      method,
      headers: headers(),
      body: body === undefined ? undefined : JSON.stringify(body),
      cache: "no-store",
    });
    if (res.status === 501) return { ok: false, error: `${method} /v1${path} isn't built yet` };
    if (!res.ok) return { ok: false, error: await problem(res) };
    return { ok: true, data: (await res.json()) as T };
  } catch (e) {
    return { ok: false, error: `The backend at ${BACKEND_URL} isn't reachable` };
  }
}

export const get = <T>(path: string) => call<T>("GET", path);
export const post = <T>(path: string, body: unknown) => call<T>("POST", path, body);

// What the pages show.
export type Rule = { id: string; reason: string };

export type Approval = {
  id: string;
  traveller: string;
  flight: string;
  from: string;
  to: string;
  depart: string; // ISO 8601, airport local time with offset
  cabin: string;
  total_cents: number;
  reasons: Rule[];
  cheaper: { flight: string; total_cents: number } | null;
  status: "pending" | "approved" | "denied" | "expired" | "withdrawn";
};

export type Booking = {
  id: string;
  traveller: string;
  flight: string;
  from: string;
  to: string;
  depart: string;
  cabin: string;
  total_cents: number;
  pnr: string | null;
  status: "booked" | "cancelled" | "replaced";
  flight_id: string;
  /** The day it flies, YYYY-MM-DD. */
  date: string;
  flight_status: "on time" | "delayed" | "cancelled";
  delay_minutes: number;
};

export type Flight = {
  id: string;
  flight: string;
  from: string;
  to: string;
  depart: string;
  arrive: string;
  status: "scheduled" | "delayed" | "cancelled";
  delay_minutes: number;
  bookings: number;
  /** The day it flies, YYYY-MM-DD. A flight is one per day. */
  date: string;
};

export type User = {
  id: string;
  email: string;
  name: string;
  location: string;
  title: string | null; // confirmed level
  claimed_title: string | null; // picked at onboarding, waiting for the manager
  claimed_level: number | null;
  manager: string | null;
};
