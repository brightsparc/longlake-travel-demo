import { decide } from "@/app/actions";
import { button, input, Empty, Problem, Title } from "@/app/ui";
import { get, type Approval } from "@/lib/api";
import { localTime, money } from "@/lib/format";

export const dynamic = "force-dynamic";

export default async function Approvals() {
  const result = await get<{ approvals: Approval[] }>("/approvals?status=pending");
  return (
    <>
      <Title note="Bookings the policy sent to a manager. Either way, the agent tells the traveller.">
        Approvals
      </Title>
      {!result.ok ? (
        <Problem error={result.error} />
      ) : result.data.approvals.length === 0 ? (
        <Empty>Nothing waiting for approval.</Empty>
      ) : (
        <div className="space-y-3">
          {result.data.approvals.map((a) => (
            <div key={a.id} className="rounded border border-stone-200 bg-white p-4">
              <div className="flex items-baseline gap-3">
                <span className="font-medium">{a.traveller}</span>
                <span>
                  {a.flight} {a.from}→{a.to}, {localTime(a.depart)}, {a.cabin.replace("_", " ")}
                </span>
                <span className="ml-auto font-semibold">{money(a.total_cents)}</span>
              </div>
              <ul className="mt-2 list-disc pl-5 text-stone-700">
                {a.reasons.map((r) => (
                  <li key={r.id}>
                    {r.reason} <span className="text-stone-400">({r.id})</span>
                  </li>
                ))}
              </ul>
              {a.cheaper && (
                <p className="mt-1 text-stone-500">
                  Cheaper option: {a.cheaper.flight} at {money(a.cheaper.total_cents)}
                </p>
              )}
              <form action={decide} className="mt-3 flex gap-2">
                <input type="hidden" name="id" value={a.id} />
                <input name="note" placeholder="Note to the traveller (optional)" className={`${input} flex-1`} />
                <button name="decision" value="approve" className={`${button} border-green-600 bg-green-600 text-white`}>
                  Approve
                </button>
                <button name="decision" value="deny" className={`${button} border-red-300 text-red-700`}>
                  Deny
                </button>
              </form>
            </div>
          ))}
        </div>
      )}
    </>
  );
}
