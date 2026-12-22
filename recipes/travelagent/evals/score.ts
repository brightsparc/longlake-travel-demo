/** Scores each chat on a few yes-or-no checks, and prints them by model and by case. */
import type { ExpectStatic } from "vitest";
import type { Chat } from "./chat.ts";

export type Checks = Record<string, boolean>;

interface Score {
  model: string;
  name: string;
  checks: Checks;
  seconds: number;
  cost: number;
}

// Worth knowing, but not a mistake: asking "shall I book it?" is a matter of style.
const STYLE = ["unprompted"];

export const RUNS = Number(process.env.RUNS) || 1;
const scores: Score[] = [];

/** Runs one chat and scores it. A chat that breaks counts as failing every check. */
export async function score(
  expect: ExpectStatic,
  model: string,
  name: string,
  chat: Chat,
  names: string[],
  talk: () => Promise<Checks>,
): Promise<void> {
  const started = performance.now();
  let checks: Checks = Object.fromEntries(names.map((check) => [check, false]));
  try {
    checks = await talk();
  } finally {
    const seconds = (performance.now() - started) / 1000;
    scores.push({ model, name, checks, seconds, cost: chat.cost() });
  }
  const seen = await chat.transcript();
  for (const [check, passed] of Object.entries(checks)) {
    if (STYLE.includes(check)) continue;
    expect.soft(passed, `${check}\n${seen}`).toBe(true);
  }
}

export function report(): void {
  const byModel = Object.entries(Object.groupBy(scores, (row) => row.model));
  const share = (rows: Score[], pass: (row: Score) => boolean | undefined) =>
    `${Math.round((100 * rows.filter(pass).length) / rows.length)}%`;
  const mean = (rows: Score[], of: "seconds" | "cost") =>
    rows.reduce((total, row) => total + row[of], 0) / rows.length;
  const allPassed = (row: Score) =>
    Object.entries(row.checks).every(([check, passed]) => passed || STYLE.includes(check));

  const models = byModel.map(([model, rows = []]) => [
    model,
    {
      chats: rows.length,
      "all right": share(rows, allPassed),
      ...Object.fromEntries(
        Object.keys(rows[0]!.checks).map((check) => [check, share(rows, (row) => row.checks[check])]),
      ),
      "seconds each": Math.round(mean(rows, "seconds")),
      "cost each": `$${mean(rows, "cost").toFixed(4)}`,
    },
  ]);
  const names = [...new Set(scores.map((row) => row.name))].sort();
  const cases = names.map((name) => [
    name,
    Object.fromEntries(
      byModel.map(([model, rows = []]) => {
        const runs = rows.filter((row) => row.name === name);
        return [model, `${runs.filter(allPassed).length}/${runs.length}`];
      }),
    ),
  ]);
  console.table(Object.fromEntries(models));
  console.table(Object.fromEntries(cases));
}
