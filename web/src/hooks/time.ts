import { useEffect, useState } from "react";
import { useClinic } from "../api/data";

/** Formats times in the clinic's own time zone, whatever the visitor's computer is set to. */
export function useClock() {
  const timeZone = useClinic().data?.timezone ?? "UTC";
  const make = (options: Intl.DateTimeFormatOptions) => {
    const format = new Intl.DateTimeFormat("en-US", { timeZone, ...options });
    return (iso: string) => format.format(new Date(iso));
  };
  const time = make({ hour: "numeric", minute: "2-digit" });
  return {
    time,
    day: make({ weekday: "long", month: "long", day: "numeric" }),
    span: (from: string, to: string) => `${time(from)} to ${time(to)}`,
  };
}

/** The current time, updated twice a minute so waits keep counting. */
export function useNow(): number {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 30_000);
    return () => clearInterval(timer);
  }, []);
  return now;
}

export const minutesSince = (iso: string, now: number) =>
  Math.max(0, Math.round((now - Date.parse(iso)) / 60_000));
