import { Disrupt } from "@/app/disrupt";
import { cell, Empty, Problem, Status, Table, Title } from "@/app/ui";
import { get, type Booking } from "@/lib/api";
import { day, localTime, money } from "@/lib/format";

export const dynamic = "force-dynamic";

export default async function Bookings({ searchParams }: { searchParams: Promise<{ said?: string }> }) {
  const { said } = await searchParams;
  const result = await get<{ bookings: Booking[] }>("/bookings");
  return (
    <>
      <Title note="Demo disruptions: delay or cancel a booked flight. Everyone on it is told, and their agent offers to rebook.">
        Bookings
      </Title>
      {said && (
        <p className="mb-3 rounded border border-amber-300 bg-amber-50 px-3 py-2 text-amber-900">{said}</p>
      )}
      {!result.ok ? (
        <Problem error={result.error} />
      ) : result.data.bookings.length === 0 ? (
        <Empty>No bookings yet.</Empty>
      ) : (
        <Table head={["Traveller", "Flight", "Departs (local)", "Cabin", "Price", "PNR", "Status", "Disrupt"]}>
          {result.data.bookings.map((b) => (
            <tr key={b.id}>
              <td className={cell}>{b.traveller}</td>
              <td className={cell}>{b.flight} {b.from}→{b.to}</td>
              <td className={cell}>{localTime(b.depart)}</td>
              <td className={cell}>{b.cabin.replace("_", " ")}</td>
              <td className={cell}>{money(b.total_cents)}</td>
              <td className={`${cell} font-mono`}>{b.pnr ?? "–"}</td>
              <td className={cell}>
                <span className="flex items-center gap-1">
                  <Status value={b.status} />
                  {b.status === "booked" && b.flight_status !== "on time" && <Status value={b.flight_status} />}
                  {b.status === "booked" && b.flight_status === "delayed" && (
                    <span className="text-xs text-stone-500">+{b.delay_minutes} min</span>
                  )}
                </span>
              </td>
              <td className={cell}>
                {b.status === "booked" && b.flight_status !== "cancelled" && (
                  <Disrupt flightId={b.flight_id} date={b.date} label={b.flight} day={day(b.depart)} back="/bookings" />
                )}
              </td>
            </tr>
          ))}
        </Table>
      )}
    </>
  );
}
