"use client";
/**
 * "Delay" and "Cancel" for one flight on one day, each confirmed in a dialog before
 * anything is sent: everyone booked on the flight is told at once.
 */
import { useRef, useState } from "react";
import { flightEvent } from "@/app/actions";
import { button, input } from "@/app/ui";

export function Disrupt({
  flightId, date, label, day, back,
}: {
  flightId: string;
  date: string; // YYYY-MM-DD, for the backend
  label: string; // "BA 286"
  day: string; // "Fri 25 Dec", for people
  back: "/bookings" | "/flights";
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [type, setType] = useState<"delay" | "cancel">("delay");
  const open = (kind: "delay" | "cancel") => {
    setType(kind);
    dialog.current?.showModal();
  };

  return (
    <>
      <div className="flex gap-1">
        <button type="button" onClick={() => open("delay")} className={`${button} border-amber-400 text-amber-800`}>
          Delay
        </button>
        <button type="button" onClick={() => open("cancel")} className={`${button} border-red-300 text-red-700`}>
          Cancel
        </button>
      </div>
      <dialog ref={dialog} className="m-auto w-[22rem] whitespace-nowrap rounded-lg border border-stone-200 p-5 shadow-xl backdrop:bg-black/30">
        <form action={flightEvent} className="space-y-4 text-sm">
          <input type="hidden" name="id" value={flightId} />
          <input type="hidden" name="date" value={date} />
          <input type="hidden" name="label" value={label} />
          <input type="hidden" name="day" value={day} />
          <input type="hidden" name="back" value={back} />
          <input type="hidden" name="type" value={type} />
          <h2 className="text-base font-semibold">{type === "delay" ? "Delay flight" : "Cancel flight"}</h2>
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 rounded bg-stone-100 px-3 py-2">
            <dt className="text-stone-500">Flight</dt>
            <dd className="font-medium">{label}</dd>
            <dt className="text-stone-500">Departs</dt>
            <dd className="font-medium">{day}</dd>
          </dl>
          {type === "delay" ? (
            <label className="flex items-center gap-2">
              Delay it by
              <input
                name="minutes" type="number" required min={1} max={1440} defaultValue={30}
                autoFocus className={`${input} w-20 text-sm`}
              />
              minutes?
            </label>
          ) : (
            <p className="flex h-[30px] items-center">Cancel this flight?</p>
          )}
          <p className="text-stone-500">
            {type === "delay"
              ? "Everyone booked on it is told."
              : "Everyone booked on it is told, to rebook."}
          </p>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => dialog.current?.close()} className={`${button} border-stone-300`}>
              Back
            </button>
            <button
              className={`${button} text-white ${type === "delay" ? "border-amber-600 bg-amber-600" : "border-red-600 bg-red-600"}`}
            >
              {type === "delay" ? "Delay flight" : "Cancel flight"}
            </button>
          </div>
        </form>
      </dialog>
    </>
  );
}
