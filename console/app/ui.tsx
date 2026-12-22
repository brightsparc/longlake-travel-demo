/** The few pieces every page shares. */
export function Title({ children, note }: { children: React.ReactNode; note?: string }) {
  return (
    <div className="mb-4">
      <h1 className="text-lg font-semibold">{children}</h1>
      {note && <p className="text-stone-500">{note}</p>}
    </div>
  );
}

export function Problem({ error }: { error: string }) {
  return <p className="rounded border border-amber-300 bg-amber-50 p-3 text-amber-900">{error}</p>;
}

export function Empty({ children }: { children: React.ReactNode }) {
  return <p className="rounded border border-dashed border-stone-300 p-6 text-center text-stone-500">{children}</p>;
}

export function Table({ head, children }: { head: string[]; children: React.ReactNode }) {
  return (
    <table className="w-full overflow-hidden rounded border border-stone-200 bg-white">
      <thead className="bg-stone-100 text-left text-stone-600">
        <tr>{head.map((h, i) => <th key={i} className="whitespace-nowrap px-3 py-2 font-medium">{h}</th>)}</tr>
      </thead>
      <tbody className="divide-y divide-stone-100">{children}</tbody>
    </table>
  );
}

export const cell = "whitespace-nowrap px-3 py-2 align-middle";

const tones: Record<string, string> = {
  booked: "bg-green-100 text-green-800",
  scheduled: "bg-green-100 text-green-800",
  pending: "bg-amber-100 text-amber-800",
  delayed: "bg-amber-100 text-amber-800",
  cancelled: "bg-red-100 text-red-800",
};

export function Status({ value }: { value: string }) {
  return <span className={`rounded px-2 py-0.5 text-xs ${tones[value] ?? "bg-stone-100 text-stone-700"}`}>{value}</span>;
}

export const button = "whitespace-nowrap rounded border px-2.5 py-1 text-xs font-medium";
export const input = "rounded border border-stone-300 px-2 py-1 text-xs";
