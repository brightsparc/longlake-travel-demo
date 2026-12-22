/** A weekday (0 is Sunday) four or five weeks from now, as people write it and as an ISO date. */
export function weekday(day: number, weeksLater = 0): { said: string; iso: string } {
  const date = new Date(Date.now() + (28 + weeksLater * 7) * 86_400_000);
  date.setUTCDate(date.getUTCDate() - date.getUTCDay() + 7 + day);
  const said = date.toLocaleDateString("en-GB", {
    timeZone: "UTC", weekday: "long", day: "numeric", month: "long", year: "numeric",
  });
  return { said, iso: date.toISOString().slice(0, 10) };
}
