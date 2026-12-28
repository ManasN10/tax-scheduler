import type { QueueEntry } from "../api/client";
import { languageName } from "../words";

/** A take-a-number stub. Guests are only ever a number. */
export function Ticket({ guest, large }: { guest: QueueEntry; large?: boolean }) {
  return (
    <span className={large ? "ticket large" : "ticket"} data-cert={guest.needed_cert}>
      <b>{guest.guest_label}</b>
      <small>
        {guest.needed_cert === "ADVANCED" ? "Complex" : "Simple"} return,{" "}
        {languageName(guest.language)}
      </small>
    </span>
  );
}
