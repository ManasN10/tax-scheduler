import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import {
  api,
  ApiError,
  ok,
  type Appointment,
  type Complexity,
  type Language,
  type Slot,
} from "../api/client";
import { useAppointments, useClinic, useMe, useQueue, useShifts } from "../api/data";
import { Dialog } from "../components/Dialog";
import { Notice, useNotice } from "../components/Notice";
import { Ticket } from "../components/Ticket";
import { minutesSince, useClock, useNow } from "../hooks/time";
import { complexityName, languageName, languages } from "../words";

const HALF_HOUR = 30 * 60_000;
type Open =
  | { kind: "book"; station: number; start: string }
  | { kind: "guest"; appointment: Appointment }
  | { kind: "offers"; slots: Slot[]; take: (slot: Slot) => void };

function GuestFields(props: {
  complexity: Complexity;
  language: Language;
  onComplexity: (c: Complexity) => void;
  onLanguage: (l: Language) => void;
}) {
  return (
    <>
      <label>
        Return
        <select
          value={props.complexity}
          onChange={(e) => props.onComplexity(e.target.value as Complexity)}
        >
          {Object.entries(complexityName).map(([value, name]) => (
            <option key={value} value={value}>
              {name}
            </option>
          ))}
        </select>
      </label>
      <label>
        Language
        <select
          value={props.language}
          onChange={(e) => props.onLanguage(e.target.value as Language)}
        >
          {Object.entries(languages).map(([value, name]) => (
            <option key={value} value={value}>
              {name}
            </option>
          ))}
        </select>
      </label>
    </>
  );
}

export function CheckIn() {
  const clinic = useClinic().data;
  const shifts = useShifts().data;
  const queue = useQueue().data ?? [];
  const boss = useMe().data?.role === "COORDINATOR";
  const cache = useQueryClient();
  const clock = useClock();
  const now = useNow();
  const { message, good, bad } = useNotice();
  const [open, setOpen] = useState<Open | null>(null);
  const [complexity, setComplexity] = useState<Complexity>("SIMPLE");
  const [language, setLanguage] = useState<Language>("en");
  const [picked, setPicked] = useState<string | null>(null);

  // One entry per clinic day, from its first opening to its last closing.
  const days = new Map<string, { start: string; end: string }>();
  for (const s of shifts ?? []) {
    const name = clock.day(s.start);
    const day = days.get(name) ?? { start: s.start, end: s.end };
    days.set(name, {
      start: s.start < day.start ? s.start : day.start,
      end: s.end > day.end ? s.end : day.end,
    });
  }
  const upcoming = [...days].find(([, d]) => Date.parse(d.end) > now) ?? [...days].at(-1);
  const dayName = picked ?? upcoming?.[0] ?? "";
  const day = days.get(dayName);
  const booked = useAppointments(day?.start, day?.end).data ?? [];
  if (!clinic || !shifts || !day) return <p className="loading">Loading the day</p>;

  const live = booked.filter((a) => a.status !== "CANCELLED");
  const rows: string[] = [];
  for (let t = Date.parse(day.start); t < Date.parse(day.end); t += HALF_HOUR)
    rows.push(new Date(t).toISOString());
  const station = (id: number) => clinic.stations.find((s) => s.id === id)?.name ?? "";
  const refresh = () =>
    Promise.all([
      cache.invalidateQueries({ queryKey: ["booking"] }),
      cache.invalidateQueries({ queryKey: ["queue"] }),
    ]);

  async function attempt(work: () => Promise<string>, retry?: (slot: Slot) => void) {
    setOpen(null);
    try {
      const done = await work();
      // Redraw before saying it's done, so the next click can't hit a button that's about to go.
      await refresh();
      good(done);
    } catch (e) {
      const slots =
        e instanceof ApiError && e.status === 409
          ? (e.body as { next_slots?: Slot[] }).next_slots
          : undefined;
      if (slots && retry) setOpen({ kind: "offers", slots, take: retry });
      else if (e instanceof ApiError && e.status === 412)
        bad(`${e.message}. The board now shows the latest version.`);
      else bad(e);
      await refresh();
    }
  }
  const book = (stationId: number, start: string) =>
    void attempt(
      async () => {
        const a = await ok(
          api.POST("/appointments", {
            body: { station_id: stationId, start, complexity, language },
          }),
        );
        return `${a.guest_label} is booked at ${station(a.station_id)}, ${clock.time(a.start)}.`;
      },
      (slot) => book(slot.station_id, slot.start),
    );
  const change = (
    a: Appointment,
    body: { station_id?: number; start?: string; cancel?: boolean },
  ) =>
    void attempt(
      async () => {
        const b = await ok(
          api.PATCH("/appointments/{id}", {
            params: { path: { id: a.id }, header: { "if-match": a.version } },
            body: { cancel: false, ...body },
          }),
        );
        return body.cancel
          ? `${a.guest_label}'s appointment is cancelled.`
          : `${b.guest_label} moved to ${station(b.station_id)}, ${clock.time(b.start)}.`;
      },
      (slot) => change(a, { station_id: slot.station_id, start: slot.start }),
    );
  const checkIn = (a: Appointment) =>
    void attempt(async () => {
      await ok(api.POST("/queue/checkin", { body: { appointment_id: a.id, language: "en" } }));
      return `${a.guest_label} is checked in and in the queue.`;
    });
  const walkIn = () =>
    void attempt(async () => {
      const g = await ok(api.POST("/queue/checkin", { body: { complexity, language } }));
      return `${g.guest_label} is in the queue.`;
    });
  const act = (id: number, action: "finish" | "return", done: string) =>
    void attempt(async () => {
      const path = { params: { path: { id } } };
      await ok(
        action === "finish"
          ? api.POST("/queue/{id}/finish", path)
          : api.POST("/queue/{id}/return", path),
      );
      return done;
    });
  const setPolicy = (policy: "FIRST_COME" | "CERT_AWARE") =>
    void attempt(async () => {
      await ok(api.PUT("/clinic/policy", { body: { policy } }));
      await cache.invalidateQueries({ queryKey: ["clinic"] });
      return "The queue order changed.";
    });

  const waiting = queue.filter((g) => !g.called_at);
  const helped = queue.filter((g) => g.called_at);
  const name = (id: number | null) =>
    clinic.volunteers.find((v) => v.id === id)?.display_name ?? "a preparer";

  return (
    <>
      <div className="heading">
        <div>
          <h1>Check-in</h1>
          <p>
            {waiting.length} waiting, {helped.length} with a preparer.
          </p>
        </div>
        <label>
          Clinic day
          <select value={dayName} onChange={(e) => setPicked(e.target.value)}>
            {[...days.keys()].map((d) => (
              <option key={d}>{d}</option>
            ))}
          </select>
        </label>
      </div>
      <Notice message={message} />
      <div className="desk">
        <section aria-labelledby="line">
          <h2 id="line">Queue</h2>
          <form
            className="row"
            onSubmit={(e) => {
              e.preventDefault();
              walkIn();
            }}
          >
            <GuestFields
              complexity={complexity}
              language={language}
              onComplexity={setComplexity}
              onLanguage={setLanguage}
            />
            <button type="submit" className="main">
              Add walk-in
            </button>
          </form>
          {boss && (
            <label>
              Who goes next
              <select
                value={clinic.policy}
                onChange={(e) => setPolicy(e.target.value as "FIRST_COME" | "CERT_AWARE")}
              >
                <option value="CERT_AWARE">Advanced preparers take complex returns first</option>
                <option value="FIRST_COME">First come, first served</option>
              </select>
            </label>
          )}
          <h3>Waiting</h3>
          <ol className="line" aria-label="Waiting">
            {waiting.map((g) => (
              <li key={g.id}>
                <Ticket guest={g} />
                <span>{minutesSince(g.arrived_at, now)} min</span>
              </li>
            ))}
          </ol>
          {waiting.length === 0 && <p className="blank">Nobody is waiting.</p>}
          <h3>With a preparer</h3>
          <ul className="line" aria-label="With a preparer">
            {helped.map((g) => (
              <li key={g.id}>
                <Ticket guest={g} />
                <span>{name(g.called_by)}</span>
                {boss && (
                  <span className="actions">
                    <button
                      type="button"
                      aria-label={`Return to front: ${g.guest_label}`}
                      onClick={() => act(g.id, "return", `${g.guest_label} is back at the front.`)}
                    >
                      Return to front
                    </button>
                    <button
                      type="button"
                      aria-label={`Finish ${g.guest_label}`}
                      onClick={() => act(g.id, "finish", `${g.guest_label} is finished.`)}
                    >
                      Finish
                    </button>
                  </span>
                )}
              </li>
            ))}
          </ul>
          {helped.length === 0 && <p className="blank">No preparer has a guest yet.</p>}
        </section>
        <section aria-labelledby="board">
          <h2 id="board">Appointments, {dayName}</h2>
          <div className="scroll" tabIndex={0} role="region" aria-label="Appointment board">
            <table className="board">
              <thead>
                <tr>
                  <th scope="col">Time</th>
                  {clinic.stations.map((s) => (
                    <th scope="col" key={s.id}>
                      {s.name}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row}>
                    <th scope="row">{clock.time(row)}</th>
                    {clinic.stations.map((s) => {
                      const at = Date.parse(row);
                      const a = live.find(
                        (x) =>
                          x.station_id === s.id &&
                          Date.parse(x.start) <= at &&
                          at < Date.parse(x.end),
                      );
                      if (!a)
                        return (
                          <td key={s.id}>
                            <button
                              type="button"
                              className="open"
                              aria-label={`Book ${s.name} at ${clock.time(row)}`}
                              onClick={() => setOpen({ kind: "book", station: s.id, start: row })}
                            >
                              Book
                            </button>
                          </td>
                        );
                      if (Date.parse(a.start) !== at) return null;
                      const length = (Date.parse(a.end) - Date.parse(a.start)) / HALF_HOUR;
                      const here = a.status === "CHECKED_IN";
                      return (
                        <td key={s.id} rowSpan={length}>
                          <button
                            type="button"
                            className="taken"
                            data-complex={a.complexity === "COMPLEX" || undefined}
                            disabled={here}
                            onClick={() => setOpen({ kind: "guest", appointment: a })}
                          >
                            <b>{a.guest_label}</b>
                            <small>
                              {here
                                ? "Checked in"
                                : `${complexityName[a.complexity]}, ${languageName(a.language)}`}
                            </small>
                          </button>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
      {open?.kind === "book" && (
        <Dialog
          title={`Book ${station(open.station)} at ${clock.time(open.start)}`}
          onClose={() => setOpen(null)}
        >
          <p>The guest gets a number. No names or details are stored.</p>
          <form
            className="row"
            onSubmit={(e) => {
              e.preventDefault();
              book(open.station, open.start);
            }}
          >
            <GuestFields
              complexity={complexity}
              language={language}
              onComplexity={setComplexity}
              onLanguage={setLanguage}
            />
            <button type="submit" className="main">
              Book
            </button>
          </form>
        </Dialog>
      )}
      {open?.kind === "offers" && (
        <Dialog title="That slot is taken" onClose={() => setOpen(null)}>
          <p>{open.slots.length ? "These are open next:" : "Nothing later is open this week."}</p>
          <ul className="options">
            {open.slots.map((slot) => (
              <li key={`${slot.station_id}${slot.start}`}>
                <button type="button" onClick={() => open.take(slot)}>
                  {station(slot.station_id)}, {clock.day(slot.start)}, {clock.time(slot.start)}
                </button>
              </li>
            ))}
          </ul>
        </Dialog>
      )}
      {open?.kind === "guest" && (
        <GuestDialog
          appointment={open.appointment}
          day={day}
          station={station}
          onClose={() => setOpen(null)}
          onCheckIn={() => checkIn(open.appointment)}
          onChange={(body) => change(open.appointment, body)}
        />
      )}
    </>
  );
}

function GuestDialog(props: {
  appointment: Appointment;
  day: { start: string; end: string };
  station: (id: number) => string;
  onClose: () => void;
  onCheckIn: () => void;
  onChange: (body: { station_id?: number; start?: string; cancel?: boolean }) => void;
}) {
  const { appointment: a, day } = props;
  const clock = useClock();
  const [to, setTo] = useState("0");
  const slots =
    useQuery({
      queryKey: ["booking", "open", a.id, day.start],
      queryFn: () =>
        ok(
          api.GET("/appointments/open-slots", {
            params: { query: { after: day.start, complexity: a.complexity, count: 50 } },
          }),
        ),
    }).data?.filter((s) => s.start < day.end) ?? [];
  return (
    <Dialog
      title={`${a.guest_label}, ${props.station(a.station_id)}, ${clock.time(a.start)}`}
      onClose={props.onClose}
    >
      <p>
        {complexityName[a.complexity]} return, {languageName(a.language)}
      </p>
      <div className="row">
        <button type="button" className="main" onClick={props.onCheckIn}>
          Check in
        </button>
        <button type="button" onClick={() => props.onChange({ cancel: true })}>
          Cancel appointment
        </button>
      </div>
      {slots.length > 0 && (
        <form
          className="row"
          onSubmit={(e) => {
            e.preventDefault();
            const slot = slots[Number(to)];
            if (slot) props.onChange({ station_id: slot.station_id, start: slot.start });
          }}
        >
          <label>
            Move to
            <select value={to} onChange={(e) => setTo(e.target.value)}>
              {slots.map((s, i) => (
                <option key={`${s.station_id}${s.start}`} value={i}>
                  {clock.time(s.start)}, {props.station(s.station_id)}
                </option>
              ))}
            </select>
          </label>
          <button type="submit">Move</button>
        </form>
      )}
    </Dialog>
  );
}
