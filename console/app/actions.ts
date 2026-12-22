"use server";
/** Every button in the console: one POST to the backend, then the page reloads its data. */
import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { post } from "@/lib/api";

function field(form: FormData, name: string): string {
  return String(form.get(name) ?? "").trim();
}

async function act(page: string, path: string, body: unknown) {
  const result = await post(path, body);
  if (!result.ok) throw new Error(result.error);
  revalidatePath(page);
}

/** Approve or deny: the backend then resumes the traveller's conversation. */
export async function decide(form: FormData) {
  await act("/approvals", `/approvals/${field(form, "id")}/decision`, {
    decision: field(form, "decision"),
    note: field(form, "note") || null,
  });
}

/** Cancel a booked leg: the agent asks the traveller to re-book it. */
export async function cancelBooking(form: FormData) {
  await act("/bookings", `/bookings/${field(form, "id")}/cancel`, {
    reason: field(form, "reason") || "Cancelled by the travel manager",
  });
}

/**
 * Demo disruption: the airline delays or cancels a flight on a day. Everyone booked on it is
 * told by email and in their chat. The page shows the backend's answer, error or not.
 */
export async function flightEvent(form: FormData) {
  const type = field(form, "type");
  const flight = field(form, "id");
  const minutes = Number(field(form, "minutes") || 90);
  const result = await post<{ status: "recorded" | "unchanged"; travellers_told: number }>(
    `/flights/${encodeURIComponent(flight)}/events`,
    { date: field(form, "date"), type, ...(type === "delay" ? { minutes } : {}) },
  );
  // "BA 286 on Fri 25 Dec", from the row; the free-form form on Flights has only what was typed.
  const which = `${field(form, "label") || flight} on ${field(form, "day") || field(form, "date")}`;
  const what = type === "delay" ? `delayed ${minutes} min` : "cancelled";
  const told = result.ok ? result.data.travellers_told : 0;
  const said = !result.ok
    ? `${flight}: ${result.error}`
    : result.data.status === "unchanged"
      ? `${which} is already ${what}. No one was told again.`
      : `${which}: ${what}. Told ${told} ${told === 1 ? "traveller" : "travellers"}.`;
  const back = field(form, "back") === "/bookings" ? "/bookings" : "/flights";
  revalidatePath(back);
  redirect(`${back}?said=${encodeURIComponent(said)}`);
}

/** Confirm the seniority a traveller picked at onboarding. */
export async function confirmLevel(form: FormData) {
  await act("/users", `/users/${field(form, "id")}/confirm-level`, {
    level: Number(field(form, "level")),
  });
}
