import { confirmLevel } from "@/app/actions";
import { button, cell, Empty, Problem, Table, Title } from "@/app/ui";
import { get, type User } from "@/lib/api";

export const dynamic = "force-dynamic";

export default async function Users() {
  const result = await get<{ users: User[] }>("/users");
  return (
    <>
      <Title note="A seniority picked at onboarding applies only once confirmed. Until then, the lowest level does.">
        Users
      </Title>
      {!result.ok ? (
        <Problem error={result.error} />
      ) : result.data.users.length === 0 ? (
        <Empty>No users yet.</Empty>
      ) : (
        <Table head={["Name", "Email", "Home", "Seniority", "Manager", ""]}>
          {result.data.users.map((u) => (
            <tr key={u.id}>
              <td className={cell}>{u.name}</td>
              <td className={cell}>{u.email}</td>
              <td className={cell}>{u.location}</td>
              <td className={cell}>
                {u.title ?? <span className="text-stone-400">not confirmed</span>}
                {u.claimed_title && <span className="ml-1 text-amber-700">(claims {u.claimed_title})</span>}
              </td>
              <td className={cell}>{u.manager ?? "–"}</td>
              <td className={cell}>
                {u.claimed_level !== null && (
                  <form action={confirmLevel}>
                    <input type="hidden" name="id" value={u.id} />
                    <input type="hidden" name="level" value={u.claimed_level} />
                    <button className={`${button} border-green-600 bg-green-600 text-white`}>
                      Confirm {u.claimed_title}
                    </button>
                  </form>
                )}
              </td>
            </tr>
          ))}
        </Table>
      )}
    </>
  );
}
