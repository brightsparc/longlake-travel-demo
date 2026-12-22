import { cell, Empty, Problem, Status, Table, Title } from "@/app/ui";
import { get, type Flight } from "@/lib/api";
import { Disrupt } from "@/app/disrupt";
import { day, localTime } from "@/lib/format";

export const dynamic = "force-dynamic";

export default async function Flights({ searchParams }: { searchParams: Promise<{ said?: string }> }) {
  const { said } = await searchParams;
  const result = await get<{ flights: Flight[] }>("/flights");
  return (
    <>
      <Title note="Demo disruptions. Everyone booked on the flight that day is told by email and in their chat.">
        Flights
      </Title>
      {said && (
        <p className="mb-3 rounded border border-amber-300 bg-amber-50 px-3 py-2 text-amber-900">{said}</p>
      )}
      {!result.ok ? (
        <Problem error={result.error} />
      ) : result.data.flights.length === 0 ? (
        <Empty>No one is booked on a flight yet.</Empty>
      ) : (
        <Table head={["Flight", "Departs (local)", "Arrives (local)", "Bookings", "Status", ""]}>
          {result.data.flights.map((f) => (
            <tr key={`${f.id} ${f.date}`}>
              <td className={cell}>{f.flight} {f.from}→{f.to}</td>
              <td className={cell}>{localTime(f.depart)}</td>
              <td className={cell}>{localTime(f.arrive)}</td>
              <td className={cell}>{f.bookings}</td>
              <td className={cell}>
                <Status value={f.status} />
                {f.status === "delayed" && <span className="ml-1 text-stone-500">+{f.delay_minutes} min</span>}
              </td>
              <td className={cell}>
                {f.status !== "cancelled" && (
                  <Disrupt flightId={f.id} date={f.date} label={f.flight} day={day(f.depart)} back="/flights" />
                )}
              </td>
            </tr>
          ))}
        </Table>
      )}
    </>
  );
}
