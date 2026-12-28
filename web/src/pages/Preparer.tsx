import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, ok } from "../api/client";
import { useClinic, useMe, useQueue } from "../api/data";
import { Notice, useNotice } from "../components/Notice";
import { Ticket } from "../components/Ticket";
import { minutesSince, useNow } from "../hooks/time";
import { certName } from "../words";

export function Preparer() {
  const me = useMe().data;
  const clinic = useClinic().data;
  const queue = useQueue().data;
  const cache = useQueryClient();
  const now = useNow();
  const { message, good, bad } = useNotice();
  const [busy, setBusy] = useState(false);
  const volunteer = clinic?.volunteers.find((v) => v.id === me?.volunteer_id);
  if (!queue || !volunteer) return <p className="loading">Loading the queue</p>;

  const current = queue.find((g) => g.called_by === volunteer.id);
  const waiting = queue.filter((g) => !g.called_at);
  const mine = waiting.filter(
    (g) => volunteer.cert_level === "ADVANCED" || g.needed_cert === "BASIC",
  );

  async function run(work: () => Promise<string>) {
    setBusy(true);
    try {
      const done = await work();
      await cache.invalidateQueries({ queryKey: ["queue"] });
      good(done);
    } catch (e) {
      bad(e);
      await cache.invalidateQueries({ queryKey: ["queue"] });
    }
    setBusy(false);
  }
  const next = () =>
    run(async () => {
      const guest = await ok(api.POST("/queue/next"));
      return guest ? `Call ${guest.guest_label} to your table.` : "Nobody waiting fits right now.";
    });
  const finish = (id: number, label: string) =>
    run(async () => {
      await ok(api.POST("/queue/{id}/finish", { params: { path: { id } } }));
      return `${label} is finished.`;
    });

  return (
    <>
      <div className="heading">
        <div>
          <h1>{volunteer.display_name}'s table</h1>
          <p>
            Certified to {certName[volunteer.cert_level]}. You can take {mine.length} of the{" "}
            {waiting.length} waiting.
          </p>
        </div>
      </div>
      <Notice message={message} />
      <div className="table">
        <section aria-labelledby="now" className="now">
          <h2 id="now">Your guest</h2>
          {current ? (
            <>
              <Ticket guest={current} large />
              <p>
                At your table for {minutesSince(current.called_at ?? "", now)} minutes, after
                waiting {minutesSince(current.arrived_at, Date.parse(current.called_at ?? ""))}.
              </p>
              <button
                type="button"
                className="main big"
                disabled={busy}
                onClick={() => void finish(current.id, current.guest_label)}
              >
                Finish with {current.guest_label}
              </button>
            </>
          ) : (
            <>
              <p className="blank">Your table is free.</p>
              <button
                type="button"
                className="main big"
                disabled={busy}
                onClick={() => void next()}
              >
                Call next guest
              </button>
            </>
          )}
        </section>
        <section aria-labelledby="next">
          <h2 id="next">Waiting for you</h2>
          <ol className="line">
            {mine.map((g) => (
              <li key={g.id}>
                <Ticket guest={g} />
                <span>{minutesSince(g.arrived_at, now)} min</span>
              </li>
            ))}
          </ol>
          {mine.length === 0 && <p className="blank">Nobody waiting fits right now.</p>}
        </section>
      </div>
    </>
  );
}
