export const money = (cents: number) =>
  (cents / 100).toLocaleString("en-US", { style: "currency", currency: "USD", maximumFractionDigits: 0 });

/** "Tue 12 Jan", the day part of localTime. */
export const day = (iso: string) => localTime(iso).split(",")[0];

/** "Tue 12 Jan, 07:05" in the airport's own time: the offset in the ISO string is kept. */
export const localTime = (iso: string) => {
  const [date, time] = iso.split("T");
  const day = new Date(`${date}T12:00:00Z`).toLocaleDateString("en-GB", {
    weekday: "short", day: "numeric", month: "short", timeZone: "UTC",
  });
  return `${day}, ${time.slice(0, 5)}`;
};
