import { useQueryClient } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { api, ok, type Role } from "../api/client";
import { useClinic, useMe } from "../api/data";
import { certName, roleName } from "../words";

export function useSignIn() {
  const cache = useQueryClient();
  return async (role: Role, volunteer_id?: number) => {
    const me = await ok(api.POST("/session", { body: { role, volunteer_id } }));
    cache.setQueryData(["me"], me);
    await cache.invalidateQueries({ predicate: (q) => q.queryKey[0] !== "me" });
  };
}

export function PreparerPicker() {
  const clinic = useClinic().data;
  const signIn = useSignIn();
  const [id, setId] = useState("");
  const volunteers = clinic?.volunteers ?? [];
  return (
    <form
      className="row"
      onSubmit={(e) => {
        e.preventDefault();
        void signIn("PREPARER", Number(id || volunteers[0]?.id));
      }}
    >
      <label>
        Preparer
        <select value={id} onChange={(e) => setId(e.target.value)}>
          {volunteers.map((v) => (
            <option key={v.id} value={v.id}>
              {v.display_name}, {certName[v.cert_level]}
            </option>
          ))}
        </select>
      </label>
      <button type="submit" className="main">
        Start as this preparer
      </button>
    </form>
  );
}

/** Shows a screen to the roles that use it, and offers everyone else a way in. */
export function For({ roles, children }: { roles: Role[]; children: ReactNode }) {
  const me = useMe();
  const clinic = useClinic();
  const signIn = useSignIn();
  if (me.isPending || clinic.isPending) return <p className="loading">Loading the clinic</p>;
  if (me.isError || clinic.isError)
    return (
      <p role="alert" className="notice bad">
        The clinic server can't be reached. Check that it's running, then reload this page.
      </p>
    );
  if (!clinic.data.loaded)
    return (
      <section className="gate">
        <h1>No clinic yet</h1>
        <p>
          Load the sample clinic from the <a href="/">home page</a> first.
        </p>
      </section>
    );
  if (me.data.role && roles.includes(me.data.role)) return children;
  const role = roles[0] ?? "COORDINATOR";
  return (
    <section className="gate">
      <h1>This screen is for the {roleName[role].toLowerCase()}</h1>
      <p>Sign-in here only picks a role. There are no accounts or passwords.</p>
      {role === "PREPARER" ? (
        <PreparerPicker />
      ) : (
        <button type="button" className="main" onClick={() => void signIn(role)}>
          Continue as {roleName[role].toLowerCase()}
        </button>
      )}
    </section>
  );
}
