import { useMutation } from "@tanstack/react-query";
import { useNavigate } from "react-router";
import study from "../../../docs/results/policy.json";
import { api, ok } from "../api/client";
import { useClinic } from "../api/data";
import { PreparerPicker, useSignIn } from "../components/SignIn";

const { first_come, cert_aware, cert_aware_overbook } = study.policies;
const rows = [
  { name: study.names.first_come, ...first_come },
  { name: study.names.cert_aware, ...cert_aware },
  { name: study.names.cert_aware_overbook, ...cert_aware_overbook },
];
const saved = cert_aware.saved.complex.median;
const slower = -cert_aware.saved.simple.p90.value;
const n = (value: number) => Math.abs(value).toFixed(1);
const effect =
  saved.low > 0
    ? `cut their median wait by ${n(saved.value)} minutes`
    : saved.high < 0
      ? `added ${n(saved.value)} minutes to their median wait`
      : "made no clear difference to their median wait";

export function Home() {
  const clinic = useClinic();
  const signIn = useSignIn();
  const go = useNavigate();
  const load = useMutation({
    mutationFn: async () => {
      await ok(api.POST("/demo/reset"));
      await signIn("COORDINATOR");
    },
    onSuccess: () => go("/week"),
  });
  const enter = async (role: "COORDINATOR" | "CHECK_IN", path: string) => {
    await signIn(role);
    await go(path);
  };
  return (
    <>
      <section className="hero">
        <h1>Who should a free tax clinic see next?</h1>
        <p>
          Volunteers have different certifications, walk-ins arrive in waves, and a simple return
          can end up behind a complex one. Run a sample clinic here, then see what a smarter queue
          changes.
        </p>
        <button
          type="button"
          className="main big"
          disabled={load.isPending}
          onClick={() => load.mutate()}
        >
          {load.isPending ? "Loading the sample clinic" : "Load the sample clinic"}
        </button>
        <p className="fine">
          All data on this site is made up. Guests are only ever a number, and loading the sample
          clinic replaces whatever is there.
        </p>
        {load.isError && (
          <p role="alert" className="notice bad">
            {load.error.message}
          </p>
        )}
      </section>
      {clinic.data?.loaded && (
        <section className="doors" aria-labelledby="doors">
          <h2 id="doors">Open a screen</h2>
          <div className="row">
            <button type="button" onClick={() => void enter("COORDINATOR", "/week")}>
              Coordinator: plan the week
            </button>
            <button type="button" onClick={() => void enter("CHECK_IN", "/check-in")}>
              Check-in: book and greet
            </button>
          </div>
          <PreparerPicker />
        </section>
      )}
      <section className="findings" aria-labelledby="findings">
        <h2 id="findings">
          In this model, sending complex returns to Advanced preparers first {effect}
        </h2>
        <p>
          The 95% interval is {saved.low.toFixed(1)} to {saved.high.toFixed(1)} minutes saved, over{" "}
          {study.days} simulated days. Across all guests the median wait went from{" "}
          {n(first_come.wait.everyone.median.value)} to {n(cert_aware.wait.everyone.median.value)}{" "}
          minutes, and the 90th percentile for simple returns {slower > 0 ? "rose" : "fell"} by{" "}
          {n(slower)}.
        </p>
        <div className="scroll" tabIndex={0} role="region" aria-label="Waits by policy">
          <table>
            <caption>Minutes waited, median and 90th percentile</caption>
            <thead>
              <tr>
                <th scope="col">Policy</th>
                <th scope="col">All guests</th>
                <th scope="col">Simple returns</th>
                <th scope="col">Complex returns</th>
                <th scope="col">Guests a day</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.name}>
                  <th scope="row">{r.name}</th>
                  {[r.wait.everyone, r.wait.simple, r.wait.complex].map((w, i) => (
                    <td key={i}>
                      {n(w.median.value)} and {n(w.p90.value)}
                    </td>
                  ))}
                  <td>{n(r.day.guests_per_day.value)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <details>
          <summary>What this model assumes</summary>
          <ul>
            {study.assumptions.map((a) => (
              <li key={a}>{a}</li>
            ))}
          </ul>
        </details>
      </section>
    </>
  );
}
