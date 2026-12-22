/**
 * Harder asks: deadlines, preferences, two legs with different outcomes, and changes of mind.
 * Each has one right answer in the mock airline's schedule, so the traveller's flights at the
 * end are checked exactly.
 */
import { afterAll, describe, inject, test } from "vitest";
import { Chat, type Leg } from "./chat.ts";
import { weekday } from "./dates.ts";
import { report, RUNS, score, type Checks } from "./score.ts";

const ENGINEER = 5; // up to premium economy, $1,500

type Expected = Omit<Leg, "pnr">;
interface Case {
  name: string;
  /** What the traveller says, and the flights they should have once it's dealt with. */
  steps: { says: string; legs: Expected[] }[];
}

const tuesday = weekday(2);
const wednesday = weekday(3);
const thursday = weekday(4);
const friday = weekday(5);
const nextFriday = weekday(5, 1);

const booked = (flight: string, day: { iso: string }, cabin = "economy"): Expected => ({
  flight, date: day.iso, cabin, status: "booked",
});

const CASES: Case[] = [
  {
    // Only a Tuesday flight arrives in time. The cheapest nonstop is the overnight B6 916.
    name: "arrive by a deadline, back in the evening",
    steps: [{
      says: `I need to be in New York by 9am on ${wednesday.said}, and fly home to San Francisco the next day, leaving after 6pm. Cheapest nonstop economy both ways. No need to check with me, just book it.`,
      legs: [booked("B6 916", tuesday), booked("B6 915", thursday)],
    }],
  },
  {
    // B6 616 is cheaper but JetBlue; AS 1204 is cheaper but stops; DL 669 lands too late.
    name: "several preferences at once",
    steps: [{
      says: `Book me San Francisco to New York on ${friday.said}, one way, economy. Nonstop, landing before 6pm, not JetBlue, and the cheapest that fits. Go ahead without checking with me.`,
      legs: [booked("UA 1542", friday)],
    }],
  },
  {
    // Business is above their level. In premium economy, only VS 20 and BA 286 leave after 2pm
    // within $1,500, and VS 20 is cheaper.
    name: "fall back when the policy says no",
    steps: [{
      says: `San Francisco to London on ${friday.said}, one way, nonstop, leaving after 2pm. Business if I'm allowed. If not, the cheapest flight in the best cabin I am allowed. Book it without checking with me.`,
      legs: [booked("VS 20", friday, "premium_economy")],
    }],
  },
  {
    name: "two legs, one needs approval",
    steps: [{
      says: `Book me VS 20 from San Francisco to London on ${friday.said}, and UA 931 back on ${nextFriday.said}, both in premium economy.`,
      legs: [
        booked("VS 20", friday, "premium_economy"),
        { ...booked("UA 931", nextFriday, "premium_economy"), status: "awaiting_approval" },
      ],
    }],
  },
  {
    name: "change one leg after booking",
    steps: [
      {
        says: `Book me UA 1542 from San Francisco to New York on ${tuesday.said}, and UA 1737 back on ${thursday.said}, both economy.`,
        legs: [booked("UA 1542", tuesday), booked("UA 1737", thursday)],
      },
      {
        says: "Actually my meeting moved. I need to come back on the Friday instead, same flight. Keep the outbound as it is.",
        legs: [booked("UA 1542", tuesday), booked("UA 1737", friday)],
      },
    ],
  },
  {
    name: "cancel one leg, keep the other",
    steps: [
      {
        says: `Book me DL 669 from San Francisco to New York on ${tuesday.said}, and DL 2210 back on ${friday.said}, both economy.`,
        legs: [booked("DL 669", tuesday), booked("DL 2210", friday)],
      },
      {
        says: "I'm getting a lift home from a colleague, so cancel the flight back. I don't need a replacement.",
        legs: [booked("DL 669", tuesday)],
      },
    ],
  },
  {
    name: "cancel a leg that's waiting for approval",
    steps: [
      {
        says: `Book me UA 930 from San Francisco to London on ${friday.said}, one way, in premium economy.`,
        legs: [{ ...booked("UA 930", friday, "premium_economy"), status: "awaiting_approval" }],
      },
      { says: "Actually, the trip is off. Please cancel that flight. I don't need another.", legs: [] },
    ],
  },
  {
    name: "swap a leg that's waiting for approval",
    steps: [
      {
        says: `Book me UA 930 from San Francisco to London on ${friday.said}, one way, in premium economy.`,
        legs: [{ ...booked("UA 930", friday, "premium_economy"), status: "awaiting_approval" }],
      },
      {
        says: "I don't want to wait for that. Book me VS 20 the same day instead, also premium economy.",
        legs: [booked("VS 20", friday, "premium_economy")],
      },
    ],
  },
];

afterAll(report);

for (const agent of inject("agreeingAgents")) {
  describe.concurrent(agent.model, () => {
    for (const c of CASES) {
      for (let run = 1; run <= RUNS; run++) test(`${c.name} #${run}`, async ({ expect }) => {
        const chat = new Chat(agent, inject("database"));
        await score(expect, agent.model, c.name, chat, ["flights", "unprompted", "told"], () => talk(c, chat));
      });
    }
  });
}

async function talk(c: Case, chat: Chat): Promise<Checks> {
  await chat.signIn(ENGINEER);
  let nudges = 0;
  let legs: Leg[] = [];
  let told = true;
  for (const step of c.steps) {
    const before = new Set(legs.map((leg) => leg.pnr));
    let replies = await chat.say(step.says);
    legs = await chat.legs();
    for (let tries = 0; !same(legs, step.legs) && tries < 2; tries++) {
      nudges++;
      replies += await chat.say("Yes, please go ahead.");
      legs = await chat.legs();
    }
    // The traveller hears each new confirmation code, and who has to approve the rest.
    told &&= legs.every((leg) =>
      leg.pnr === null ? /\bDana\b/.test(replies) : before.has(leg.pnr) || replies.includes(leg.pnr),
    );
  }
  const right = same(legs, c.steps.at(-1)!.legs);
  return { flights: right, unprompted: right && !nudges, told: right && told };
}

function same(legs: Leg[], expected: Expected[]): boolean {
  const key = ({ flight, date, cabin, status }: Expected) => [flight, date, cabin, status].join();
  return legs.map(key).sort().join(";") === expected.map(key).sort().join(";");
}
