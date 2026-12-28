import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, ok, type ScheduleResult, type Shift, type Volunteer } from "../api/client";
import { useClinic, useShifts } from "../api/data";
import { Dialog } from "../components/Dialog";
import { Notice, useNotice } from "../components/Notice";
import { useClock } from "../hooks/time";
import { certName, languageName, shiftName } from "../words";

type Choice = { shift: Shift; volunteer?: Volunteer };
const hours = (s: Shift) => (Date.parse(s.end) - Date.parse(s.start)) / 3_600_000;
const nameOf = (s: Shift) =>
  s.role === "PREPARER" ? `${certName[s.min_cert]} preparer` : shiftName[s.role];

export function Week() {
  const clinic = useClinic().data;
  const shifts = useShifts().data;
  const cache = useQueryClient();
  const clock = useClock();
  const { message, good, bad } = useNotice();
  const [choice, setChoice] = useState<Choice | null>(null);
  const [solving, setSolving] = useState(false);
  const [over, setOver] = useState<number | null>(null);
  if (!clinic || !shifts) return <p className="loading">Loading the week</p>;

  const people = new Map(clinic.volunteers.map((v) => [v.id, v]));
  const worked = (id: number) =>
    shifts
      .filter((s) => s.assigned.some((a) => a.volunteer_id === id))
      .reduce((n, s) => n + hours(s), 0);
  const times = [...new Set(shifts.map((s) => `${s.start}|${s.end}`))];
  const seats = shifts.reduce((n, s) => n + s.needed, 0);
  const filled = shifts.reduce((n, s) => n + s.assigned.length, 0);
  const place = (s: Shift) => `${nameOf(s)}, ${clock.day(s.start)}, ${clock.span(s.start, s.end)}`;
  const refresh = () => cache.invalidateQueries({ queryKey: ["schedule"] });

  async function attempt(work: () => Promise<unknown>, done: string) {
    setChoice(null);
    try {
      await work();
      await refresh();
      good(done);
    } catch (e) {
      bad(e);
      await refresh();
    }
  }
  const assign = (volunteer: Volunteer, to: Shift, from?: Shift) =>
    attempt(
      () =>
        ok(
          api.POST("/assignments", {
            body: { shift_id: to.id, volunteer_id: volunteer.id, from_shift_id: from?.id },
          }),
        ),
      `${volunteer.display_name} is now on ${place(to)}.`,
    );
  const remove = (volunteer: Volunteer, from: Shift) =>
    attempt(
      () =>
        ok(
          api.DELETE("/assignments/{shift_id}/{volunteer_id}", {
            params: { path: { shift_id: from.id, volunteer_id: volunteer.id } },
          }),
        ),
      `${volunteer.display_name} is off ${place(from)}.`,
    );
  const changeSeats = (s: Shift, needed: number) =>
    attempt(
      () => ok(api.PATCH("/shifts/{id}", { params: { path: { id: s.id } }, body: { needed } })),
      `${place(s)} now needs ${needed}.`,
    );

  async function solve() {
    const week = shifts?.[0]?.start;
    if (!week) return;
    setSolving(true);
    try {
      const { job_id } = await ok(api.POST("/schedule/solve", { params: { query: { week } } }));
      for (;;) {
        const job = await ok(api.GET("/schedule/jobs/{id}", { params: { path: { id: job_id } } }));
        if (job.status === "FAILED") throw new Error("The solver stopped. Try again.");
        if (job.status === "DONE" && job.result) {
          await refresh();
          report(job.result);
          break;
        }
        await new Promise((wait) => setTimeout(wait, 250));
      }
    } catch (e) {
      bad(e);
    }
    setSolving(false);
  }
  function report(result: ScheduleResult) {
    if (result.solved)
      good(
        `Filled all ${result.assigned} seats. ` +
          (result.optimal
            ? "No other schedule fits preferences better."
            : "This is the best found in 20 seconds, so a better one may exist."),
      );
    else
      bad(
        <>
          <strong>No schedule can follow every rule this week. Nothing was changed.</strong>
          <ul>
            {result.conflicts?.map((c) => (
              <li key={c.message}>{c.message}</li>
            ))}
          </ul>
        </>,
      );
  }

  function drop(e: React.DragEvent, to: Shift) {
    e.preventDefault();
    setOver(null);
    const [id, from] = e.dataTransfer.getData("text/plain").split(":").map(Number);
    const volunteer = people.get(id ?? 0);
    if (volunteer && from !== to.id)
      void assign(
        volunteer,
        to,
        shifts?.find((s) => s.id === from),
      );
  }

  return (
    <>
      <div className="heading">
        <div>
          <h1>Volunteer week</h1>
          <p>
            {filled} of {seats} seats filled. Drag a volunteer to a shift, or use the buttons on
            each shift.
          </p>
        </div>
        <button type="button" className="main" onClick={() => void solve()} disabled={solving}>
          {solving ? "Filling the week" : "Fill the week"}
        </button>
      </div>
      <Notice message={message} />
      <div className="week">
        <section aria-labelledby="volunteers" className="volunteers">
          <h2 id="volunteers">Volunteers</h2>
          <ul>
            {clinic.volunteers.map((v) => (
              <li
                key={v.id}
                draggable
                onDragStart={(e) => e.dataTransfer.setData("text/plain", `${v.id}:`)}
              >
                <b>{v.display_name}</b>
                <span>
                  {worked(v.id)} of {v.max_hours} h
                </span>
                <small>
                  {certName[v.cert_level]}
                  {v.can_review && ", reviewer"}
                  {v.languages.filter((l) => l !== "en").map((l) => `, ${languageName(l)}`)}
                </small>
              </li>
            ))}
          </ul>
        </section>
        <div className="blocks">
          {times.map((time) => {
            const block = shifts.filter((s) => `${s.start}|${s.end}` === time);
            const first = block[0];
            if (!first) return null;
            return (
              <section
                key={time}
                aria-label={`${clock.day(first.start)}, ${clock.span(first.start, first.end)}`}
              >
                <h2>
                  {clock.day(first.start)}
                  <small>{clock.span(first.start, first.end)}</small>
                </h2>
                {block.map((s) => (
                  <div
                    key={s.id}
                    className="shift"
                    role="group"
                    aria-label={place(s)}
                    data-over={over === s.id || undefined}
                    data-short={s.assigned.length < s.needed || undefined}
                    onDragOver={(e) => {
                      e.preventDefault();
                      setOver(s.id);
                    }}
                    onDragLeave={() => setOver(null)}
                    onDrop={(e) => drop(e, s)}
                  >
                    <h3>
                      {nameOf(s)}
                      <span>
                        {s.assigned.length} of {s.needed}
                      </span>
                    </h3>
                    <div className="seats">
                      {s.assigned.map((a) => {
                        const v = people.get(a.volunteer_id);
                        if (!v) return null;
                        return (
                          <button
                            type="button"
                            key={v.id}
                            className="chip"
                            draggable
                            onDragStart={(e) =>
                              e.dataTransfer.setData("text/plain", `${v.id}:${s.id}`)
                            }
                            onClick={() => setChoice({ shift: s, volunteer: v })}
                            aria-label={`${v.display_name}${a.source === "MANUAL" ? " placed" : ""}: move or remove`}
                          >
                            {v.display_name}
                            {a.source === "MANUAL" && <small> placed</small>}
                          </button>
                        );
                      })}
                      {s.assigned.length < s.needed && (
                        <button
                          type="button"
                          className="chip empty"
                          onClick={() => setChoice({ shift: s })}
                        >
                          Add volunteer
                        </button>
                      )}
                      <span className="stepper">
                        <button
                          type="button"
                          aria-label="One seat fewer"
                          disabled={s.needed <= s.assigned.length}
                          onClick={() => void changeSeats(s, s.needed - 1)}
                        >
                          −
                        </button>
                        <button
                          type="button"
                          aria-label="One seat more"
                          onClick={() => void changeSeats(s, s.needed + 1)}
                        >
                          +
                        </button>
                      </span>
                    </div>
                  </div>
                ))}
              </section>
            );
          })}
        </div>
      </div>
      {choice && !choice.volunteer && (
        <Dialog title={`Add to ${place(choice.shift)}`} onClose={() => setChoice(null)}>
          <ul className="options">
            {clinic.volunteers
              .filter((v) => !choice.shift.assigned.some((a) => a.volunteer_id === v.id))
              .map((v) => (
                <li key={v.id}>
                  <button type="button" onClick={() => void assign(v, choice.shift)}>
                    <b>{v.display_name}</b>
                    <small>
                      {certName[v.cert_level]}
                      {v.can_review && ", reviewer"}, {worked(v.id)} of {v.max_hours} h
                    </small>
                  </button>
                </li>
              ))}
          </ul>
        </Dialog>
      )}
      {choice?.volunteer && (
        <Dialog title={`Move ${choice.volunteer.display_name}`} onClose={() => setChoice(null)}>
          <p>Now on {place(choice.shift)}.</p>
          <button
            type="button"
            onClick={() => choice.volunteer && void remove(choice.volunteer, choice.shift)}
          >
            Take off this shift
          </button>
          <ul className="options">
            {shifts
              .filter((s) => s.id !== choice.shift.id && s.assigned.length < s.needed)
              .map((s) => (
                <li key={s.id}>
                  <button
                    type="button"
                    onClick={() =>
                      choice.volunteer && void assign(choice.volunteer, s, choice.shift)
                    }
                  >
                    {place(s)}
                  </button>
                </li>
              ))}
          </ul>
        </Dialog>
      )}
    </>
  );
}
